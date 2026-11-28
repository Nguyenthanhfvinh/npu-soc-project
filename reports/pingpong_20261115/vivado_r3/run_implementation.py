"""Run native Windows Vivado through WSL, retaining the exact RTL input hashes."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()
def win(p): return subprocess.check_output(['wslpath', '-w', str(p)], text=True).strip()
def save(p, value): p.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

if os.name == 'nt': raise RuntimeError('Invoke via native WSL Python')
if (OUT/'invocation.txt').exists(): raise RuntimeError('Preserve this attempt; use another directory for a retry')
started = now()
inputs = sorted((ROOT/'p4/rtl').glob('*.sv')) + [OUT/'implement.tcl', OUT/'constraints.xdc', Path(__file__)]
fingerprints = {p.relative_to(ROOT).as_posix():sha(p) for p in inputs}
save(OUT/'inputs.json', fingerprints)
cmd = ['/mnt/c/Windows/System32/cmd.exe', '/c', r'C:\Xilinx\2025.1\Vivado\bin\vivado.bat',
       '-mode', 'batch', '-source', win(OUT/'implement.tcl'),
       '-log', win(OUT/'vivado.log'), '-journal', win(OUT/'vivado.jou')]
with (OUT/'invocation.txt').open('w', encoding='utf-8') as log:
    log.write(repr(cmd)+'\n'); log.flush()
    result = subprocess.run(cmd, cwd=OUT, stdout=log, stderr=subprocess.STDOUT, timeout=3600)
if any(sha(ROOT/p) != h for p,h in fingerprints.items()): raise RuntimeError('Implementation input changed during run')
status = 'IMPLEMENTATION_COMPLETE_REQUIRES_REPORT_REVIEW' if result.returncode == 0 else 'FAIL_VIVADO'
text = (OUT/'invocation.txt').read_text(encoding='utf-8', errors='replace')
if result.returncode and ('valid license' in text.lower() or 'license checkout' in text.lower()):
    status = 'BLOCKED_VIVADO_LICENSE'
save(OUT/'execution.json', dict(status=status, started_utc=started, finished_utc=now(),
    command=cmd, returncode=result.returncode, input_fingerprints=fingerprints,
    scope='Standalone npu_platform_wrapper out-of-context, 100 MHz; no full-SoC or board sign-off',
    log_sha256=sha(OUT/'invocation.txt')))
print(status, flush=True)
if (OUT/'failure.txt').exists(): print((OUT/'failure.txt').read_text(), flush=True)
sys.exit(result.returncode)

