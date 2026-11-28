"""Compile/replay Questa and validate measured CVA6 results; seal demo evidence."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from check_results import check

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inputs():
    paths=list((ROOT/'p4/rtl').glob('*.sv'))
    paths += [ROOT/'p4/assertions/npu_assertions.sv', *HERE.glob('*.py'),
              *HERE.glob('*.do'), *HERE.glob('*.sv'), HERE/'benchmark.c', HERE/'run.cmd',
              ROOT/'platform/cheshire_v0/npu_hal.c', ROOT/'platform/cheshire_v0/npu_hal.h',
              ROOT/'platform/cheshire_v0/firmware/crt0.S', ROOT/'platform/cheshire_v0/firmware/cheshire_npu.ld',
              ROOT/'p3/01_golden_model_vectors/golden_reference.py']
    return {str(p.relative_to(ROOT)):sha(p) for p in sorted(paths)}

def main():
    check()
    before=inputs()
    sim=shutil.which('vsim.exe') or r'C:\questasim64_10.7c\win64\vsim.exe'
    log=HERE/'questa_build/validation.log'
    log.parent.mkdir(exist_ok=True)
    env=dict(os.environ,NPU_CHECK_WAVES='1')
    started=datetime.now(timezone.utc).isoformat()
    with log.open('w') as f:
        result=subprocess.run([sim,'-c','-do','questa.do'],cwd=HERE,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=120)
    text=log.read_text()
    if result.returncode or 'PASS: production NPU RTL' not in text or 'PASS: NPU SVA failure count = 0' not in text or 'Errors: 0, Warnings: 0' not in text:
        raise RuntimeError(text[-5000:])
    if before!=inputs():
        raise RuntimeError('Source changed during validation')
    wlf=HERE/'questa_build/npu_demo.wlf'
    if not wlf.is_file() or not wlf.stat().st_size:
        raise RuntimeError('Missing waveform')
    record=dict(status='PASS_DEMO',started_utc=started,finished_utc=datetime.now(timezone.utc).isoformat(),
                scope='Measured GEMM comparison on prebuilt CVA6/Cheshire RTL and fresh production NPU Questa replay; not full FPGA or board qualification',
                measured_results_sha256=sha(HERE/'results/results.json'),inputs_sha256=before,
                questa=dict(command=[sim,'-c','-do','questa.do'],returncode=result.returncode,
                            log_sha256=sha(log),waveform_sha256=sha(wlf),sva_failures=0,
                            wave_signal_paths_checked=True,clock_ns=10,shape=[8,8,64],outputs_compared=64),
                python=sys.version)
    (HERE/'SETUP_VALIDATION.json').write_text(json.dumps(record,indent=2)+'\n')
    print('PASS: benchmark integrity, Questa compile and simulation, zero SVA failures, waveform signal paths.')

if __name__=='__main__':
    main()
