from pathlib import Path
import io,tarfile,urllib.request,json,hashlib,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];VENDOR=ROOT/'platform/cheshire_v0/vendor'
deps=[('opentitan_peripherals','cd3153de2783abd3d03d0595e6c4b32413c62f14'),
      ('common_cells',''),('register_interface','5daa85d164cf6b54ad061ea1e4c6f3624556e467')]
lock=(ROOT.parent/'cheshire/Bender.lock').read_text()
import re
deps[1]=(deps[1][0],re.search(r'\bcommon_cells:\s+revision:\s+(\w+)',lock).group(1))
for repo,rev in deps:
 print('Pinned support',repo,rev,flush=True)
 raw=urllib.request.urlopen(f'https://codeload.github.com/pulp-platform/{repo}/tar.gz/{rev}').read()
 dest=VENDOR/repo;dest.mkdir(exist_ok=True)
 with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
  for entry in archive.getmembers():
   if not entry.isfile():continue
   rel=Path(*Path(entry.name).parts[1:])
   needed=(repo=='opentitan_peripherals' and (str(rel).startswith('util/') or rel.name.startswith('requirements'))) or (repo!='opentitan_peripherals' and (str(rel).startswith(('src/','include/','vendor/')) or rel.name in ('LICENSE','Bender.yml')))
   if not needed or 'tests' in rel.parts:continue
   target=(dest/rel).resolve()
   if not target.is_relative_to(dest.resolve()):raise ValueError('Archive path escape')
   target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(entry).read())
 (dest/'SUPPORT_PROVENANCE.json').write_text(json.dumps({'revision':rev,'archive_sha256':hashlib.sha256(raw).hexdigest()},indent=2)+'\n')
venv=Path.home()/'npu-tests/platform-venv'
if not (venv/'bin/python').exists():subprocess.run([sys.executable,'-m','venv',venv],check=True)
subprocess.run([venv/'bin/python','-m','pip','install','mako==1.3.10','hjson==3.1.0','semantic_version==2.10.0','PyYAML==6.0.3','tabulate==0.9.0','setuptools==80.9.0'],check=True)
print('Generator',venv/'bin/python')
