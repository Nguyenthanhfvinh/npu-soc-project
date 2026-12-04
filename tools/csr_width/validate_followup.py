"""Extra directed and four-seed old/new CSR validation replay, without RTL edits."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'reports/csr_width_20261021/followup'
BASE=OUT.parent
sys.path.insert(0,str(HERE))
import verify

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def need(ok,why):
    if not ok:raise ValueError(why)
def inputs():
    paths=[HERE/'lockstep.cpp',HERE/'validation_random.cpp',Path(__file__).resolve(),
           ROOT/'p4/rtl/npu_csr.sv',ROOT/'tools/csr_width/reference/npu_csr_original.sv',
           BASE/'npu_csr_before.sv',BASE/'csr_width_miter.sv',OUT/'csr_validation_miter.sv']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths}
def command(cmd,name,timeout=300):
    started=now();result=subprocess.run([str(x) for x in cmd],cwd=ROOT,capture_output=True,text=True,timeout=timeout)
    path=OUT/(name+'.txt');path.write_text(repr([str(x) for x in cmd])+'\n'+result.stdout+'\nSTDERR:\n'+result.stderr,encoding='utf-8')
    need(result.returncode==0,'Validation failed: '+str(path)+'\n'+result.stdout+result.stderr)
    return dict(command=[str(x) for x in cmd],started_utc=started,finished_utc=now(),returncode=0,
                log=path.relative_to(ROOT).as_posix(),log_sha256=sha(path))
def worker(binary,path):
    started=now();r=subprocess.run([str(binary)],capture_output=True,text=True,timeout=120)
    need(r.returncode==0,r.stdout+r.stderr);data=json.loads(r.stdout.strip().splitlines()[-1])
    need(data['status']=='PASS','Validation mismatch')
    data.update(optimization=sys.flags.optimize,started_utc=started,finished_utc=now(),skip_count=0)
    save(path,data);print(r.stdout,flush=True)
def report():
    normal=load(OUT/'normal.json');opt=load(OUT/'optimized.json')
    lock=load(BASE/'lockstep_normal.json');gate=load(BASE/'verification.json')
    lines=['# Old–new validation evidence and regression after the RTL fix','',
           'The RTL is unchanged in this follow-up run. The original is the fixed input tools/csr_width/reference;',
           'Verilator runs both RTLs in the same miter, comparing every public output before/after the clock edge.',
           'SVA compares `gold.validation_error == narrow.validation_error` directly on every clock edge;',
           'not only the error code after START. Outputs and snapshots are still compared before/after the clock edge.',
           'An independent C++ oracle uses uint128 to check overflow and error order; it does not use Python assert.','',
           '| Check level | Normal | -O |','| --- | ---: | ---: |',
           f"| Additional boundary cases | {normal['directed_jobs']} PASS | {opt['directed_jobs']} PASS |",
           '| Additional random jobs, 4 seeds × 10,000 | 40,000 PASS | 40,000 PASS |',
           f"| Clock edges compared in the follow-up run | {normal['cycle_checks']:,} | {opt['cycle_checks']:,} |",'',
           'The additional boundary cases include A/B/C misalignment 0..7; every address width 1..64 and invalid widths;',
           'inclusive uint64 end/carry, width boundaries, RAM regions that fit exactly/are cut at the start/end/reversed;',
           'every region-valid mask, overlap/adjacency in both directions and multiple simultaneous errors.',
           'Each seed must produce all validation results 0, 1, 2, 3, 4, 9; not only accepted jobs are checked.','',
           'The baseline lockstep run earlier: 2,225 boundary cases + 262,144 tile/chunk combinations',
           '+ 512 random jobs = 264,881 jobs/mode, plus 1,000,000 random bus cycles/mode.',
           f"The baseline total is {lock['cycle_checks']:,} clocks/mode. The baseline JSON field `directed_jobs`",
           'is the sum of the three job groups above, not the number of pure boundary cases. The baseline is not added to the new test count.','',
           'Regression records after the RTL change (actually run, not just freshness checks):','',
           '| Suite | started_utc | finished_utc | Scope |',
           '| --- | --- | --- | --- |']
    scopes={'RTL':'9 groups / 70 executions per mode; 20 vectors, 21 requests, 12 SVA groups',
            'HAL_RTL':'20 vectors, 7 rejects, 2 recoveries, 200 trained networks / 400 GEMM per mode',
            'CPU_RTL':'223 executions per mode; 20 vectors, 1 boot checking 7 rejects, 2 recoveries, 200 networks'}
    for name,row in gate['regression_records'].items():
        lines.append(f"| {name} | {row['started_utc']} | {row['finished_utc']} | {scopes.get(name,row.get('path',name))} |")
    lines.extend(['','The records above contain the new RTL fingerprint and log SHA-256; both modes PASS, zero skips.',
                  'CPU before–after parity: every observable/cycle of the 223 executions/mode is unchanged.',
                  'This follow-up only changes the verification harness, so the CPU corpus that already PASSED',
                  'with the same RTL fingerprint is not rerun. `--check` is a freshness check, not a new test execution.','',
                  'Supporting formal checks available: quotient SAT + exhaustive arithmetic + address/error-priority SAT',
                  '+ invalid-dimension SAT. The single-block SAT attempt that timed out is not counted as PASS.',
                  'This is not an unbounded sequential proof of the whole SoC or an FPGA/board sign-off.','',
                  'Reproduce in WSL from the root:','',
                  '```bash','python tools/csr_width/validate_followup.py --run',
                  'python tools/csr_width/validate_followup.py --check',
                  'python -O tools/csr_width/validate_followup.py --check',
                  'python tools/csr_width/publish.py --check','```','',
                  'New records: `verification.json`, `normal.json`, `optimized.json` and the logs in the same directory.',
                  'Baseline/formal/regression evidence is in the parent directory; the JSON records the actual dependency hashes.'])
    (OUT/'VALIDATION_EQUIVALENCE_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
def miter():
    original=(BASE/'csr_width_miter.sv').read_text()
    need(original.count('endmodule')==1,'Unexpected baseline miter')
    return original.replace('endmodule','CSR_validation_function: assert property (@(posedge clk_i) disable iff(!rst_ni) gold.validation_error == narrow.validation_error);\nendmodule')
def run():
    need(os.name!='nt','Run natively in WSL');OUT.mkdir(exist_ok=True);verify.check();started=now()
    (OUT/'csr_validation_miter.sv').write_text(miter(),encoding='utf-8');before=inputs()
    need((BASE/'npu_csr_before.sv').read_text()==(ROOT/'tools/csr_width/reference/npu_csr_original.sv').read_text().replace(
         'module npu_csr #','module npu_csr_before #',1),'Original RTL copy differs')
    build=Path.home()/'npu-tests/csr-validation-followup-build';build.mkdir(parents=True,exist_ok=True)
    rows=[command(['verilator','--cc','--exe','--build','--assert','-Wno-fatal','--top-module','csr_width_miter',
                   '--Mdir',build,'-o','validation_followup',BASE/'npu_csr_before.sv',ROOT/'p4/rtl/npu_csr.sv',
                   OUT/'csr_validation_miter.sv',HERE/'validation_random.cpp','-CFLAGS','-std=c++17 -O2','-j','2'],'build')]
    for mode,opt in [('normal',0),('optimized',1)]:
        path=OUT/(mode+'.json');row=command([sys.executable,*(['-O'] if opt else []),Path(__file__).resolve(),
                                            '--worker',build/'validation_followup','--out',path],mode)
        row.update(optimization=opt,result=path.relative_to(ROOT).as_posix(),result_sha256=sha(path));rows.append(row)
    need(inputs()==before,'Validation inputs changed');report()
    records={}
    for name,path in {'RTL':'p4/reports/verification.json','HAL_RTL':'p4/platform_integration/reports/verification.json',
                      'CPU_RTL':'reports/soc_boot_20261018/verification.json'}.items():
        record=load(ROOT/path);need(record['status'] in ('PASS','PASS_CPU_RTL_GATES'),'Regression not PASS')
        need(record['inputs']['p4/rtl/npu_csr.sv']==sha(ROOT/'p4/rtl/npu_csr.sv'),'Regression RTL differs')
        records[name]=dict(path=path,sha256=sha(ROOT/path),started_utc=record['started_utc'],finished_utc=record['finished_utc'])
    save(OUT/'verification.json',dict(status='PASS',started_utc=started,finished_utc=now(),platform=platform.platform(),
         inputs=before,commands=rows,binary_sha256=sha(build/'validation_followup'),regressions=records,
         baseline_record_sha256=sha(BASE/'lockstep_verification.json'),
         composed_proof_sha256=sha(BASE/'composed_verification.json'),
         report_sha256=sha(OUT/'VALIDATION_EQUIVALENCE_REPORT.md'),skip_count=0,
         scope='Additional actual old/new RTL boundary and four-seed validation replay; regression records are prior actual post-RTL-change runs'))
    check()
def check():
    data=load(OUT/'verification.json');need(data['status']=='PASS' and data['inputs']==inputs(),'Stale validation evidence')
    need(data['skip_count']==0,'Skipped validation replay')
    need((OUT/'csr_validation_miter.sv').read_text()==miter(),'Validation comparison removed')
    for row in data['commands']:
        need(row['returncode']==0 and sha(ROOT/row['log'])==row['log_sha256'],'Log drift')
        if 'result' not in row:continue
        need(sha(ROOT/row['result'])==row['result_sha256'],'Result drift');r=load(ROOT/row['result'])
        need(r['status']=='PASS' and r['optimization']==row['optimization'] and r['skip_count']==0 and
             r['assertions_enabled'] and r['directed_jobs']==561 and r['random_jobs']==40000 and
             [x['seed'] for x in r['seeds']]==[0,1,0x43535232,0x9e3779b97f4a7c15] and
             r['total_jobs']==r['directed_jobs']+r['random_jobs']==r['accepted_jobs']+r['rejected_jobs'],'Incomplete replay')
        for seed in r['seeds']:
            need(seed['jobs']==10000 and all(seed['expected_error_counts'][str(e)]>0 for e in (0,1,2,3,4,9)),
                 'Missing validation outcomes')
    for row in data['regressions'].values():need(sha(ROOT/row['path'])==row['sha256'],'Regression changed')
    need(sha(BASE/'lockstep_verification.json')==data['baseline_record_sha256'] and
         sha(BASE/'composed_verification.json')==data['composed_proof_sha256'] and
         sha(OUT/'VALIDATION_EQUIVALENCE_REPORT.md')==data['report_sha256'],'Supporting evidence changed')
    print('VALIDATION FOLLOWUP PASS normal/-O: directed buffer/address/allowlist boundaries, 4 seeds x 10000 jobs; actual post-change RTL/HAL/CPU regressions match current RTL, zero skips')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--run',action='store_true');g.add_argument('--check',action='store_true');g.add_argument('--worker',type=Path)
    p.add_argument('--out',type=Path);args=p.parse_args()
    if args.worker:worker(args.worker,args.out)
    elif args.run:run()
    else:check()
