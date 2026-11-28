"""Repeat fresh baseline executions with host polling delays; compare CPU cycles."""
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import struct
import subprocess
import time

from simulator_binding import verified_simulator


def main(audit):
    simulator,_,_=verified_simulator()
    original=audit/'baseline_mlp'
    baseline=json.loads((original/'result.json').read_text(encoding='utf-8'))
    folder=audit/'repeatability'
    folder.mkdir()
    record=dict(status='RUNNING',started_utc=datetime.now(timezone.utc).isoformat(),model='mlp',samples={})
    for mode in ('cpu','npu'):
        output=folder/(mode+'.json')
        start=time.monotonic()
        with (folder/(mode+'.log')).open('w') as stream:
            process=subprocess.Popen([simulator,original/'firmware.bin',original/(mode+'.maps.txt'),output,'0'],stdout=stream,stderr=subprocess.STDOUT)
            # Only the host watcher sleeps; the RTL clock is advanced by the simulator.
            time.sleep(2)
            code=process.wait(timeout=600)
        if code:
            raise ValueError('Repeat simulator failed')
        image=Path(str(output)+'.C.bin').read_bytes()
        total=struct.unpack_from('<Q',image,0xf008)[0]
        if total!=baseline['executions'][mode]['cycles']:
            raise ValueError('Repeated rdcycle value differs')
        record['samples'][mode]=dict(cycles=total,expected_cycles=baseline['executions'][mode]['cycles'],
                                    wall_seconds=time.monotonic()-start,host_watcher_sleep_seconds=2)
    record.update(status='PASS_REPEATABLE_RTL_CYCLES',finished_utc=datetime.now(timezone.utc).isoformat())
    (folder/'REPEATABILITY.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('audit',type=Path)
    main(parser.parse_args().audit.resolve())
