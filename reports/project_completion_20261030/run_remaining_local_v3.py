"""Execute real proof and FPGA runs serially after the ASIC native jobs finish."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]

def now():return datetime.now(timezone.utc).isoformat()
def save(path,row):path.write_text(json.dumps(row,indent=2)+'\n')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    asic=json.loads((OUT/'ASIC_REBUILD_STATE.json').read_text())
    if asic['status'] not in ('PASS_LOCAL_EDUCATIONAL_CHAIN','COMPLETED_WITH_PVT_TIMING_OPEN'):
        raise SystemExit('ASIC chain has not finished; do not overlap native memory jobs')
    archive=OUT/'eqy_attempt16_before_full_outputs'
    archive.mkdir(exist_ok=False)
    for path in (OUT/'EQY_RUN_STATE.json',ROOT/'asic/reports/eqy_equivalence.json'):
        if path.exists():shutil.copy2(path,archive/path.name)
    jobs=[('EQY_RUN_STATE.json','eqy_full_outputs_driver.log',
           ['asic/prove_eqy.py','--name','eqy_full_outputs_20261030','--memory-limit-mb','8192',
            '--timeout','7200','--partition-timeout','300']),
          ('FPGA_RUN_STATE.json','baseline_locality_driver.log',
           ['fpga/vcu118/run_baseline_locality.py','--run'])]
    record=OUT/'REMAINING_LOCAL_V3_EXECUTION.json'
    if record.exists():raise SystemExit('Execution already exists; preserve it')
    row=dict(status='RUNNING',started_utc=now(),driver_sha256=sha(Path(__file__)),
             executions=[],physical_signoff=False)
    save(record,row)
    for state_name,log_name,args in jobs:
        command=[sys.executable,'-B',*args]
        state=dict(status='RUNNING',command=command,started_utc=now(),
                   log=(OUT/log_name).relative_to(ROOT).as_posix(),physical_signoff=False)
        save(OUT/state_name,state)
        print('START',args,flush=True)
        with (OUT/log_name).open('w') as stream:
            result=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
        state.update(status='FINISHED' if state_name.startswith('FPGA') else
                     ('PASS' if result.returncode==0 else 'UNPROVEN'),
                     returncode=result.returncode,finished_utc=now(),log_sha256=sha(OUT/log_name))
        save(OUT/state_name,state);row['executions'].append(state);save(record,row)
        print('FINISH',args[0],result.returncode,flush=True)
    row.update(status='COMPLETED_ACTUAL_RUNS',finished_utc=now());save(record,row)

if __name__=='__main__':main()
