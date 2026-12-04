"""Phase B system qualification: CIFAR-10 host firmware (1,000 images x 4 cells) and self-test.

Builds fresh host (gcc) and ARM (arm-none-eabi-gcc) binaries for both cifar10 and vgutest,
runs the 82/0 host VGU self-test, DMA policy compatibility checks, ZB_HOST_NO_WG=1 negative check,
and all 8 host emulation cells ({raw, vgu} x {D2 off, on} x {WG off, on}) across the 100 diagnostic
images and all 1,000 frozen CIFAR-10 images. Optionally cross-checks packed C span digests against
chained RTL summary JSON.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PKG = ROOT / "p3" / "05_cifar10_vgu"
FW = PKG / "raw_baseline"
QUAL = PKG / "qual"


def run_checked(cmd, cwd, log_path, env=None):
    with log_path.open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, text=True)
    if r.returncode != 0:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
        raise RuntimeError(f"command failed (rc={r.returncode}): {cmd}\n{tail}")
    return log_path.read_text(encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--chain-summary", type=Path, help="optional chain_sysqual.json to cross-check packed C spans")
    ap.add_argument("--skip-arm-build", action="store_true")
    args = ap.parse_args()

    ref = args.reference.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()

    # 1. Build host & ARM firmware binaries cleanly.
    builds = {}
    targets = [("host", "bench"), ("host", "vgutest")]
    if not args.skip_arm_build:
        targets += [("board", "bench"), ("board", "vgutest")]
    for target, app in targets:
        bdir = out / f"build_{target}_{app}"
        run_checked([sys.executable, "-B", FW / "build.py", target, bdir, "--app", app],
                    ROOT, logs / f"build_{target}_{app}.log")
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
    st_out = run_checked([vgutest_exe], ROOT, logs / "vgutest_host.log")
    if "vgu selftest: 82 checks, 0 failures" not in st_out:
        raise RuntimeError(f"unexpected vgutest output:\n{st_out}")
    print("PASS vgutest-host: 82 checks, 0 failures", flush=True)

    # 3. Run DMA policy backward-compatibility test.
    run_checked(
        [sys.executable, "-B", QUAL / "test_dma_policy.py", out / "build_host_bench", ref, out / "dma_policy"],
        ROOT, logs / "dma_policy.log",
    )
    print("PASS test_dma_policy.py", flush=True)

    # 4. Negative check: ZB_HOST_NO_WG=1 with --wg on must fail cleanly with exit code 16 (ST_NO_WG).
    bench_exe = out / "build_host_bench" / builds["host_bench"]["executable"]
    no_wg_out = out / "no_wg_probe.bin"
    env_no_wg = dict(os.environ, ZB_HOST_NO_WG="1")
    r = subprocess.run(
        [str(bench_exe), "diagnostic", "vgu", str(ref / "diagnostic.input.bin"), str(no_wg_out), "on", "wg_on"],
        cwd=ROOT, env=env_no_wg, capture_output=True, text=True,
    )
    if r.returncode != 16 or "status=16" not in r.stderr or no_wg_out.exists():
        raise RuntimeError(f"ZB_HOST_NO_WG=1 check failed: rc={r.returncode} stderr={r.stderr!r}")
    print("PASS ZB_HOST_NO_WG=1 -> exit code 16 (ST_NO_WG)", flush=True)

    # 5. Run all 8 CIFAR host cells: {raw, vgu} x {D2 off, on} x {WG off, on}.
    host_runs = {}
    for dma in ("off", "on"):
        for wg in ("off", "on"):
            for mode in ("raw", "vgu"):
                tag = f"{mode}_d2{dma}_wg{wg}"
                rdir = out / f"run_{tag}"
                run_checked(
                    [sys.executable, "-B", FW / "run.py", out / "build_host_bench", ref, rdir,
                     "--mode", mode, "--dma-options", dma, "--wg", wg],
                    ROOT, logs / f"run_{tag}.log",
                )
                s = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
                diag = s["passes"]["diagnostic"]
                brd = s["passes"]["board"]
                if s["result"] != "PASS" or brd["correct"] != 771:
                    raise RuntimeError(f"{tag}: failed or wrong accuracy ({brd['correct']})")
                host_runs[tag] = {
                    "mode": mode,
                    "dma": dma,
                    "wg": wg,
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
                    f"PASS host {tag:16s}: diag=100, board=1000, correct={brd['correct']}/1000, "
                    f"job_ext={diag['job_ext_ctrl']}",
                    flush=True,
                )

    # 6. Cross-check identical 1,000-image logits and predictions across all 8 cells.
    logits_set = {v["board_logits_sha256"] for v in host_runs.values()}
    argmax_set = {v["board_argmax_sha256"] for v in host_runs.values()}
    if len(logits_set) != 1 or len(argmax_set) != 1:
        raise ValueError(f"1,000-image logits/argmax differ across cells: {logits_set} / {argmax_set}")

    # Cross-check identical diagnostic parity across matching modes.
    for mode in ("raw", "vgu"):
        base_tag = f"{mode}_d2off_wgoff"
        base_p = host_runs[base_tag]["diag_parity"]
        for tag, rec in host_runs.items():
            if rec["mode"] == mode and rec["diag_parity"] != base_p:
                raise ValueError(f"diagnostic parity differs between {base_tag} and {tag}")

    # 7. Optional cross-check of VGU packed C spans against chained RTL summary.
    rtl_xcheck = None
    if args.chain_summary:
        chain = json.loads(args.chain_summary.resolve().read_text(encoding="utf-8"))
        rtl_xcheck = {}
        for dma in ("off", "on"):
            for wg in ("off", "on"):
                cname = f"d2{dma}_wg{wg}"
                if cname not in chain["cells"]:
                    continue
                rtl_p = chain["cells"][cname]["packed_spans"]
                fw_p = host_runs[f"vgu_{cname}"]["diag_parity"]
                for layer in ("conv1", "conv2", "conv3", "conv4"):
                    key = f"diagnostic.{layer}.packed_c8"
                    if rtl_p[key]["bytes"] != fw_p[key]["bytes"] or rtl_p[key]["sha256"] != fw_p[key]["sha256"]:
                        raise ValueError(f"RTL vs FW packed_c8 mismatch for {cname}/{key}")
                rtl_xcheck[cname] = "MATCH"
        print(f"PASS RTL vs Host FW packed_c8 cross-check: {rtl_xcheck}", flush=True)

    summary = {
        "status": "PASS",
        "builds": builds,
        "vgutest_host": {"checks": 82, "failures": 0},
        "dma_policy_test": "PASS",
        "no_wg_negative_test": {"env": "ZB_HOST_NO_WG=1", "exit_code": 16, "status": "ST_NO_WG"},
        "board_logits_sha256": next(iter(logits_set)),
        "board_argmax_sha256": next(iter(argmax_set)),
        "board_correct": 771,
        "board_images": 1000,
        "all_cells_identical_logits_and_predictions": True,
        "rtl_packed_c8_xcheck": rtl_xcheck,
        "runs": {
            k: {fk: fv for fk, fv in v.items() if fk != "diag_parity"}
            for k, v in host_runs.items()
        },
        "vgu_packed_c8_digests": {
            f"diagnostic.{l}.packed_c8": host_runs["vgu_d2on_wgon"]["diag_parity"][f"diagnostic.{l}.packed_c8"]
            for l in ("conv1", "conv2", "conv3", "conv4")
        },
    }
    (out / "host_fw_sysqual.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("ALL HOST FIRMWARE CHECKS PASSED")


if __name__ == "__main__":
    main()
