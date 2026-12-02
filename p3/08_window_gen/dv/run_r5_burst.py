"""Extend the premature-B stimulus to the observed third-offer stall window."""

import argparse
import json
from pathlib import Path
import re
import shutil

import run_r5
import run_dv
import run_subsystem as subsystem


def run(matrix, out):
    out.mkdir(parents=True, exist_ok=True)
    for campaign in (run_r5.CAMPAIGN, "r5_response_chain"):
        shutil.copytree(matrix/campaign, out/campaign, dirs_exist_ok=True)
    original = run_dv.TB
    test = original[-1].read_text(encoding="utf-8")
    old = "b_bad_offers == 1 ||"
    new = "(b_bad_offers > 0 && b_bad_offers < 3) ||"
    if test.count(old) != 1:
        raise ValueError("unexpected early-B stimulus")
    top = out/"wg_tb_top.sv"
    top.write_text(test.replace(old,new), encoding="utf-8")
    rows = []
    def record(**data):
        rows.append(data)
        (out/"results.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")

    sources = subsystem.pinned_sources()
    try:
        run_dv.TB = [*original[:-1],top]
        for sim in ("questa","verilator"):
            compile_sim = run_dv.compile_questa if sim == "questa" else run_dv.compile_verilator
            options = [] if sim == "questa" else ["--trace","-j","2","-MAKEFLAGS","OPT_FAST=-O0 OPT_SLOW=-O0"]
            for pp in (0,1):
                files = subsystem.simulator_files(sim,pp,sources,out)
                if not compile_sim(pp,files,options,out):
                    record(sim=sim,pp=pp,result="COMPILE_FAIL")
                    continue
                cases = (("positive",run_r5.CAMPAIGN,"premature_b",()),
                         ("negative",run_r5.CAMPAIGN,"premature_b",("+R5_CONTROL=b_stability",)),
                         ("recovery","r5_response_chain",None,()))
                for label,campaign,case,extra in cases:
                    row,log = run_r5.result(out,sim,pp,campaign,case,extra=extra,tag=label)
                    stall = re.findall(r"R5_DIRTY_B_STALL (\d+)",log)
                    assertions = re.findall(r"SVA P_B_STABLE\s+ante=(\d+) fail=(\d+)",log)
                    successor = re.findall(r"B3_RECOVERED_RESPONSE \S+ r=[1-9]\d* b=[1-9]\d*",log)
                    if label == "negative":
                        ok = (not row["passed"] and row["native"] == 0 and
                              "SVA_FAIL P_B_STABLE" in log)
                    else:
                        ok = (row["passed"] and bool(stall) and int(stall[0])>0 and
                              bool(assertions) and int(assertions[0][0])>0 and int(assertions[0][1])==0)
                        if label == "recovery":
                            ok &= len(successor)==3
                    record(**row,result="PASS" if ok else "FAIL",stalls=stall,
                           b_stability=assertions,successors=len(successor))
    finally:
        run_dv.TB = original
    status = int(any(r["result"]!="PASS" for r in rows))
    (out/"done.json").write_text(json.dumps({"exit": status})+"\n",encoding="utf-8")
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.matrix.resolve(),args.out.resolve()))
