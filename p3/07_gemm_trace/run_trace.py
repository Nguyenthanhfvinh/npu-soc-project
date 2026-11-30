"""Measure subsystem GEMM jobs with the qualification TB and compare complete packed outputs."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CIFAR = HERE.parent / "05_cifar10_vgu"
MNIST = HERE.parent / "04_trained_workloads"
VECTORS = HERE.parent / "01_golden_model_vectors" / "vectors"
sys.path[:0] = [str(CIFAR / "qual"), str(CIFAR), str(MNIST)]
import dataset
import layer_cosim as cosim
import reference
import trained_data
import trained_golden


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw_span(values, m, n):
    mt, nt = (m + 7) // 8, (n + 7) // 8
    grid = np.zeros((mt * 8, nt * 8), dtype="<i4")
    grid[:m, :n] = np.asarray(values).reshape(m, n)
    return grid.reshape(mt, 8, nt, 8).transpose(0, 2, 1, 3).tobytes()


def cifar_jobs(source):
    manifest = json.loads((CIFAR / "reports/goldens.json").read_text(encoding="utf-8"))
    if source.is_dir():
        data = (source / "diagnostic.input.bin").read_bytes()
        if sha(data) != manifest["files"]["diagnostic.input.bin"]["sha256"]:
            raise ValueError("incorrect diagnostic input")
        sample = data[:3072]
    elif source.suffix == ".gz":
        images, _, _ = dataset.read_batches(source, ["test_batch"])
        sample = images[manifest["test_indices"]["diagnostic"][0]].tobytes()
    else:
        sample = source.read_bytes()
    if sha(sample) != "9f2b799d8a7d23ea057764d98841e08038753212d8fcb06b4b8f28a859926511":
        raise ValueError("expected CIFAR-10 diagnostic input 0 (3072 signed NHWC bytes)")
    model_path = CIFAR / "artifacts/int8.npz"
    if sha(model_path.read_bytes()) != manifest["int8_sha256"]:
        raise ValueError("incorrect CIFAR model")
    with np.load(model_path) as params:
        model = dict(params)
    tensors = reference.infer(np.frombuffer(sample, np.int8).reshape(1, 32, 32, 3), model, dataset.LAYERS)
    ledger = json.loads((CIFAR / "reports/qual_evidence/layer_cosim_questa_100img.json").read_text(encoding="utf-8"))
    frozen = {r["name"]: r["span_sha256"] for r in ledger["results"] if r["pass"]}
    for layer in (*cosim.CONVS, "fc10"):
        if layer == "fc10":
            a, b = tensors["flatten"], model["fc10.w"]
        else:
            a = cosim.im2col(tensors[cosim.LAYER_INPUT[layer]][0])
            b = cosim.conv_weights(model[layer + ".w"])
        m, k = a.shape
        n = b.shape[1]
        ab, bb = cosim.pack_abi10(a, b)
        for mode in (("raw",) if layer == "fc10" else ("raw", "vgu")):
            if mode == "raw":
                expected = raw_span(tensors[layer + ".acc"], m, n)
                ext, table = 0, ""
            else:
                expected = cosim.vgu_tiles(tensors[layer + ".out"], m, n)
                ext, table = 0x60, cosim.tables(model, layer, n)
            if sha(expected) != frozen[f"i000_{layer}_{mode}"]:
                raise ValueError(f"{layer} {mode} oracle differs from frozen span")
            for suffix, opts in (("base", 0), ("dma", 0x0c)):
                yield f"cifar_{layer}_{mode}_{suffix}", m, n, k, ext | opts, ab, bb, expected, table


def mnist_jobs():
    models, images, _, _ = trained_data.load()
    for network, batch in (("mlp", 1), ("cnn", 1), ("mlp", 8)):
        params = models[network]
        shape = [batch, 784] if network == "mlp" else [1, 28, 28, 1]
        image = dict(shape=shape, data=images[:batch*784], dtype="i8")
        tensors = trained_golden.evaluate(network, params, image)
        if network == "mlp":
            layers = [("fc1", image, params["weights1"]), ("fc2", tensors["fc2.input"], params["weights2"])]
        else:
            layers = [("conv", tensors["im2col"], tensors["conv.weights_b"]),
                      ("fc", tensors["flatten"], params["fc_weights"])]
        for layer, lhs, rhs in layers:
            a = np.array(lhs["data"], np.int8).reshape(lhs["shape"])
            b = np.array(rhs["data"], np.int8).reshape(rhs["shape"])
            m, k = a.shape
            n = b.shape[1]
            # Turbo A broadcast stores one row strip per M tile. B retains the ABI 1.0 layout.
            ab, _ = cosim.pack_abi10(a, b[:, :1])
            _, bb = cosim.pack_abi10(a, b)
            expected = raw_span(tensors[layer + ".raw"]["data"], m, n)
            suffix = "_batch8" if batch == 8 else ""
            yield f"mnist_{network}_{layer}{suffix}", m, n, k, 0x0d, ab, bb, expected, ""


def tail_jobs():
    for name in ("mn9", "dirty_1x10x65", "tail_17x19x65"):
        folder = VECTORS / name
        case = json.loads((folder / "case.json").read_text(encoding="utf-8"))
        payload = []
        for file in ("a_packed.bin", "b_packed.bin", "c_packed.bin"):
            data = (folder / file).read_bytes()
            if sha(data) != case["files"][file]["sha256"]:
                raise ValueError(f"{name}/{file} digest mismatch")
            payload.append(data)
        yield name, *(case["job"][dim] for dim in "mnk"), 0x0c, *payload, ""


def prepare(out, source):
    rows, jobs = [], {}
    for name, m, n, k, ext, ab, bb, expected, table in (*cifar_jobs(source), *mnist_jobs(), *tail_jobs()):
        (out / f"{name}.bin").write_bytes(ab + bb)
        (out / f"{name}.tab").write_text(table or "00000000\n" * 96, encoding="utf-8")
        rows.append(f"{name} {m} {n} {k} {ext:x} {len(ab)} {len(bb)} {name}.bin {name}.tab {name}.out")
        jobs[name] = (m, n, k, ext, expected)
    (out / "jobs.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return jobs


def run_sim(out, stall):
    monitor = ROOT / "fpga/zedboard/sim/trace/gemm_trace.sv"
    for log, cmd in [
        ("library", ["vlib", "work"]),
        ("compile", ["vlog", "-sv", "-timescale", "1ns/1ps", *cosim.rtl_sources(), monitor]),
        ("sim", ["vsim", "-c", "work.vgu_layer_tb", "work.gemm_trace", "+JOBS=jobs.txt", *(["+STALL"] if stall else []),
                 "-do", "run -all; quit -f"]),
    ]:
        with (out / f"{log}.log").open("w", encoding="utf-8") as f:
            subprocess.run(cmd, cwd=out, stdout=f, stderr=subprocess.STDOUT, check=True)
    return (out / "sim.log").read_text(encoding="utf-8", errors="replace")


def results(log, jobs, out):
    if f"PASS vgu_layer_tb: {len(jobs)} jobs," not in log or re.search(r"\*\* (Error|Fatal):", log):
        raise ValueError(f"simulation did not pass, see {out / 'sim.log'}")
    rows, counts = {}, {}
    hist = {"AR": {}, "AW": {}}
    for line in log.splitlines():
        count = re.search(r"GEMM_COUNT (\w+) (\d+)", line)
        burst = re.search(r"GEMM_(AR|AW) (\d+) (\d+)", line)
        done = re.search(r"\[LAYER (\S+)\s*\] DONE .* total=(\d+) cyc", line)
        if count:
            counts[count[1]] = int(count[2])
        if burst:
            hist[burst[1]][int(burst[2])] = int(burst[3])
        if not done:
            continue
        name = done[1]
        m, n, k, ext, expected = jobs[name]
        actual = bytes.fromhex((out / f"{name}.out").read_text(encoding="utf-8"))
        mt, nt, q = (m + 7) // 8, (n + 7) // 8, (k + 63) // 64
        bank_bytes = 8 * (k if ext & 4 else q * 64)
        checks = {
            "span": actual == expected, "macs": counts["macs"] == m*n*k,
            "cycles": counts["cycles"] == int(done[2]),
            "ar": counts["ar_bytes"] == counts["r_bytes"] == 2 * mt * nt * bank_bytes,
            "aw": counts["aw_bytes"] == counts["w_bytes"] == len(actual),
            "repeat_b": counts["repeat_b"] == (mt - 1)*nt*q,
            "repeat_bytes": counts["repeat_bytes"] == (mt - 1)*nt*bank_bytes,
        }
        for channel, bins in hist.items():
            prefix = channel.lower()
            checks[channel] = (sum(bins.values()) == counts[prefix + "_bursts"] and
                               sum(size*freq for size, freq in bins.items()) == counts[prefix + "_bytes"])
        if name in rows or not all(checks.values()):
            raise ValueError(f"{name}: {checks}, counters {counts}, see {out}")
        rows[name] = dict(job=name, m=m, n=n, k=k, ext=hex(ext), **counts,
                          pe_cycles=64*counts["cycles"], ar_hist=json.dumps(hist["AR"], sort_keys=True),
                          aw_hist=json.dumps(hist["AW"], sort_keys=True), span_sha256=sha(actual))
        counts, hist = {}, {"AR": {}, "AW": {}}
    if rows.keys() != jobs.keys():
        raise ValueError("incomplete job set")
    return rows.values()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="CIFAR verify.py output, official archive, or diagnostic 0 NHWC i8")
    parser.add_argument("out", type=Path, help="fresh output directory")
    parser.add_argument("--stall", action="store_true", help="use Gate 3b deterministic stalled HP0 model")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    jobs = prepare(args.out, args.source)
    rows = list(results(run_sim(args.out, args.stall), jobs, args.out))
    with (args.out / "trace.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"PASS {len(rows)} jobs, complete C spans and counter checks; {args.out / 'trace.csv'}")


if __name__ == "__main__":
    main()
