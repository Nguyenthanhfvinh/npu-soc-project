from pathlib import Path
import subprocess,os,json,hashlib
ROOT=Path(__file__).resolve().parents[2];PLAT=ROOT/'platform/cheshire_v0';V=PLAT/'vendor'
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(V/'register_interface/vendor/lowrisc_opentitan/util'))
cmd=[Path.home()/'npu-tests/platform-venv/bin/python',V/'opentitan_peripherals/util/ipgen.py','generate',
 '-C',V/'opentitan_peripherals/src/rv_plic/tpl/rv_plic','-c',PLAT/'rv_plic.cfg.hjson','-o',PLAT/'generated/rv_plic','--force']
r=subprocess.run([str(x) for x in cmd],env=env,capture_output=True,text=True)
print(r.stdout,r.stderr)
if r.returncode:raise SystemExit(r.returncode)
files={p.relative_to(PLAT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (PLAT/'generated/rv_plic').rglob('*') if p.is_file()}
(PLAT/'generated/PROVENANCE.json').write_text(json.dumps({'generator_command':[str(x) for x in cmd],
 'upstream_revision':'cd3153de2783abd3d03d0595e6c4b32413c62f14','NumSrc':64,'NumTarget':2,'files':files},indent=2)+'\n')
