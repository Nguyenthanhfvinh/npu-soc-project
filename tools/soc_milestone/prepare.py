"""Preserve prior delivery and prepare the pinned native Cheshire build."""
from pathlib import Path
import hashlib,io,json,os,shutil,subprocess,tarfile,urllib.request
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'reports/soc_boot_20261018';PLAT=ROOT/'platform/cheshire_v0'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
OUT.mkdir(exist_ok=True);before=OUT/'before'
if not before.exists():
 before.mkdir()
 for name in ['PROJECT_STATUS_REPORT.md','PROJECT_STATUS_AUDIT.json']:
  shutil.copyfile(ROOT/name,before/name)
 for name in ['p4','platform/cheshire_v0']:
  shutil.copytree(ROOT/name,before/name,ignore=shutil.ignore_patterns('__pycache__'))
 (before/'SNAPSHOT.json').write_text(json.dumps({p.relative_to(before).as_posix():sha(p) for p in before.rglob('*') if p.is_file()},indent=2)+'\n')
native=Path.home()/'npu-tests/cheshire-boot';native.parent.mkdir(exist_ok=True)
upstream=ROOT.parent/'cheshire'
def run(args,cwd=None):
 r=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,text=True)
 if r.returncode:raise ValueError(r.stdout+r.stderr)
 return r.stdout
rev=run(['git','-c','safe.directory='+str(upstream),'-C',upstream,'rev-parse','HEAD']).strip()
if rev!='292d2c091ffed3e194b0f437b5b3460813905e26':raise ValueError('Unpinned Cheshire')
for patch in ['cache_uncached_dma.patch','plic_64_sources.patch']:
 args=['git','-c','safe.directory='+str(upstream),'-C',upstream,'apply','--ignore-space-change']
 reverse=subprocess.run(list(map(str,args+['--reverse','--check',PLAT/patch])),capture_output=True)
 if reverse.returncode:run(args+[PLAT/patch])
if not native.exists():run(['git','clone','--no-hardlinks',upstream,native])
for patch in ['cache_uncached_dma.patch','plic_64_sources.patch']:
 args=['git','-C',native,'apply','--ignore-space-change']
 if subprocess.run(list(map(str,args+['--reverse','--check',PLAT/patch])),capture_output=True).returncode:run(args+[PLAT/patch])
bender=Path.home()/'npu-tests/tools/bender';bender.parent.mkdir(exist_ok=True)
if not bender.exists():
 url='https://github.com/pulp-platform/bender/releases/download/v0.32.1/bender-x86_64-unknown-linux-gnu.tar.xz'
 raw=urllib.request.urlopen(url,timeout=120).read()
 expected=urllib.request.urlopen(url+'.sha256',timeout=120).read().decode().split()[0]
 if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Bender release checksum mismatch')
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:xz') as archive:
  entry=next(x for x in archive.getmembers() if x.isfile() and Path(x.name).name=='bender')
  bender.write_bytes(archive.extractfile(entry).read());bender.chmod(0o755)
 (OUT/'bender.json').write_text(json.dumps({'url':url,'archive_sha256':hashlib.sha256(raw).hexdigest(),'binary_sha256':sha(bender)},indent=2)+'\n')
print(run([bender,'--version']),flush=True)
print('APPLIED overlays to',upstream,'and native build',native,flush=True)
log=OUT/'checkout.txt'
env=dict(os.environ,BENDER_GIT_SUBMODULES='false')
with log.open('w') as stream:
 result=subprocess.run([str(bender),'-d',str(native),'checkout'],env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=900)
if result.returncode:
 cores=[p for p in (native/'.bender/git/checkouts').glob('cva6-*') if p.is_dir()]
 if cores:
  print('Fetch pinned CVA6 cache/FPU submodules',flush=True)
  run(['git','-C',cores[0],'submodule','update','--init','--depth','1','core/cache_subsystem/hpdcache','core/cvfpu'])
  with log.open('a') as stream:result=subprocess.run([str(bender),'-d',str(native),'checkout'],env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=900)
if result.returncode:raise ValueError('Dependency checkout failed: '+str(log))
print('Native dependencies checked out',flush=True)
