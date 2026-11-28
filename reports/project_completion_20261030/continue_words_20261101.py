"""Run the bounded-word full DUT proof after FPGA and SS screening finish."""
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent

def main():
    record=OUT/'WORD_PROOF_SEQUENCE_20261101.json'
    if record.exists():raise SystemExit('Sequence already exists')
    row=dict(status='WAITING_FOR_FPGA_AND_SS_SCREEN',started_utc=datetime.now(timezone.utc).isoformat())
    def save():record.write_text(json.dumps(row,indent=2)+'\n')
    save()
    while True:
        state=json.loads((OUT/'RETRY_SEQUENCE_20261101.json').read_text())
        if state['status']=='COMPLETED_ACTUAL_RUNS':break
        time.sleep(15)
    for mode in (0,1):
        text=(OUT/f'asic_words_controls_20261101_{mode}.log').read_text()
        if 'Ran 51 tests' not in text or not text.rstrip().endswith('OK'):
            raise SystemExit('Current production controls did not finish successfully')
    row.update(status='RUNNING_FULL_DUT_WORD_PROOF',proof_started_utc=datetime.now(timezone.utc).isoformat());save()
    result=subprocess.run([sys.executable,'-B',str(OUT/'run_words_20261101.py'),'proof'])
    row.update(status='COMPLETED_ACTUAL_RUN',returncode=result.returncode,finished_utc=datetime.now(timezone.utc).isoformat());save()

if __name__=='__main__':main()
