"""Keep FPGA retry and isolated ASIC screening after the running full proof."""
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]

def main():
    record=OUT/'RETRY_SEQUENCE_20261101.json'
    if record.exists():raise SystemExit('Sequence already exists')
    row=dict(status='WAITING_FOR_PROOF',started_utc=datetime.now(timezone.utc).isoformat(),executions=[])
    def save():record.write_text(json.dumps(row,indent=2)+'\n')
    save()
    while True:
        state=json.loads((OUT/'eqy_full_outputs_20261101_state.json').read_text())
        if state['status']=='FINISHED':break
        time.sleep(15)
    commands=[([sys.executable,'-B',str(OUT/'run_local_r1_20261101.py'),'fpga'],'RUNNING_FPGA_RETRY'),
              (['wsl','-d','Ubuntu','--cd','/mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit','--',
                'python3','-B','reports/project_completion_20261030/try_slow_mapping_20261101.py'],'RUNNING_SS_MAPPING_SCREEN')]
    for command,status in commands:
        row['status']=status;save()
        item=dict(command=command,started_utc=datetime.now(timezone.utc).isoformat())
        with (OUT/(status.lower()+'.log')).open('w') as stream:
            result=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
        item.update(returncode=result.returncode,finished_utc=datetime.now(timezone.utc).isoformat())
        row['executions'].append(item);save()
    row.update(status='COMPLETED_ACTUAL_RUNS',finished_utc=datetime.now(timezone.utc).isoformat());save()

if __name__=='__main__':main()
