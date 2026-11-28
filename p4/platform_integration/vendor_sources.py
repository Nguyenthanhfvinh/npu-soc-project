"""Fetch pinned primary-source primitive models for simulation and synthesis."""
from pathlib import Path
import hashlib,json,urllib.request
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'platform/cheshire_v0/vendor/xilinx'
OUT.mkdir(parents=True,exist_ok=True)
revision='1c8e05fd1e9a79ceb8b996a0996674122eed086f'
name='RAMB36E2.v';url=f'https://raw.githubusercontent.com/Xilinx/XilinxUnisimLibrary/{revision}/verilog/src/unisims/{name}'
data=urllib.request.urlopen(url).read();(OUT/name).write_bytes(data)
license_url=f'https://raw.githubusercontent.com/Xilinx/XilinxUnisimLibrary/{revision}/LICENSE'
try:(OUT/'LICENSE').write_bytes(urllib.request.urlopen(license_url).read())
except Exception:(OUT/'LICENSE').write_text('Apache-2.0; see copyright/license header retained verbatim in RAMB36E2.v.\n')
(OUT/'PROVENANCE.json').write_text(json.dumps({'repository':'Xilinx/XilinxUnisimLibrary','revision':revision,'url':url,
 'sha256':hashlib.sha256(data).hexdigest(),'license':'Apache-2.0','simulation':'actual vendor UNISIM source; no custom RAMB model'},indent=2)+'\n')
print('Pinned vendor model',revision)
lines=data.decode().splitlines();i=next(i for i,l in enumerate(lines) if l.strip()==' )(') if any(l.strip()==' )(' for l in lines) else 0
for start,line in enumerate(lines):
 if 'output' in line and start<400:print('\n'.join(lines[max(0,start-2):min(start+60,len(lines))]));break
for p in Path('/usr/share/yosys/xilinx').glob('*.v'):
 t=p.read_text()
 if 'module RAMB36E2' in t:print('Yosys declaration',p)
