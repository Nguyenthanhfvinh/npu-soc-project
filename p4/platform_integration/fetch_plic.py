"""Vendor the pinned, already generated upstream PLIC and its declared RTL support."""
from pathlib import Path
import urllib.request,json,hashlib
ROOT=Path(__file__).resolve().parents[2];DEST=ROOT/'platform/cheshire_v0/vendor/opentitan_peripherals'
REV='cd3153de2783abd3d03d0595e6c4b32413c62f14';BASE=f'https://raw.githubusercontent.com/pulp-platform/opentitan_peripherals/{REV}/'
req=urllib.request.Request(f'https://api.github.com/repos/pulp-platform/opentitan_peripherals/git/trees/{REV}?recursive=1',headers={'User-Agent':'npu-verification'})
tree=json.load(urllib.request.urlopen(req))['tree'];files={}
for row in tree:
 p=row['path']
 if row['type']!='blob':continue
 if p in ('LICENSE','Bender.yml') or p.startswith('src/rv_plic/') or ('prim' in p and p.endswith(('.sv','.svh'))):
  path=DEST/p;path.parent.mkdir(parents=True,exist_ok=True);data=urllib.request.urlopen(BASE+p).read();path.write_bytes(data);files[p]=hashlib.sha256(data).hexdigest()
(DEST/'PROVENANCE.json').write_text(json.dumps({'revision':REV,'repository':'pulp-platform/opentitan_peripherals','files':files},indent=2)+'\n')
for name in ['Bender.yml','src/rv_plic/rtl/rv_plic.sv','src/rv_plic/rtl/rv_plic_reg_pkg.sv']:
 p=DEST/name;print(name,'\n',p.read_text()[:3500])
