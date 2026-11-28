"""Wait for the actual FPGA run before starting the memory-intensive proof."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent

def main():
    state=OUT/'baseline_locality_20261101_state.json'
    record=OUT/'LOCAL_SEQUENCE_20261101.json'
    if record.exists():raise SystemExit('Sequence already exists')
    row=dict(status='WAITING_FOR_FPGA',started_utc=datetime.now(timezone.utc).isoformat(),
             scope='Serial native FPGA implementation then full DUT EQY; negative results retained')
    def save():record.write_text(json.dumps(row,indent=2)+'\n')
    save()
    while True:
        fpga=json.loads(state.read_text())
        if fpga['status']=='FINISHED':break
        time.sleep(15)
    row.update(status='RUNNING_PROOF',fpga_returncode=fpga['returncode'],
               proof_started_utc=datetime.now(timezone.utc).isoformat());save()
    result=subprocess.run([sys.executable,'-B',str(OUT/'run_local_20261101.py'),'proof'])
    row.update(status='COMPLETED_ACTUAL_RUNS',proof_returncode=result.returncode,
               finished_utc=datetime.now(timezone.utc).isoformat());save()
    return result.returncode

if __name__=='__main__':raise SystemExit(main())
