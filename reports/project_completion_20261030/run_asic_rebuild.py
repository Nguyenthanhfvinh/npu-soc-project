"""Run the real ASIC chain serially; preserve each attempt under a new name."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]


def now(): return datetime.now(timezone.utc).isoformat()
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,row): path.write_text(json.dumps(row,indent=2)+'\n')


def main(attempt):
    if os.name=='nt': raise SystemExit('Run this helper in WSL')
    os.chdir(ROOT)
    record=OUT/f'ASIC_REBUILD_V{attempt}_EXECUTION.json'
    if record.exists(): raise SystemExit('Attempt already exists; use a fresh identity')
    state=OUT/'ASIC_REBUILD_STATE.json'; live=json.loads(state.read_text())
    steps=[['asic/physical.py','--route'],['asic/postroute_timing.py'],
           ['asic/streamout.py'],['asic/check_drc.py'],['asic/audit_constants.py'],
           ['asic/summarize.py','--write'],['asic/check_pvt.py']]
    own_hash=sha(Path(__file__))
    row=dict(status='RUNNING',started_utc=now(),executions=[],physical_signoff=False,
             driver_sha256=own_hash,scope='Actual fresh P&R and extracted/GDS/DRC/PVT educational checks')
    save(record,row)
    for index,step in enumerate(steps):
        command=[sys.executable,'-B',*step]
        log=OUT/f'asic_rebuild_v{attempt}_{index}_{Path(step[0]).stem}.log'
        item=dict(command=command,started_utc=now(),log=log.relative_to(ROOT).as_posix())
        for stale in ('returncode','finished_utc','control_tests'):
            live.pop(stale,None)
        live.update(status='RUNNING',command=command,phase=index,phase_count=len(steps),
                    started_utc=row['started_utc'],current_log=item['log'],
                    execution_record=record.relative_to(ROOT).as_posix(),
                    hold_optimization_margin_ns=0.0,hold_max_buffer_percent=20,
                    physical_optimization_corners=['typical'],
                    reason='Fresh TT route with guarded empty-ground cleanup and legalized diodes; extracted TT, GDS DRC and separate real SS/FF timing required')
        save(state,live); print('START',index,step,flush=True)
        with log.open('w') as stream:
            result=subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT)
        item.update(returncode=result.returncode,finished_utc=now(),log_sha256=sha(log))
        row['executions'].append(item); save(record,row)
        print('FINISH',index,result.returncode,flush=True)
        if result.returncode:
            status='STOPPED_ON_NONZERO'
            if step[0]=='asic/check_pvt.py' and index==len(steps)-1:
                pvt=json.loads((ROOT/'asic/reports/pvt.json').read_text())
                if (pvt.get('status')=='TIMING_OPEN_THREE_PVT_SAME_RC' and
                        len(pvt.get('corners',{}))==3 and len(pvt.get('commands',[]))==3 and
                        all(c['returncode']==0 for c in pvt['commands'])):
                    status='COMPLETED_WITH_PVT_TIMING_OPEN'
            row.update(status=status,finished_utc=now()); save(record,row)
            live.update(status=row['status'],returncode=result.returncode,finished_utc=row['finished_utc']);save(state,live)
            print(log.read_text()[-5000:],flush=True);return result.returncode
    if sha(Path(__file__))!=own_hash:raise SystemExit('Orchestration source changed')
    row.update(status='PASS_LOCAL_EDUCATIONAL_CHAIN',finished_utc=now());save(record,row)
    live.update(status=row['status'],returncode=0,finished_utc=row['finished_utc']);save(state,live)
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt',type=int,required=True)
    raise SystemExit(main(parser.parse_args().attempt))
