"""Compare paired ZedBoard MNIST runs. Usage: compare_cnn_postproc.py RAW FUSED ARCHIVE.

Read the three result directories and print JSON. Exit nonzero for missing evidence,
incompatible benchmark conditions, incomplete inference, or CPU parity failures.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import median


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def measure(path):
    summary = read_json(path / "summary.json")
    with (path / "results.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if (summary["backend"] != "board" or summary["mode"] != "mnist"
            or summary["npu_path"] != "turbo" or summary["pl_clock_mhz"] != 100
            or summary.get("diagnostic") or summary.get("offset", 0) != 0
            or summary["images"] != 10000 or len(rows) != 10000):
        raise ValueError(f"{path}: requires a timed 10,000-image Turbo board run at 100 MHz")
    predictions = []
    for i, r in enumerate(rows):
        if int(r["idx"]) != i or r["cnn_bitexact"] != "1" or r["cnn_npu"] != r["cnn_cpu"]:
            raise ValueError(f"{path}: index or CPU parity failure at image {i}")
        predictions.append((r["label"], r["cnn_npu"]))
    correct = sum(label == pred for label, pred in predictions)
    if summary["cnn"]["bit_exact_vs_cpu"] != len(rows) or summary["cnn"]["correct"] != correct:
        raise ValueError(f"{path}: summary and CSV disagree")
    times = sorted(float(r["cnn_npu_us"]) for r in rows)
    return summary, predictions, dict(mean_us=summary["cnn"]["avg_npu_path_us"],
                                     median_us=median(times), p95_us=times[9499],
                                     correct=correct, cpu_matches=len(rows),
                                     mean_pl_cycles=summary["cnn"]["avg_pl_cycles"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "fused", "archive"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    raw, fused, archive = [measure(p) for p in (args.raw, args.fused, args.archive)]
    for mode, result in (("raw", raw), ("fused", fused)):
        if result[0].get("cnn_output") != mode or result[0].get("configured_pl_hz") != 100000000:
            raise ValueError(f"{mode}: firmware mode or configured PL clock mismatch")
    for field in ("image_sha256", "batch", "dma_opts"):
        if raw[0].get(field) is None or raw[0][field] != fused[0].get(field):
            raise ValueError(f"Paired runs disagree on {field}")
    if raw[0]["flags"] ^ fused[0]["flags"] != (16 | 32):
        raise ValueError("Paired benchmark flags differ beyond the requested output layout")
    if raw[1] != fused[1] or raw[1] != archive[1]:
        raise ValueError("Per-image labels or CNN predictions differ")
    raw_hashes = read_json(args.raw / "artifacts.json")
    fused_hashes = read_json(args.fused / "artifacts.json")
    for name in ("zedboard_soc_wrapper.bit", "zedboard_soc_wrapper.xsa", "zedboard_npu_demo.elf",
                 "zedboard_demo_symbols.tcl", "ps7_init.tcl"):
        if raw_hashes[name]["sha256"] != fused_hashes[name]["sha256"]:
            raise ValueError(f"Paired runs disagree on {name}")
    archive_csv = hashlib.sha256((args.archive / "results.csv").read_bytes()).hexdigest()
    if archive_csv != "5d6f6a6c0f92d166aed93baaca5fbe80481f6c7e9f10ecb19928994c82279bf5":
        raise ValueError("Archived CSV differs from the approved baseline")
    print(json.dumps(dict(raw=raw[2], fused=fused[2], historical=archive[2],
                          paired_speedup=raw[2]["mean_us"] / fused[2]["mean_us"],
                          historical_over_fused=archive[2]["mean_us"] / fused[2]["mean_us"],
                          historical_over_raw=archive[2]["mean_us"] / raw[2]["mean_us"]),
                     indent=2))


if __name__ == "__main__":
    main()
