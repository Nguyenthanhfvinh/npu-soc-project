"""Targeted subsystem replays and supplemental vectors for B3 Part 2."""

import argparse
import itertools
import json
from pathlib import Path
import re
import sys

import run_dv
from run_subsystem import QUESTA_ERROR

sys.path.insert(0, str(run_dv.DV / "oracle"))
import wg_oracle as oracle

SUPPLEMENTAL = ("mixed_address", "single_address", "compat", "faults", "resets", "tme", "ready_aux", "abort_sweep")


def supplemental(build, campaign, pp=1):
    aperture = dict(h=4, w=8, cin=3, pad=1, n=8)
    offsets = dict(a=oracle.A_DEF, b=oracle.B_DEF, c=oracle.C_DEF)
    mixed = [
        oracle.Job(name=f"wrap_{wrap}_align_{align}", **aperture, **{
            f"{wrap}_base": (1 << 64) - 8, f"{align}_base": offsets[align] + 1})
        for wrap, align in itertools.permutations(offsets, 2)
    ]
    mixed.extend([
        oracle.Job(name="wrap_all", **aperture, **{f"{x}_base": (1 << 64) - 8 for x in offsets}),
        oracle.Job(name="align_all", **aperture, **{f"{x}_base": offsets[x] + 1 for x in offsets}),
        oracle.Job(name="overlap_and_region", **aperture, a_base=0x11000000, b_base=0x11000000),
        oracle.Job(name="align_overlap_region", **aperture, a_base=0x11000001, b_base=0x11000001),
        oracle.Job(name="geometry_align_wrap", **aperture, gemm_m=31, a_base=(1 << 64) - 8,
                   b_base=offsets["b"] + 1),
    ])
    single = [
        oracle.Job(name=f"{kind}_{operand}", **aperture, **{f"{operand}_base": address})
        for operand in offsets
        for kind, address in (("align", offsets[operand] + 1), ("wrap", (1 << 64) - 8),
                              ("region", 0x11000000))
    ]
    single.extend(oracle.Job(name=f"overlap_{first}{second}", **aperture,
                             **{f"{second}_base": offsets[first]})
                  for first, second in itertools.combinations(offsets, 2))
    compat = [
        oracle.Job(name=f"wg{wg}_vgu{vgu}_trim{trim}_pipe{pipe}", h=4, w=9, cin=13, pad=1, n=9,
                   wg_en=wg, vgu_en=vgu, trim_k=trim, dma_pipe=pipe, seed=20261202,
                   stage_geom=None if wg else 0)
        for wg, vgu, trim, pipe in itertools.product((0, 1), repeat=4)
    ]
    stress_shape = dict(h=8, w=11, cin=13, pad=1, n=16)
    faults = [oracle.Job(name=f"fault_{kind}", **stress_shape, fault_mode=i)
              for i, kind in enumerate(("rid", "early", "late", "rresp", "bresp", "early_with_drain"), 1)]
    resets = [oracle.Job(name=f"reset_{kind}", **stress_shape, reset_phase=i)
              for i, kind in enumerate(("ar_stall", "r_middle", "rlast", "gather_second",
                                        "bank0", "bank1", "collect", "b_pending", "command_drain"), 1)]
    if not pp:
        resets = [job for job in resets if job.reset_phase != 6]
    recovery = oracle.Job(name="successor", **stress_shape, seed=20261203)
    faults = [job for fault in faults for job in
              (fault, oracle.Job(name=f"after_{fault.name}", **stress_shape, seed=recovery.seed))]
    aux = [oracle.Job(name="ready_tme", **stress_shape, dma_pipe=1, tme_overlap=1),
           oracle.Job(name="ready_isolate", **stress_shape, dma_pipe=1, isolate_probe=1)]
    sweep = [oracle.Job(name=f"abort_{kind}_{delay}", h=7 if kind == "tail" else 8, w=width, cin=cin, n=9, pad=1,
                        abort_after=start, abort_delay=delay)
             for kind, width, cin, start in (("fast", 8, 16, 3), ("gather", 11, 13, 235),
                                             ("tail", 9, 7, 932))
             for delay in range(8)]
    jobs = {"mixed_address": mixed, "single_address": single, "compat": compat,
            "faults": faults, "resets": [*resets, recovery],
            "tme": [oracle.Job(name="wg_tme", **stress_shape, tme_overlap=1, dma_pipe=1)],
            "ready_aux": aux, "abort_sweep": sweep}[campaign]
    directory = build / campaign
    directory.mkdir(parents=True, exist_ok=True)
    shared = {"index": {}}
    (directory / "campaign.txt").write_text(
        "".join(f"{j.name}\n" for j in jobs), encoding="utf-8")
    records = [oracle.emit_job(j, directory, True, shared) for j in jobs]
    required = sorted({b for r in records for b in r["cov"]})
    (directory / "required_bins.txt").write_text(
        "".join(f"{b}\n" for b in required), encoding="utf-8")
    (directory / "manifest.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8")


