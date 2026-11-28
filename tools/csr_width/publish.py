"""Publish CSR width reduction only after equivalence, exact-cycle replay and routed timing."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/csr_width_20261021'
CPU=ROOT/'reports/soc_boot_20261018'
sys.path.insert(0,str(ROOT/'tools'))
import publish_soc_status as soc
import publish_vcu118_status as vcu
from csr_width import verify as lockstep

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def need(ok,why):
    if not ok:raise ValueError(why)
def integer(value):return f'{value:,}'.replace(',',' ')


def firmware_parity():
    def sections(path):
        data=path.read_bytes();need(data[:6]==b'\x7fELF\x02\x01','Expected little-endian ELF64')
        offset=struct.unpack_from('<Q',data,40)[0]
        step,count,names_index=struct.unpack_from('<HHH',data,58)
        headers=[struct.unpack_from('<IIQQQQIIQQ',data,offset+i*step) for i in range(count)]
        names=data[headers[names_index][4]:headers[names_index][4]+headers[names_index][5]]
        rows={}
        for h in headers:
            name=names[h[0]:].split(b'\0',1)[0].decode()
            content=None if h[1]==8 else hashlib.sha256(data[h[4]:h[4]+h[5]]).hexdigest()
            rows[name]=dict(type=h[1],flags=h[2],address=h[3],size=h[5],alignment=h[8],sha256=content)
        return struct.unpack_from('<Q',data,24)[0],rows
    expected=load(ROOT/'tools/csr_width/reference/expected.json')['firmware']
    need(sha(CPU/'firmware.bin')==expected['firmware_bin_sha256'],'Loaded firmware image changed')
    old_entry,old_sections=expected['entry'],expected['sections']
    new_entry,new_sections=sections(CPU/'firmware.elf')
    allocated=lambda d:{k:v for k,v in d.items() if v['flags']&2}
    need(old_entry==new_entry and allocated(old_sections)==allocated(new_sections),'Firmware entry/allocated sections changed')
    changed=[name for name in sorted(set(old_sections)|set(new_sections)) if old_sections.get(name)!=new_sections.get(name)]
    return dict(status='PASS',firmware_bin_unchanged=True,entry_and_allocated_sections_unchanged=True,
        firmware_elf_file_identical=sha(CPU/'firmware.elf')==expected['elf_file_sha256'],
        nonallocated_sections_changed=changed,
        before_elf_sha256=expected['elf_file_sha256'],after_elf_sha256=sha(CPU/'firmware.elf'),
        firmware_bin_sha256=sha(CPU/'firmware.bin'))


def structure():
    old=ROOT/'tools/csr_width/reference/npu_csr_original.sv';new=ROOT/'p4/rtl/npu_csr.sv'
    a=old.read_text();b=new.read_text()
    need(a[:a.index(' localparam')]==b[:b.index(' localparam')],'CSR ports/parameters changed')
    need(a[a.index(' always_ff'):]==b[b.index(' always_ff'):],'CSR sequential/snapshot block changed')
    x=[m.start() for m in re.finditer(' always_comb begin',a)]
    y=[m.start() for m in re.finditer(' always_comb begin',b)]
    need(len(x)==len(y)==3,'Unexpected combinational blocks')
    need(a[x[0]:x[1]]==b[y[0]:y[1]],'MMIO decode/register map changed')
    old_state=a[x[2]:a.index(' always_ff')].replace("32'(tiles*(3*chunks+2))","32'(action_total)")
    need(old_state==b[y[2]:b.index(' always_ff')],'CSR state/priority logic changed')
    return dict(status='PASS',module_header_unchanged=True,mmio_decode_unchanged=True,
        always_ff_snapshot_unchanged=True,state_update_changed_only_in_proven_action_expression=True,
        new_pipeline_stages=0,old_sha256=sha(old),new_sha256=sha(new))


def equivalence():
    lockstep.check()
    result=load(OUT/'composed_verification.json')
    need(result['status']=='PASS','Composed validation equivalence not PASS')
    for path,expected in result['inputs'].items():need(sha(ROOT/path)==expected,'Proof source changed: '+path)
    for kind in ('quotients','address_priority','invalid_dimensions'):
        row=result[kind];need(row['status']=='PASS' and row['returncode']==0,'Incomplete validation proof')
        path=ROOT/row['log'];need(sha(path)==row['log_sha256'],'Proof log changed')
        need(sha(path.with_suffix('.sv'))==row['harness_sha256'],'Proof harness changed')
    need(sha(ROOT/result['arithmetic']['record'])==result['arithmetic']['sha256'],'Exhaustive RTL record changed')
    from csr_width.validate_followup import check as check_validation_followup
    check_validation_followup()
    return result


def latency_parity():
    rows={}
    expected=load(ROOT/'tools/csr_width/reference/expected.json')['cpu_modes']
    for mode in ('normal','optimized'):
        after=load(CPU/f'{mode}.json')
        need(after['status']=='PASS','CPU replay not PASS')
        a=expected[mode]['expected_executions'];b={x['id']:x for x in after['executions']}
        need(len(a)==len(b)==223 and a.keys()==b.keys(),'CPU corpus differs')
        for name in a:
            clean={k:v for k,v in b[name].items() if k not in ('log','log_sha256')}
            need(a[name]==clean,'CPU observable/cycle latency changed: '+mode+'/'+name)
        rows[mode]=dict(status='PASS',executions_compared=223,ignored_fields=['log','log_sha256'],
            cycles_equal=True,all_observable_fields_equal=True,
            before_sha256=expected[mode]['source_record_sha256'],after_sha256=sha(CPU/f'{mode}.json'))
    return dict(status='PASS',modes=rows,firmware=firmware_parity())


def freshness():
    logs=OUT/'freshness';logs.mkdir(exist_ok=True)
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONOPTIMIZE',None)
    def one(pair):
        script,opt=pair;started=now()
        cmd=[sys.executable,*(['-O'] if opt else []),str(ROOT/script),'--check']
        r=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,text=True,timeout=600)
        path=logs/(script.replace('/','_')+f'_{opt}.txt')
        path.write_text(repr(cmd)+'\n'+r.stdout+'\nSTDERR:\n'+r.stderr)
        need(r.returncode==0,'Freshness failed: '+str(path)+'\n'+r.stdout+r.stderr)
        print('Fresh PASS',script,opt,flush=True)
        return dict(script=script,optimization=opt,started_utc=started,finished_utc=now(),returncode=0,
            log=path.relative_to(ROOT).as_posix(),log_sha256=sha(path))
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(one,[(script,opt) for script in soc.CHECKS for opt in (0,1)]))


def render(a,gate):
    from csr_width.reporting import render_status
    render_status(a,gate,ROOT)


def run():
    from csr_width.current_delivery import run as publish_current
    return publish_current()


def check():
    from csr_width.current_delivery import check as check_current
    return check_current()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--run',action='store_true');g.add_argument('--check',action='store_true')
    g.add_argument('--firmware',action='store_true',help='Inspect loaded firmware parity without publication');args=p.parse_args()
    if args.firmware:print(json.dumps(firmware_parity(),indent=2))
    elif args.run:run()
    else:check()
