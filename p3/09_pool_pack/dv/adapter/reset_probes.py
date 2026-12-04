"""Run diagnostic-only reset probes with independent clean replays."""
import argparse
import os
from pathlib import Path

import mutate
from mutation_cases import BASE_CASES, apply
from run_qualification import ROOT, runner

ISOLATED = "abort_mid_emit"
ERROR_JOB = "bresp_slverr_nonfinal_cmd"


def isolate(base, fixtures, sources, rtl):
    for engine in mutate.SIMS:
        work = base / "isolated" / engine
        scratch = mutate.persist_build(work, fixtures)
        files = [str(scratch / p.name if p.name in rtl else p) for p in sources]
        for kind in ("clean", "M05_state"):
            log_dir = work / kind
            log_dir.mkdir(exist_ok=True)
            changed = rtl if kind == "clean" else apply(rtl, kind, BASE_CASES)
            for name, text in changed.items():
                (scratch / name).write_text(text, encoding="utf-8")
            if not mutate.compile_one(engine, work, files, log_dir):
                print(engine, kind, "COMPILE_FAIL", flush=True)
                break
            mutate.ram()
            run = runner.run_one(engine, "smoke", 1, 0, ["+CHECK_BIND", f"+ONLY_JOB={ISOLATED}"],
                                 work, 240, expected_jobs=1)
            log = (work / run["log"]).replace(log_dir / "isolated.log")
            output = log.read_text(encoding="utf-8")
            if kind == "clean":
                passed = (run["native_exit"] == 0 and len(run["markers"]) == 1
                          and run["markers"][0].startswith("C3_RESULT PASS ") and "DUT_ASSERT" not in output)
                print(engine, kind, "PASS" if passed else "CONTROL_FAIL", run["native_exit"], flush=True)
                if not passed:
                    break
            else:
                run["verdict"] = "CHECK_FAILURE"
                verdict, names = mutate.classify(output, run, BASE_CASES[kind][1])
                print(engine, kind, verdict, run["native_exit"], names, flush=True)


def error_reset(base, fixtures, sources):
    work = base / "error-reset"
    mutate.persist_build(work, fixtures)
    tb = runner.TB[-1].read_text(encoding="utf-8")
    anchor = '''        csr_wr(R_IRQ_ST, 32'h3); csr_wr(R_CONTROL, 32'h2);
        t0 = cyc;
        do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 5000);
        if (st != ST_IDLE) sb_error("CHK_BRESP_RECOVER_IDLE");'''
    pool = "dut.subsystem.u_npu_wrapper.core.u_pool_pack"
    def snapshot(phase):
        return (f'        $display("S10 {phase} status=%0d pending=%0d live=%0d fsm=%0d ack=%0d", '
                f'st, {pool}.pend_q, {pool}.live_q, {pool}.state_q, s10_reset_ack);')
    replacement = "\n".join((
        snapshot("BEFORE"), "        csr_wr(R_CONTROL, 32'h2);",
        "        t0 = cyc;",
        "        do csr_rd(R_STATUS, st); while (st != ST_IDLE && (cyc - t0) < 5000);",
        snapshot("AFTER"), "        csr_wr(R_IRQ_ST, 32'h3);"))
    if tb.count(anchor) != 1:
        raise ValueError("S10 probe cannot identify the write-error branch")
    end = tb.rindex("endmodule")
    tb = tb[:end] + """  integer s10_reset_ack = 0;
  always @(posedge clk)
    if (dut.subsystem.u_npu_wrapper.core.reset_ack) s10_reset_ack++;
""" + tb[end:]
    probe = work / "pk_tb_top.sv"
    probe.write_text(tb.replace(anchor, replacement), encoding="utf-8")
    runner.TB[-1] = probe
    if not mutate.compile_one("questa", work, [str(p) for p in sources], work):
        raise RuntimeError("S10 probe compile failed")
    mutate.ram()
    run = runner.run_one("questa", "smoke", 1, 0, ["+CHECK_BIND", f"+ONLY_JOB={ERROR_JOB}"],
                         work, 240, expected_jobs=1)
    print("S10", run["native_exit"], run["markers"], flush=True)
    for line in (work / run["log"]).read_text(encoding="utf-8").splitlines():
        if "S10 " in line:
            print(line, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    base = args.build.resolve()
    if ROOT / "obj_dir" not in base.parents:
        parser.error("build must be in obj_dir")
    fixtures = {c: args.baseline.resolve() / "replay" / c for c in mutate.CAMPAIGNS}
    for name in ("temp", "ccache"):
        (base / name).mkdir(parents=True, exist_ok=True)
    temp = str(base / "temp")
    os.environ.update(TEMP=temp, TMP=temp, TMPDIR=temp, CCACHE_DIR=str(base / "ccache"),
                      CCACHE_MAXSIZE="2G", WSLENV=os.environ.get("WSLENV", "").strip(":") +
                      ":TMPDIR/p:CCACHE_DIR/p:CCACHE_MAXSIZE")
    sources, rtl = mutate.production_sources()
    isolate(base, fixtures, sources, rtl)
    error_reset(base, fixtures, sources)


if __name__ == "__main__":
    main()