def replay(build, sim, pp, campaign, seed, bp, case=None, trace=False, timeout=90, tag=None, extra=()):
    lib = build / (f"questa_pp{pp}" if sim == "questa" else f"vl_pp{pp}")
    stem = f"replay_{sim}_{campaign}_pp{pp}_s{seed}_bp{bp}"
    if case:
        stem += f"_{case}"
    if tag:
        stem += f"_{tag}"
    plus = [f"+VEC=../{campaign}", f"+SEED={seed}", f"+BP={bp}"]
    plus.extend(extra)
    if case:
        plus.append(f"+ONLY_JOB={case}")
    if sim == "questa":
        tcl = "onerror {quit -code 1}; "
        if trace:
            tcl += f"vcd file ../{stem}.vcd; vcd add /wg_tb_top/*; "
        tcl += "run -all; quit -code 0"
        access = ["-voptargs=+acc"] if trace else []
        cmd = ["vsim", "-c", "-onfinish", "stop", "-l", f"{stem}.transcript", *access,
               "wg_tb_top", *plus, "-do", tcl]
    else:
        if trace:
            plus.append(f"+B3_TRACE=../{stem}.vcd")
        cmd = ["wsl", "--cd", run_dv.wsl_path(lib), "-e", "timeout", f"{timeout}s", "./wg_tb", *plus]
    code, log = run_dv.sh(cmd, lib, timeout + 10)
    log_path = build / (stem + ".log")
    log_path.write_text(log, encoding="utf-8")
    marker = [m.group(1) for line in log.splitlines() if (m := run_dv.MARKER_RE.fullmatch(line.strip()))]
    print(f"{log_path.name}: exit={code} {marker}", flush=True)
    return code, marker, log


def mixed_readbacks(build, log, case):
    manifest = json.loads((build / "mixed_address/manifest.json").read_text(encoding="utf-8"))
    expected = {row["name"]: row for row in manifest if case is None or case == row["name"]}
    changes = {}
    records = []
    fields = {"ERROR_CODE": "err", "WG_REASON": "reason"}
    for line in log.splitlines():
        error = re.search(r"\bSB_ERR (.*)", line)
        if error:
            comparison = re.fullmatch(r"CHK_(ERROR_CODE|WG_REASON): got (\d+) expected (\d+)",
                                      error.group(1).strip())
            if not comparison:
                raise ValueError(error.group(1))
            field, seen, wanted = comparison.groups()
            changes[fields[field]] = (int(seen), int(wanted))
        job = re.search(r"\[job \d+ \S*/(\w+)\] (?:PASS|FAIL) \((\d+) errors,", line)
        if job:
            name, errors = job.groups()
            ref = expected.pop(name)
            if int(errors) != len(changes):
                raise ValueError(f"{name}: unexpected scoreboard errors")
            observation = {"name": name}
            for field in fields.values():
                wanted = ref[f"exp_{field}"]
                seen, compared = changes.get(field, (wanted, wanted))
                if compared != wanted:
                    raise ValueError(f"{name}: unexpected comparison value for {field}")
                observation.update({field: seen, f"expected_{field}": wanted})
            records.append(observation)
            changes.clear()
    if expected or changes:
        raise ValueError("incomplete mixed-address replay")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--sim", required=True, choices=("questa", "verilator"))
    parser.add_argument("--pp", required=True, type=int, choices=(0, 1))
    parser.add_argument("--campaign", required=True,
                        choices=("smoke", "full", *SUPPLEMENTAL))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--bp", type=int, choices=(0, 1), default=1)
    parser.add_argument("--case")
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.campaign in SUPPLEMENTAL:
        supplemental(build, args.campaign, args.pp)
    code, markers, log = replay(build, args.sim, args.pp, args.campaign, args.seed, args.bp,
                              args.case, args.trace)
    counters = run_dv.COUNTERS_RE.fullmatch(markers[0]) if len(markers) == 1 else None
    if code or not counters or QUESTA_ERROR.search(log):
        return 1
    jobs, _, _, sva, _, hit, bins, seed, bp, pp = map(int, counters.groups())
    if (seed, bp, pp) != (args.seed, args.bp, args.pp) or sva:
        return 1
    if args.campaign == "mixed_address":
        records = mixed_readbacks(build, log, args.case)
        if jobs != len(records):
            return 1
        suffix = f"_{args.case}" if args.case else ""
        name = f"mixed_{args.sim}_pp{pp}_s{seed}_bp{bp}{suffix}.json"
        (build / name).write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
        return int(not markers[0].startswith("B3_RESULT PASS "))
    if args.campaign in SUPPLEMENTAL and not args.case:
        required = (build / args.campaign / "required_bins.txt").read_text(encoding="utf-8")
        manifest = json.loads((build / args.campaign / "manifest.json").read_text(encoding="utf-8"))
        if jobs != len(manifest) or not hit == bins == len(required.splitlines()):
            return 1
    return int(not markers[0].startswith("B3_RESULT PASS "))


if __name__ == "__main__":
    sys.exit(main())
