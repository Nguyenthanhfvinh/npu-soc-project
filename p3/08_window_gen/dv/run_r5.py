"""R5 directed vectors, negative controls and baseline transfer reconciliation."""

import argparse
from dataclasses import replace
import hashlib
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess

import replay_subsystem as replay
import run_dv
import run_subsystem as subsystem

ORACLE = replay.oracle
SHAPE = dict(h=6, w=11, cin=13, pad=1, n=11)
BASELINE = "bb5a551"
CAMPAIGN = "r5_directed"
SIMS = ("questa", "verilator")
OLDER = ("mixed_address", "single_address", "compat", "faults", "resets",
         "tme", "ready_aux", "abort_sweep")
CONTROLS = (
    ("unsolicited_r", "unsolicited_r", "CHK_UNSOLICITED_R_DISCARD"),
    ("unsolicited_b", "unsolicited_b", "CHK_UNSOLICITED_B_DISCARD"),
    ("premature_b", "b_stability", "SVA_FAIL P_B_STABLE"),
    ("final_b", "final_b", "CHK_R5_DONE_BEFORE_B"),
    ("row_phase", "row", "CHK_R5_PRIVATE_ROW"),
    ("row_phase", "action_index", "CHK_R5_PRIVATE_INDEX"),
    ("row_phase", "perf", "CHK_R5_LAST_RD"),
    ("action_max", "action_limit", "CHK_R5_ACTION_LIMIT"),
    ("vgu_m0_bad", "coefficient", "CHK_ERROR_CODE"),
    ("b_out_packed", "span", "CHK_ERROR_CODE"),
    ("c_out_raw", "span", "CHK_ERROR_CODE"),
)
TRACE = re.compile(r"R5_HP0 (AR|AW|W|R|B|IDX) (\d+) (\w+) (\w+)(?: (\d))?")


