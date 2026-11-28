"""Run one real local continuation with immutable attempt log/state files."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]

def now():return datetime.now(timezone.utc).isoformat()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,row):path.write_text(json.dumps(row,indent=2)+'\n',encoding='utf-8')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job',choices=('fpga','proof'))
    args=parser.parse_args()
    stem={'fpga':'baseline_locality_r1_20261101','proof':'unused_proof_r1_20261101'}[args.job]
    state=OUT/(stem+'_state.json');log=OUT/(stem+'_driver.log')
    if state.exists() or log.exists():raise SystemExit('Attempt already exists')
    task=({'fpga':['fpga/vcu118/run_baseline_locality.py','--run','--name','closure_baseline_locality_r1_20261101'],
           'proof':['asic/prove_eqy.py','--name','unused_proof_r1_20261101','--memory-limit-mb','8192',
                    '--timeout','10800','--partition-timeout','300']}[args.job])
    command=['python3','-B',*task]
    if __import__('os').name=='nt':
        command=['wsl','-d','Ubuntu','--cd','/mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit','--',*command]
    row=dict(status='RUNNING',command=command,started_utc=now(),
             driver_sha256=sha(Path(__file__)),physical_signoff=False)
    save(state,row)
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    row.update(status='FINISHED',returncode=result.returncode,finished_utc=now(),log_sha256=sha(log))
    save(state,row)
    return result.returncode

if __name__=='__main__':raise SystemExit(main())
