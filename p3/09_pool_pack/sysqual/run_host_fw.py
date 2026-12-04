"""Phase C system qualification: CIFAR-10 host firmware (1,000 images/cell), self-test, PK refusal and fallback.

NOTE: The host target (-DZEDBOARD_HOST_EMULATION) emulates the NPU hardware in software inside
fpga/zedboard/sw/zedboard_npu_driver.c. ARM bare-metal ELFs are also built and checked for link/symbol
hygiene, while physical ZedBoard execution remains NOT_RUN.

Checks:
  1. Fresh host (gcc) and ARM (arm-none-eabi-gcc) builds of cifar10 and vgutest (-Werror)
  2. 82/0 host VGU self-test (vgutest-host.exe)
  3. DMA policy backward-compatibility test (test_dma_policy.py)
  4. Refusal when PK is absent: ZB_HOST_NO_PK=1 + pk_on exits 18 (ST_NO_PK) with no output file;
     ZB_HOST_NO_PK=1 + pk_off succeeds cleanly; raw + pk_on exits 2 (ST_BAD_CONTROL).
  5. Unsupported-shape fallback:
     (a) pk_fallback_host_test.c against untouched zedboard_npu_driver.c (PK_STS 1..5, absent PK,
         unsupported shapes lowered to ARM pool, signed NONE-mode & straddling PK)
     (b) untouched shipping baseline.c compiled with a synthetic model.h having a legal pooled layer
         (12x12x16 -> PK enabled, EXT_CTRL=0x16c) followed by an unsupported pooled shape
         (6x6x12 -> baseline.c use_pk() returns 0, EXT_CTRL=0x6c, ARM fallback), verifying identical
         logits/predictions between pk_off and pk_on.
  6. 1,000 board + 100 diagnostic CIFAR-10 images across all VGU C off/on cells
     (shipping d2on_wgon, d2off_wgon, d2on_wgoff, d2off_wgoff) plus raw shipping control:
     identical board.logits.bin and board.argmax.bin digests, 771/1,000 correct in every cell,
     exact job_ext_ctrl readbacks, and optional cross-check against chained RTL digests.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PKG = ROOT / "p3" / "05_cifar10_vgu"
FW = PKG / "raw_baseline"
QUAL = PKG / "qual"
SW = ROOT / "fpga" / "zedboard" / "sw"

sys.path.insert(0, str(HERE))
from sim_common import make_tool_env  # noqa: E402


def run_checked(cmd, cwd, log_path, env=None):
    with Path(log_path).open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, text=True)
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"command failed (rc={r.returncode}): {cmd}\n{text[-1200:]}")
    return text


def run_baseline_unsupported_shape_fallback(cc, out, logs, env):
    """Compile UNTOUCHED baseline.c with a synthetic 3-layer model.h containing one legal PK layer
    (12x12x16, pool=1) and one unsupported PK layer (6x6x12, hw<8 and N%8!=0, pool=1) + FC, and
    verify baseline.c's own use_pk() enables PK on layer 0 (0x16c), falls back to ARM on layer 1
    (0x6c), and produces identical logits/predictions vs pk_off across 10 images."""
    fdir = out / "baseline_fallback_check"
    fdir.mkdir()
    rng = np.random.default_rng(20261202)
    count = 10
    # Layer 0: 12x12x3 -> conv 12x12x16 -> pool2 -> 6x6x16 (legal PK: hw=12 even in [8,128], m=144<=1024, n=16)
    # Layer 1: 6x6x16 -> conv 6x6x12 -> pool2 -> 3x3x12=108 (UNSUPPORTED PK: hw=6 < 8, n=12 not mult 8)
    # Layer 2: fc 1x4x108
    w0 = rng.integers(-8, 9, size=(16, 27), dtype=np.int8)
    b0 = rng.integers(-50, 51, size=(16,), dtype=np.int32)
    m0_0 = np.full(16, 0x40000000, dtype=np.uint32)
    s0 = np.full(16, 36, dtype=np.uint8)

    w1 = rng.integers(-8, 9, size=(12, 144), dtype=np.int8)
    b1 = rng.integers(-50, 51, size=(12,), dtype=np.int32)
    m0_1 = np.full(12, 0x40000000, dtype=np.uint32)
    s1 = np.full(12, 36, dtype=np.uint8)

    w2 = rng.integers(-8, 9, size=(108, 4), dtype=np.int8)
    b2 = rng.integers(-50, 51, size=(4,), dtype=np.int32)

    def arr_c(name, ctype, arr):
        vals = ",".join(str(int(v)) for v in arr.ravel())
        return f"static const {ctype} {name}[] = {{{vals}}};"

    # Compute packed weight sizes for non-overlapping B addresses starting at 0x10400000.
    def b_size(m, n, k):
        return ((m + 7) // 8) * ((n + 7) // 8) * (((k + 63) & ~63) * 8)

    b_addr0 = 0x10400000
    b_addr1 = b_addr0 + b_size(144, 16, 27)
    b_addr2 = b_addr1 + b_size(36, 12, 144)

    # Diagnostic record sizes (not used in board pass, only needed for result[] array sizing).
    model_h = "\n".join([
        "#define CLASS_COUNT 4",
        "#define JOB_COUNT 3",
        "#define MAX_JOBS 8",
        "#define MAX_ACT (144*16)",
        "#define MAX_PAD_K 192",
        "#define INPUT_BYTES (12*12*3)",
        "#define DIAG_BYTES_RAW 32768",
        "#define DIAG_BYTES_VGU 16384",
        f"#define DIAG_COUNT {count}",
        f"#define BOARD_COUNT {count}",
        "#define C_GUARD_BYTES 4096",
        "#define RUN_MAGIC 0x43494632u",
        "#define CONTROL_BASE UINT32_C(0x10fe0000)",
        "static const uint8_t model_sha256[32] = {0};",
        "static const uint8_t firmware_sha256[32] = {0};",
        arr_c("l0_w", "int8_t", w0),
        arr_c("l0_bias", "int32_t", b0),
        arr_c("l0_m0", "uint32_t", m0_0),
        arr_c("l0_shift", "uint8_t", s0),
        arr_c("l1_w", "int8_t", w1),
        arr_c("l1_bias", "int32_t", b1),
        arr_c("l1_m0", "uint32_t", m0_1),
        arr_c("l1_shift", "uint8_t", s1),
        arr_c("l2_w", "int8_t", w2),
        arr_c("l2_bias", "int32_t", b2),
        "static const struct layer layers[JOB_COUNT] = {",
        f"  {{12, 3, 16, 27, 144, 1, 1, 1, l0_w, l0_bias, l0_m0, l0_shift, 0x{b_addr0:x}u}},",
        f"  {{6, 16, 12, 144, 36, 1, 1, 1, l1_w, l1_bias, l1_m0, l1_shift, 0x{b_addr1:x}u}},",
        f"  {{1, 1, 4, 108, 1, 0, 0, 0, l2_w, l2_bias, NULL, NULL, 0x{b_addr2:x}u}},",
        "};",
        "",
    ])
    (fdir / "model.h").write_text(model_h, encoding="utf-8")

    exe = fdir / "baseline_fallback-host.exe"
    run_checked(
        [cc, "-O2", "-Wall", "-Wextra", "-Werror", "-std=gnu11",
         "-DZEDBOARD_HOST_EMULATION", f"-I{fdir}", f"-I{SW}",
         SW / "zedboard_npu_driver.c", FW / "baseline.c", "-o", exe],
        ROOT, logs / "build_baseline_fallback.log", env=env,
    )

    inp = fdir / "inputs.bin"
    inp.write_bytes(rng.integers(-64, 65, size=(count, 12, 12, 3), dtype=np.int8).tobytes())
    out_off = fdir / "out_pkoff.bin"
    out_on = fdir / "out_pkon.bin"

    run_checked([exe, "board", "vgu", inp, out_off, "on", "wg_off", "pk_off"],
                ROOT, logs / "run_baseline_fallback_pkoff.log", env=env)
    run_checked([exe, "board", "vgu", inp, out_on, "on", "wg_off", "pk_on"],
                ROOT, logs / "run_baseline_fallback_pkon.log", env=env)

    hdr_fmt = struct.Struct("<4IQ2I4I8I32s32s")
    d_off = out_off.read_bytes()
    d_on = out_on.read_bytes()
    h_off = hdr_fmt.unpack_from(d_off)
    h_on = hdr_fmt.unpack_from(d_on)
    ext_off = [hex(x) for x in h_off[11:14]]
    ext_on = [hex(x) for x in h_on[11:14]]
    if ext_off != ["0x6c", "0x6c", "0xc"]:
        raise RuntimeError(f"baseline fallback pk_off unexpected job_ext: {ext_off}")
    if ext_on != ["0x16c", "0x6c", "0xc"]:
        raise RuntimeError(f"baseline fallback pk_on unexpected job_ext: {ext_on} (expected 0x16c, 0x6c, 0xc)")

    rec_dtype = np.dtype([("logits", "<i4", (4,)), ("pred", "<u4"), ("res", "<u4"),
                          ("stages", "<u8", (3, 5)), ("e2e", "<u8")])
    r_off = np.frombuffer(d_off, dtype=rec_dtype, offset=hdr_fmt.size)
    r_on = np.frombuffer(d_on, dtype=rec_dtype, offset=hdr_fmt.size)
    if not np.array_equal(r_off["logits"], r_on["logits"]) or not np.array_equal(r_off["pred"], r_on["pred"]):
        raise RuntimeError("baseline fallback pk_on logits/predictions differ from pk_off!")

    print(f"PASS baseline.c unsupported-shape fallback: pk_off={ext_off}, pk_on={ext_on}, 10/10 logits exact",
          flush=True)
    return {
        "status": "PASS",
        "samples": count,
        "layer0_legal_shape": "12x12x16 pool=1",
        "layer1_unsupported_shape": "6x6x12 pool=1 (hw<8, N%8!=0)",
        "job_ext_pk_off": ext_off,
        "job_ext_pk_on": ext_on,
        "logits_sha256": hashlib.sha256(r_on["logits"].tobytes()).hexdigest(),
        "identical_logits_and_predictions": True,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--chain-summary", type=Path, help="optional chain_sysqual.json to cross-check RTL digests")
    ap.add_argument("--skip-arm-build", action="store_true")
    args = ap.parse_args()

    ref = args.reference.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()
    env = make_tool_env(out)

    # 1. Build host & ARM firmware binaries cleanly (-Werror).
    builds = {}
    targets = [("host", "bench"), ("host", "vgutest")]
    if not args.skip_arm_build:
        targets += [("board", "bench"), ("board", "vgutest")]
    for target, app in targets:
        bdir = out / f"build_{target}_{app}"
        run_checked([sys.executable, "-B", FW / "build.py", target, bdir, "--app", app],
                    ROOT, logs / f"build_{target}_{app}.log", env=env)
        meta = json.loads((bdir / "build.json").read_text(encoding="utf-8"))
        builds[f"{target}_{app}"] = {
            "executable": meta["executable"],
            "executable_sha256": meta["executable_sha256"],
            "firmware_sha256": meta["firmware_sha256"],
            "model_sha256": meta["model_sha256"],
            "compiler": meta["compiler"],
            "done_pc": meta.get("done_pc"),
        }
        print(f"BUILT {target}/{app}: {meta['executable']} ({meta['executable_sha256'][:12]}...)", flush=True)

    # 2. Run 82/0 host VGU self-test.
    vgutest_exe = out / "build_host_vgutest" / builds["host_vgutest"]["executable"]
    st_out = run_checked([vgutest_exe], ROOT, logs / "vgutest_host.log", env=env)
    if "vgu selftest: 82 checks, 0 failures" not in st_out:
        raise RuntimeError(f"unexpected vgutest output:\n{st_out}")
    print("PASS vgutest-host: 82 checks, 0 failures (host emulation)", flush=True)

    # 3. Run DMA policy backward-compatibility test.
    run_checked(
        [sys.executable, "-B", QUAL / "test_dma_policy.py", out / "build_host_bench", ref, out / "dma_policy"],
        ROOT, logs / "dma_policy.log", env=env,
    )
    print("PASS test_dma_policy.py", flush=True)

    # 4. PK refusal & control negative checks.
    bench_exe = out / "build_host_bench" / builds["host_bench"]["executable"]
    no_pk_out = out / "no_pk_probe.bin"
    env_no_pk = dict(env, ZB_HOST_NO_PK="1")
    r = subprocess.run(
        [str(bench_exe), "diagnostic", "vgu", str(ref / "diagnostic.input.bin"), str(no_pk_out),
         "on", "wg_on", "pk_on"],
        cwd=ROOT, env=env_no_pk, capture_output=True, text=True,
    )
    (logs / "no_pk_refusal.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode != 18 or "status=18" not in r.stderr or no_pk_out.exists():
        raise RuntimeError(f"ZB_HOST_NO_PK=1 + pk_on check failed: rc={r.returncode} stderr={r.stderr!r}")
    print("PASS ZB_HOST_NO_PK=1 + pk_on -> exit 18 (ST_NO_PK), no output file", flush=True)

    # Verify ZB_HOST_NO_PK=1 with pk_off still passes cleanly.
    no_pk_ok = out / "no_pk_pkoff_diag.bin"
    run_checked(
        [bench_exe, "diagnostic", "vgu", ref / "diagnostic.input.bin", no_pk_ok, "on", "wg_on", "pk_off"],
        ROOT, logs / "no_pk_pkoff_ok.log", env=env_no_pk,
    )
    print("PASS ZB_HOST_NO_PK=1 + pk_off -> exit 0 (runs without PK)", flush=True)

    # Verify raw + pk_on is refused with exit 2 (ST_BAD_CONTROL).
    raw_pk_out = out / "raw_pk_probe.bin"
    r2 = subprocess.run(
        [str(bench_exe), "diagnostic", "raw", str(ref / "diagnostic.input.bin"), str(raw_pk_out),
         "on", "wg_on", "pk_on"],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    (logs / "raw_pk_refusal.log").write_text(r2.stdout + r2.stderr, encoding="utf-8")
    if r2.returncode != 2 or "status=2" not in r2.stderr or raw_pk_out.exists():
        raise RuntimeError(f"raw + pk_on check failed: rc={r2.returncode} stderr={r2.stderr!r}")
    print("PASS raw + pk_on -> exit 2 (ST_BAD_CONTROL), no output file", flush=True)

    # 5. Unsupported-shape fallback tests (driver harness + untouched baseline.c synthetic model).
    cc = shutil.which("gcc")
    if not cc:
        raise RuntimeError("gcc not found on PATH")
    fb_exe = out / "pk_fallback_host_test.exe"
    run_checked(
        [cc, "-O2", "-Wall", "-Wextra", "-Werror", "-DZEDBOARD_HOST_EMULATION",
         f"-I{SW}", SW / "zedboard_npu_driver.c", HERE / "pk_fallback_host_test.c", "-o", fb_exe],
        ROOT, logs / "build_pk_fallback_host_test.log", env=env,
    )
    fb_out = run_checked([fb_exe], ROOT, logs / "run_pk_fallback_host_test.log", env=env)
    if "PASS pk_fallback_host_test: 17 checks, 0 failures" not in fb_out:
        raise RuntimeError(f"pk_fallback_host_test unexpected output:\n{fb_out}")
    print("PASS pk_fallback_host_test: 17/17 checks (PK_STS 1..5, absent PK, ARM fallback, signed NONE)", flush=True)

    baseline_fb = run_baseline_unsupported_shape_fallback(cc, out, logs, env)

    # 6. Run 1,000 board + 100 diag CIFAR-10 images across all cells (C off/on x D2/WG + raw shipping).
    cell_specs = [
        ("vgu_d2on_wgon_pkoff",  "vgu", "on",  "on",  "off"),
        ("vgu_d2on_wgon_pkon",   "vgu", "on",  "on",  "on"),
        ("vgu_d2off_wgon_pkoff", "vgu", "off", "on",  "off"),
        ("vgu_d2off_wgon_pkon",  "vgu", "off", "on",  "on"),
        ("vgu_d2on_wgoff_pkoff", "vgu", "on",  "off", "off"),
        ("vgu_d2on_wgoff_pkon",  "vgu", "on",  "off", "on"),
        ("vgu_d2off_wgoff_pkoff","vgu", "off", "off", "off"),
        ("vgu_d2off_wgoff_pkon", "vgu", "off", "off", "on"),
        ("raw_d2on_wgon_pkoff",  "raw", "on",  "on",  "off"),
    ]
    host_runs = {}
    for tag, mode, dma, wg, pk in cell_specs:
        rdir = out / f"run_{tag}"
        run_checked(
            [sys.executable, "-B", FW / "run.py", out / "build_host_bench", ref, rdir,
             "--mode", mode, "--dma-options", dma, "--wg", wg, "--pk", pk],
            ROOT, logs / f"run_{tag}.log", env=env,
        )
        s = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
        diag = s["passes"]["diagnostic"]
        brd = s["passes"]["board"]
        if s["result"] != "PASS" or brd["correct"] != 771 or brd["samples"] != 1000 or diag["samples"] != 100:
            raise RuntimeError(f"{tag}: failed or wrong accuracy/count ({brd['correct']}/{brd['samples']})")
        host_runs[tag] = {
            "mode": mode,
            "dma": dma,
            "wg": wg,
            "pk": pk,
            "result": s["result"],
            "diag_samples": diag["samples"],
            "board_samples": brd["samples"],
            "correct": brd["correct"],
            "job_ext_ctrl": diag["job_ext_ctrl"],
            "board_logits_sha256": brd["parity"]["board.logits.bin"]["sha256"],
            "board_argmax_sha256": brd["parity"]["board.argmax.bin"]["sha256"],
            "diag_parity": diag["parity"],
        }
        print(
            f"PASS host {tag:22s}: diag=100, board=1000, correct={brd['correct']}/1000, "
            f"ext={diag['job_ext_ctrl']}",
            flush=True,
        )

    # Verify identical 1,000-image logits and predictions across every cell.
    logits_set = {v["board_logits_sha256"] for v in host_runs.values()}
    argmax_set = {v["board_argmax_sha256"] for v in host_runs.values()}
    if len(logits_set) != 1 or len(argmax_set) != 1:
        raise ValueError(f"1,000-image logits/argmax differ across cells: {logits_set} / {argmax_set}")

    # Verify diagnostic common boundaries match across all VGU cells (C off and C on).
    common_diag = (
        "diagnostic.input.bin", "diagnostic.conv1.packed_c8", "diagnostic.conv1.out.bin",
        "diagnostic.pool1.out.bin", "diagnostic.conv3.packed_c8", "diagnostic.conv3.out.bin",
        "diagnostic.pool2.out.bin", "diagnostic.flatten.bin", "diagnostic.fc10.acc.bin",
        "diagnostic.logits.bin", "diagnostic.argmax.bin",
    )
    base_diag = host_runs["vgu_d2on_wgon_pkoff"]["diag_parity"]
    for tag, rec in host_runs.items():
        if rec["mode"] != "vgu":
            continue
        for k in common_diag:
            if rec["diag_parity"][k] != base_diag[k]:
                raise ValueError(f"diagnostic boundary {k} differs in {tag}")

    # Optional cross-check against chained RTL summary.
    rtl_xcheck = None
    if args.chain_summary:
        chain = json.loads(args.chain_summary.resolve().read_text(encoding="utf-8"))
        rtl_xcheck = {}
        for cname, cdata in chain["cells"].items():
            htag = f"vgu_{cname}"
            if htag not in host_runs:
                continue
            fw_p = host_runs[htag]["diag_parity"]
            for pkey, pval in cdata["packed_spans"].items():
                if fw_p[pkey]["bytes"] != pval["bytes"] or fw_p[pkey]["sha256"] != pval["sha256"]:
                    raise ValueError(f"RTL vs FW mismatch on {cname}/{pkey}")
            for bname in ("pool1.out", "pool2.out", "flatten", "logits", "argmax"):
                fkey = f"diagnostic.{bname}.bin"
                bval = cdata["boundaries"][bname]
                if fw_p[fkey]["bytes"] != bval["bytes"] or fw_p[fkey]["sha256"] != bval["sha256"]:
                    raise ValueError(f"RTL vs FW mismatch on {cname}/{bname}")
            rtl_xcheck[cname] = "MATCH"
        print(f"PASS RTL vs Host FW cross-check: {rtl_xcheck}", flush=True)

    summary = {
        "status": "PASS",
        "host_emulation_disclaimer": (
            "Host firmware binaries are compiled with -DZEDBOARD_HOST_EMULATION: the host CPU "
            "emulates the NPU hardware in software inside zedboard_npu_driver.c. ARM bare-metal "
            "ELFs are built and link-checked only; physical ZedBoard execution is NOT_RUN."
        ),
        "builds": builds,
        "vgutest_host": {"checks": 82, "failures": 0},
        "dma_policy_test": "PASS",
        "pk_negative_controls": {
            "zb_host_no_pk_with_pk_on": {"exit_code": 18, "status": "ST_NO_PK", "output_written": False},
            "zb_host_no_pk_with_pk_off": {"exit_code": 0, "status": "ST_OK"},
            "raw_mode_with_pk_on": {"exit_code": 2, "status": "ST_BAD_CONTROL", "output_written": False},
        },
        "pk_fallback_driver_test": {"checks": 17, "failures": 0, "status": "PASS"},
        "baseline_unsupported_shape_fallback": baseline_fb,
        "board_logits_sha256": next(iter(logits_set)),
        "board_argmax_sha256": next(iter(argmax_set)),
        "board_correct": 771,
        "board_images": 1000,
        "cells_tested": len(host_runs),
        "all_cells_identical_logits_and_predictions": True,
        "rtl_xcheck": rtl_xcheck,
        "runs": {
            k: {fk: fv for fk, fv in v.items() if fk != "diag_parity"}
            for k, v in host_runs.items()
        },
    }
    (out / "host_fw_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("ALL PHASE C HOST FIRMWARE CHECKS PASSED")


if __name__ == "__main__":
    main()