def make_vectors(build):
    jobs = []
    def add(job, **overrides):
        jobs.append((job, overrides))

    for name, fault in (("unsolicited_r", 7), ("unsolicited_b", 8), ("premature_b", 9)):
        add(ORACLE.Job(name, **SHAPE, fault_mode=fault))
        add(ORACLE.Job("after_"+name, **SHAPE, seed=3))
    add(ORACLE.Job("final_b", **SHAPE), r5_final_b=1)
    for name, shape in (
        ("row_phase", SHAPE),
        ("row_512", dict(h=2, w=64, cin=8, pad=1, n=9)),
        ("row_1024", dict(h=2, w=128, cin=8, pad=1, n=9)),
        ("row_page", SHAPE),
    ):
        base = ORACLE.A_DEF + 4088 if name == "row_page" else ORACLE.A_DEF
        add(ORACLE.Job(name, **shape, a_base=base, trim_k=1, dma_pipe=1), r5_measure=1)
    for name, bad in (("vgu_m0_bad", "m0"), ("vgu_shift_bad", "shift"),
                      ("vgu_inactive_bad", "inactive"), ("vgu_valid", "")):
        job = ORACLE.Job(name, **SHAPE, vgu_en=1)
        edits = dict(bad_coef=bad) if bad else {}
        if bad in ("m0", "shift"):
            edits.update(exp_err=1, exp_reason=0, r5_bad_coef=1)
        add(job, **edits)
    for operand in "bc":
        for packed in (0, 1):
            for outside in (0, 1):
                name = f"{operand}_{'out' if outside else 'last'}_{'packed' if packed else 'raw'}"
                job = ORACLE.Job(name, **SHAPE, vgu_en=packed, trim_k=packed, dma_pipe=packed)
                span = getattr(job, f"{operand}_span")
                base = ORACLE.APER_LAST + 1 - span + 8 * outside
                add(replace(job, **{f"{operand}_base": base}), r5_span=1)
    for mode, trim, pipe, wg in itertools.product(("raw", "packed"), (0, 1), (0, 1), (0, 1)):
        add(ORACLE.Job(f"trace_{mode}_trim{trim}_pipe{pipe}_wg{wg}", **SHAPE, wg_en=wg,
                       stage_geom=None if wg else 0, vgu_en=mode == "packed",
                       trim_k=trim, dma_pipe=pipe))
    for name,h,n in (("action_below",127,128), ("action_max",128,128), ("action_above",128,129)):
        # Admission probes stop after the first AR. Their data cannot reach compute.
        cap = ORACLE.Job(name,h,8,65,1,n,b_base=0x10200000,c_base=0x10E00000)
        err, reason = ORACLE.expected_error(cap)
        add(ORACLE.Job(name,1,8,1,1,1), h=h, w=8, cin=65, m=cap.m, n=n, k=cap.k,
            stage_geom=(1<<24)|(65<<16)|(h<<8)|8, b_base=cap.b_base, c_base=cap.c_base,
            a_span=cap.a_span,b_span=cap.b_span,c_span=cap.c_span, exp_err=err,
            exp_reason=reason, exp_actions=cap.mt*cap.nt*(3*cap.q+2), r5_action_probe=1)
    directory = build / CAMPAIGN
    directory.mkdir(parents=True, exist_ok=True)
    shared = {"index": {}}
    required = set()
    for job, overrides in jobs:
        record = ORACLE.emit_job(job, directory, True, shared)
        required.update(record["cov"])
        if not overrides:
            continue
        path = directory / job.name / "job.txt"
        rows = path.read_text(encoding="utf-8").splitlines()[:-1]
        coef = overrides.pop("bad_coef", None)
        if coef == "inactive":
            rows.append(f"vgu_coef {job.n:x} 0 0 0")
        elif coef:
            for i,row in enumerate(rows):
                if row.startswith("vgu_coef 0 "):
                    fields = row.split()
                    fields[3 if coef == "m0" else 4] = "0"
                    rows[i] = " ".join(fields)
                    break
            else:
                raise ValueError("missing active VGU coefficient")
        keys = set(overrides)
        rows = [line for line in rows if line.split()[0] not in keys]
        rows.extend(f"{k} {v:x}" for k, v in overrides.items())
        path.write_text("\n".join([*rows,"end 0",""]), encoding="utf-8")
    names = [job.name for job, _ in jobs]
    (directory / "campaign.txt").write_text("\n".join(names)+"\n", encoding="utf-8")
    (directory / "required_bins.txt").write_text("\n".join(sorted(required))+"\n", encoding="utf-8")
    per_job = {name: {f.name: hashlib.sha256(
        f.read_text(encoding="utf-8").encode()).hexdigest()
        for f in sorted((directory/name).glob("*.txt"))} for name in names}
    payload = json.dumps(per_job, sort_keys=True).encode()
    digest = hashlib.sha256(payload).hexdigest()
    manifest = dict(jobs=len(names), sha256=digest, files=per_job)
    (directory/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(f"{CAMPAIGN}: {len(names)} descriptors, SHA-256 {digest}", flush=True)

    return names


def transactions(log):
    return [(typ, int(cyc), addr.lower(), n, last)
            for typ,cyc,addr,n,last in TRACE.findall(log)]


def compare_trace(reference, candidate, *, bc_only, timed, control=False):
    """Compare complete accepted transaction sequences, preserving channel order."""
    def normalize(log):
        events = transactions(log)
        if not events:
            return []
        if bc_only:
            events = [e for e in events if e[0] == "AW" or
                      (e[0] == "AR" and 0x10400000 <= int(e[2],16) < 0x10800000)]
            # Read and write order is specified within each channel. A stall can change arbitration.
            return [(typ,addr,n) for chan in ("AR","AW") for typ,_,addr,n,_ in events if typ == chan]
        t0 = events[0][1]
        if not timed:
            # Keep order within each channel without conflating memory stalls with payload order.
            events.sort(key=lambda e: e[0])
        return [(typ,cyc-t0 if timed else 0,addr,n,last) for typ,cyc,addr,n,last in events]
    a, b = normalize(reference), normalize(candidate)
    if control and len(b)>1:
        b[0],b[1] = b[1],b[0]
    return bool(a) and a == b, len(a), len(b)


def result(build,sim,pp,campaign,case=None,extra=(),tag=None,bp=1,trace=False):
    native,marker,log = replay.replay(build,sim,pp,campaign,1,bp,case=case,extra=extra,
                                      tag=tag,trace=trace or case in ("premature_b", "unsolicited_r", "unsolicited_b", "fault_early", "fault_rid"),
                                      timeout=240)
    ok = (native == 0 and len(marker)==1 and marker[0].startswith("B3_RESULT PASS ")
          and not subsystem.QUESTA_ERROR.search(log))
    row = dict(sim=sim,pp=pp,bp=bp,campaign=campaign,case=case,tag=tag,native=native,
               marker=marker,passed=ok)
    return row,log


def directed(build, artifacts):
    names = make_vectors(build)
    frozen = (run_dv.DV/"ORACLE_MANIFEST.md").read_text(encoding="utf-8")
    row = re.search(r"\| r5_directed \| (\d+) \| `([a-f0-9]{64})` \|", frozen)
    manifest = json.loads((build/CAMPAIGN/"manifest.json").read_text(encoding="utf-8"))
    if row is None or (str(manifest["jobs"]), manifest["sha256"]) != row.groups():
        raise ValueError("R5 directed vector freeze mismatch")

    fault_chain = "r5_response_chain"
    fault_vectors = build/fault_chain
    fault_vectors.mkdir(exist_ok=True)
    fault_cases = [name for name in names if name.startswith(("unsolicited_", "after_", "premature_"))]
    for name in fault_cases:
        shutil.copytree(build/CAMPAIGN/name, fault_vectors/name, dirs_exist_ok=True)
    (fault_vectors/"campaign.txt").write_text("\n".join(fault_cases)+"\n", encoding="utf-8")
    shutil.copyfile(build/CAMPAIGN/"required_bins.txt", fault_vectors/"required_bins.txt")
    rows = []
    traces = {}
    def record(row):
        rows.append(row)
        (artifacts/"directed.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")
    for sim in SIMS:
        for pp in (0,1):
            for name in names:
                row,log = result(build,sim,pp,CAMPAIGN,name,extra=("+R5_TRACE",) if name.startswith("trace_") else ())
                if name.startswith("trace_"):
                    traces[sim,pp,name] = log
                record(row)
                if not row["passed"] and name not in ("premature_b", "unsolicited_r", "unsolicited_b"):
                    result(build,sim,pp,CAMPAIGN,name,tag="failure",trace=True)
            row,log = result(build,sim,pp,fault_chain)
            witness = re.findall(r"B3_RECOVERED_RESPONSE \S+ r=([1-9]\d*) b=([1-9]\d*)",log)
            record(dict(row, recovery_witnesses=len(witness), passed=row["passed"] and len(witness)==3))
            for campaign in OLDER:
                replay.supplemental(build,campaign,pp)
                row,_ = result(build,sim,pp,campaign)
                record(row)
                if campaign == "faults":
                    for focused in ("fault_early", "fault_rid"):
                        row,_ = result(build,sim,pp,campaign,focused)
                        record(row)
        for case,control,diagnostic in CONTROLS:
            row,log = result(build,sim,1,CAMPAIGN,case,extra=(f"+R5_CONTROL={control}",),tag=control)
            record(dict(row,detected=not row["passed"] and diagnostic in log))
        for pp in (0,1):
            for mode, trim, pipe in itertools.product(("raw","packed"), (0,1), (0,1)):
                stem=f"trace_{mode}_trim{trim}_pipe{pipe}_wg"
                a,b=(traces[sim,pp,stem+str(i)] for i in (0,1))
                passed,baseline,candidate=compare_trace(a,b,bc_only=True,timed=False)
                negative,*_=compare_trace(a,b,bc_only=True,timed=False,control=True)
                record(dict(sim=sim,pp=pp,case=stem,campaign="bc_address_order",passed=passed,
                            ref_events=baseline,got_events=candidate,negative_detected=not negative))
    return all((row["detected"] if row.get("tag") else row["passed"] and
                row.get("negative_detected", True)) for row in rows)



def git_sources(build, rev):
    """Export the unchanged pre-WG source set into build storage."""
    src = build/"rtl"
    src.mkdir(parents=True, exist_ok=True)
    args = ["git","ls-tree","-r","--name-only",rev,"fpga/zedboard/rtl"]
    names = subprocess.check_output(args,cwd=subsystem.ROOT,encoding="utf-8").splitlines()
    files = []
    for name in names:
        if not name.endswith(".sv"):
            continue
        content = subprocess.check_output(["git","show",f"{rev}:{name}"],cwd=subsystem.ROOT)
        out = src/Path(name).name
        out.write_bytes(content)
        files.append(out)
    return files


def legacy(build, artifacts):
    out = artifacts / "legacy"
    out.mkdir(exist_ok=True)
    shutil.copytree(build/CAMPAIGN,out/CAMPAIGN,dirs_exist_ok=True)
    names = ("trace_raw_trim0_pipe0_wg0","trace_raw_trim1_pipe1_wg0",
             "trace_packed_trim0_pipe0_wg0","trace_packed_trim1_pipe1_wg0")
    src = git_sources(out,BASELINE)
    def compile_side(root, baseline):
        root.mkdir(exist_ok=True)
        shutil.copytree(out/CAMPAIGN,root/CAMPAIGN,dirs_exist_ok=True)
        tb=(run_dv.DV/"tb/wg_tb_top.sv").read_text(encoding="utf-8")
        # Both sides omit the WG-specific initial probe and staged geometry readback.
        tb=re.sub(r"(?m)^\s*(?:csr_checks\(\)|csr_wr\(X_GEOM, geom\)|expect_rd\(X_GEOM, geom, .*?\));","",tb)
        # Terminal WG_STS shares a source line with the standard status reads.
        tb=tb.replace("csr_rd(X_STS, rs);", "")
        # The pre-WG CSR bridge has a different setup duration. Align memory randomness
        # at the accepted job edge so the physical baseline sees the same wait-state sequence.
        tb=tb.replace("rs_ar <= xs(rs_ar); rs_r <= xs(rs_r);",
                      "rs_ar <= obs_job_start ? (32'h9E37_79B9 ^ seed) : xs(rs_ar); "
                      "rs_r <= obs_job_start ? (32'h85EB_CA6B ^ (seed << 3)) : xs(rs_r);")
        tb=tb.replace("rs_aw <= xs(rs_aw); rs_w <= xs(rs_w); rs_b <= xs(rs_b);",
                      "rs_aw <= obs_job_start ? (32'hC2B2_AE35 ^ (seed << 7)) : xs(rs_aw); "
                      "rs_w <= obs_job_start ? (32'h27D4_EB2F ^ (seed << 11)) : xs(rs_w); "
                      "rs_b <= obs_job_start ? (32'h1656_67B1 ^ (seed << 13)) : xs(rs_b);")
        tb=tb.replace("      if (r5_trace) begin", """      if (r5_trace) begin
        if (rvalid && rready) $display("R5_HP0 R %0d %016h %01h %0d", cyc, rdata, rresp, rlast);
        if (bvalid && bready) $display("R5_HP0 B %0d %01h %01h", cyc, bid, bresp);
        if (obs_action_index != r5_trace_index)
          $display("R5_HP0 IDX %0d %08h 0", cyc, obs_action_index);
        r5_trace_index = obs_action_index;
""",1)
        tb=tb.replace("  bit r5_measure = 0, r5_trace = 0;", "  bit r5_measure = 0, r5_trace = 0;\n"
                      "  int unsigned r5_trace_index;")
        cap=int(not baseline)
        probe = f"""
    if ($test$plusargs("R5_LEGACY_PROBE")) begin
      logic [31:0] probe_data;
      logic [1:0] probe_resp;
      csr_wr_s(X_CTRL, 32'h80, 4'hf, probe_resp);
      csr_rd_s(X_CTRL, probe_data, probe_resp);
      if (probe_resp != 0 ||
          (probe_data[7] != (1'b{cap} ^ $test$plusargs("R5_PC_BAD_CAP"))))
        sb_error("CHK_R5_LEGACY_ENABLE_PROBE");
      csr_rd_s(X_CAP, probe_data, probe_resp);
      if ((1'b{cap} && (probe_resp != 0 || probe_data != 1)) ||
          (!1'b{cap} && probe_resp != 2'b10))
        sb_error("CHK_R5_LEGACY_CAP_DECODE");
      csr_rd_s(16'h25FC, probe_data, probe_resp);
      if (probe_resp != 2'b10) sb_error("CHK_R5_ADJACENT_DECODE");
      csr_wr_s(X_CTRL, 0, 4'hf, probe_resp);
      $display("R5_CAP_PROBE implemented=%0d", {cap});
    end
"""
        tb=tb.replace('    fd = open_r({vec, "/campaign.txt"});',
                      probe+'    fd = open_r({vec, "/campaign.txt"});',1)
        top=root/"wg_tb_top.sv"
        top.write_text(tb,encoding="utf-8")
        adapter=subsystem.ADAPTER
        files=subsystem.pinned_sources()
        if baseline:
            files=src
            adapter=root/"wg_dut_adapter.sv"
            text=subsystem.ADAPTER.read_text(encoding="utf-8")
            remove=("obs_epoch_dirty","obs_row_offer","obs_row_pending","obs_gather_second",
                    "obs_buffer_drain","obs_validate","obs_a_end","obs_priv_fire","obs_priv_addr",
                    "obs_priv_bytes","obs_pending_commit","obs_row_write_mask")
            for signal in remove:
                text=re.sub(rf"assign {signal}\s*=.*?;",f"assign {signal} = 0;",text,flags=re.S)
            text=re.sub(r"(wire \[3:0\] row_valid\s*=).*?;",r"\1 0;",text,flags=re.S)
            bindings = {"a_ram_we":"a_ram.we_i", "a_ram_waddr":"a_ram.waddr_i",
                        "a_ram_wdata":"a_ram.wdata_i", "b_ram_we":"b_ram.we_i"}
            for signal, port in bindings.items():
                text=text.replace(".core."+signal, ".core."+port)
            adapter.write_text(text,encoding="utf-8")
        original=run_dv.TB
        try:
            run_dv.TB=[*original[:-1],top]
            sources=[*files,subsystem.ROOT/"p4/assertions/npu_assertions.sv",adapter]
            return run_dv.compile_questa(1,list(map(str,sources)),[],root)
        finally:
            run_dv.TB=original
    old,new=out/"old",out/"new"
    ready=compile_side(old,True) and compile_side(new,False)
    rows=[]
    probes=[]
    if ready:
        for bp in (0,1):
            for name in names:
                (a,al),(b,bl)=[result(side,"questa",1,CAMPAIGN,name,
                                     extra=("+R5_TRACE",),bp=bp) for side in (old,new)]
                exact,ref,got=compare_trace(al,bl,bc_only=False,timed=True)
                payload,_,_=compare_trace(al,bl,bc_only=False,timed=False)
                negative,_,_=compare_trace(al,bl,bc_only=False,timed=False,control=True)
                rows.append(dict(case=name,bp=bp,baseline=a["passed"],candidate=b["passed"],
                                 timed=exact,payload=payload,ref_events=ref,got_events=got,
                                 negative_detected=not negative))
        for side in (old,new):
            a,al=result(side,"questa",1,CAMPAIGN,names[0],tag="probe",
                        extra=("+R5_LEGACY_PROBE",),bp=0)
            b,bl=result(side,"questa",1,CAMPAIGN,names[0],tag="probe_negative",
                        extra=("+R5_LEGACY_PROBE","+R5_PC_BAD_CAP"),bp=0)
            probes.append(dict(side=side.name,passed=a["passed"] and "R5_CAP_PROBE" in al,
                               negative_detected=not b["passed"] and "CHK_R5_LEGACY_ENABLE_PROBE" in bl))
    data=dict(compiled=ready,results=rows,probes=probes)
    (artifacts/"legacy.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    return (ready and all(r["baseline"] and r["candidate"] and r["payload"] and
                          r["timed"] and r["negative_detected"] for r in rows)
            and all(r["passed"] and r["negative_detected"] for r in probes))



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--mode",choices=("directed","legacy","both"),default="both")
    args=parser.parse_args()
    build, artifacts = args.matrix.resolve(), args.out.resolve()
    artifacts.mkdir(parents=True,exist_ok=True)
    outcomes=[]
    if args.mode != "legacy":
        outcomes.append(directed(build,artifacts))
    if args.mode != "directed":
        outcomes.append(legacy(build,artifacts))
    return int(not all(outcomes))


if __name__ == "__main__":
    raise SystemExit(main())
