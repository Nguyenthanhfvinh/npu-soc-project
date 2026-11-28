"""Adversarial audit: rebuild provenance, blind inference and negative controls."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time

from model import HERE, ROOT, Models, binary
from rtl_backend import execute, validate_result, source_hashes
from simulator_binding import verified_simulator


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def command(args,path,expected=0):
    with path.open('w') as stream:
        stream.write(repr(list(map(str,args)))+'\n');stream.flush()
        result=subprocess.run(list(map(str,args)),stdout=stream,stderr=subprocess.STDOUT,timeout=600)
    require((result.returncode==0)==(expected==0),'Unexpected command result: '+str(path))
    return result.returncode


def check_tensors(folder,model,pixels,name):
    reference,traces=Models().infer(pixels,model)
    cnn=model=='cnn'
    expected=[(0,'conv.raw' if cnn else 'fc1.raw'),(0x6000,'conv.relu' if cnn else 'fc1.relu'),
              (0x9000,'flatten' if cnn else 'fc2.input'),(0x8100,'fc.raw' if cnn else 'fc2.raw'),
              (0x8000,'fc.logits' if cnn else 'fc2.logits')]
    data=(folder/(name+'.json.C.bin')).read_bytes()
    for offset,key in expected:
        blob=binary(traces[key])
        require(data[offset:offset+len(blob)]==blob,'Independent audit tensor failure: '+key)
    execution=json.loads((folder/(name+'.json')).read_text())
    return dict(prediction=struct.unpack_from('<Q',data,0xf040)[0],
                logits=list(struct.unpack_from('<10i',data,0x8000)),
                actual_mac_events=execution['audit_mac_events'],
                actual_jobs=execution['audit_job_starts'],timing_instructions=execution['retired_rdcycle'],
                tensor_count=len(expected),log_sha256=sha(folder/(name+'.log')))


def build_blind(out):
    text=(HERE/'firmware.c').read_text()
    declaration=' const int32_t*expected=(const int32_t *)(uintptr_t)p->expected;'
    comparison='must(logits[i]==expected[i],13);'
    require(text.count(declaration)==1 and text.count(comparison)==1,'Firmware blind transformation point changed')
    text=text.replace(declaration,' // Audit: expected output is not available to firmware.').replace(comparison,'')
    source=out/'firmware_no_golden.c'
    source.write_text(text)
    fw=ROOT/'platform/cheshire_v0/firmware'
    cpu=ROOT/'p3/02_quantized_mlp_cnn'
    args=['riscv64-unknown-elf-gcc','-std=c11','-O2','-g','-march=rv64imac_zicsr_zifencei',
          '-mabi=lp64','-mcmodel=medany','-ffreestanding','-fno-builtin','-fno-stack-protector',
          '-ffunction-sections','-fdata-sections','-nostdlib','-nostartfiles','-Wall','-Wextra','-Werror',
          '-I'+str(fw.parent),'-I'+str(ROOT/'p2/01_register_abi_interfaces/include'),'-I'+str(cpu),
          '-T',fw/'cheshire_npu.ld',fw/'crt0.S',source,fw.parent/'npu_hal.c',cpu/'cpu_ops.c',
          '-Wl,--gc-sections','-lgcc','-o',out/'firmware_no_golden.elf']
    command(args,out/'blind_compile.log')
    command(['riscv64-unknown-elf-objcopy','-O','binary',out/'firmware_no_golden.elf',out/'firmware_no_golden.bin'],out/'blind_objcopy.log')
    command(['riscv64-unknown-elf-objdump','-d',out/'firmware_no_golden.elf'],out/'blind_disassembly.txt')
    return out/'firmware_no_golden.bin'


def prepare_variant(source,target,name,*,blind=False,zero_packed=False,poison=False):
    target.mkdir()
    params=bytearray((source/(name+'.params.bin')).read_bytes())
    if blind:
        struct.pack_into('<Q',params,9*8,0)
    (target/(name+'.params.bin')).write_bytes(params)
    rows=[f'80100000 {target/(name+".params.bin")}']
    for line in (source/(name+'.maps.txt')).read_text().splitlines()[1:]:
        address,file=line.split(maxsplit=1)
        file=Path(file)
        if blind and int(address,16)==0x80152000:
            continue
        if zero_packed and int(address,16)==0x80600000:
            replacement=target/'packed_w1_zero.bin'
            replacement.write_bytes(bytes(file.stat().st_size))
            file=replacement
        if poison and int(address,16)==0x80152000:
            replacement=target/'wrong_golden.bin'
            values=list(struct.unpack('<10i',file.read_bytes()))
            values[0]+=1
            replacement.write_bytes(struct.pack('<10i',*values))
            file=replacement
        rows.append(f'{address} {file}')
    mapping=target/(name+'.maps.txt')
    mapping.write_text('\n'.join(rows)+'\n')
    return mapping


def run(publish=False):
    require(os.name!='nt','Run audit inside Ubuntu WSL')
    simulator,manifest,manifest_sha=verified_simulator(check_snapshots=True)
    out=HERE/('audit_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
    out.mkdir()
    sources=source_hashes()
    record=dict(status='RUNNING',started_utc=datetime.now(timezone.utc).isoformat(),sources_sha256=sources,
                audit_driver_sha256=sha(Path(__file__)),
                clean_simulator_manifest_sha256=manifest_sha,upstream_inputs=len(manifest['native_sources_sha256']),
                controls={},baseline={})
    def save():
        (out/'AUDIT.json').write_text(json.dumps(record,indent=2)+'\n')
    save()
    try:
        models=Models()
        pixels,index=models.sample(7)
        print('AUDIT: fresh full networks on clean RTL simulator',flush=True)
        def baseline(model):
            folder=out/('baseline_'+model)
            folder.mkdir()
            request=dict(model=model,pixels=pixels)
            (folder/'request.json').write_text(json.dumps(request))
            result=execute(request,folder)
            validate_result(folder/'result.json')
            return model,dict(path=folder.relative_to(HERE).as_posix(),speedup=result['speedup'],
                              modes={n:dict(cycles=r['cycles'],mac_events=r['execution']['audit_mac_events'],
                                           job_starts=r['execution']['audit_job_starts'],compute_starts=r['execution']['audit_compute_starts'],
                                           rdcycle_retired=r['execution']['retired_rdcycle']) for n,r in result['executions'].items()})
        with ThreadPoolExecutor(max_workers=2) as pool:
            for model,data in pool.map(baseline,('mlp','cnn')):
                record['baseline'][model]=data;save()
        blind_firmware=build_blind(out)
        print('AUDIT: golden-blind inference (expected address zero; no expected tensor loaded)',flush=True)
        def blind(model):
            source=out/('baseline_'+model)
            rows={}
            for mode,name in enumerate(('cpu','npu')):
                folder=out/('blind_'+model+'_'+name)
                mapping=prepare_variant(source,folder,name,blind=True)
                require('80152000 ' not in mapping.read_text(),'Golden unexpectedly loaded')
                command([simulator,blind_firmware,mapping,folder/(name+'.json'),'0'],folder/(name+'.log'))
                row=check_tensors(folder,model,pixels,name)
                require(row['actual_mac_events']==((79400 if model=='mlp' else 62192) if mode else 0),'Wrong real MAC count in blind case')
                rows[name]=row
            return model,rows
        with ThreadPoolExecutor(max_workers=2) as pool:
            record['controls']['no_golden_in_target']=dict(pool.map(blind,('mlp','cnn')))
        save()
        print('AUDIT: corrupt golden must be detected by production firmware',flush=True)
        source=out/'baseline_mlp'
        folder=out/'poison_golden'
        maps=prepare_variant(source,folder,'npu',poison=True)
        code=command([simulator,source/'firmware.bin',maps,folder/'npu.json','0'],folder/'npu.log',expected=1)
        log=(folder/'npu.log').read_text()
        require('signature='+str(0xbad0000d) in log,'Failure was not the golden comparator')
        record['controls']['wrong_golden_rejected']=dict(returncode=code,expected_firmware_signature='0xbad0000d',log_sha256=sha(folder/'npu.log'))
        save()
        print('AUDIT: zero packed weights only; CPU logical weights unchanged',flush=True)
        rows={}
        for name in ('cpu','npu'):
            folder=out/('zero_packed_'+name)
            maps=prepare_variant(source,folder,name,blind=True,zero_packed=True)
            command([simulator,blind_firmware,maps,folder/(name+'.json'),'0'],folder/(name+'.log'))
            image=(folder/(name+'.json.C.bin')).read_bytes()
            logits=list(struct.unpack_from('<10i',image,0x8000))
            reference,_=models.infer(pixels,'mlp')
            equal=logits==reference['logits']
            require(equal==(name=='cpu'),'Packed-weight perturbation did not distinguish CPU from actual NPU')
            execution=json.loads((folder/(name+'.json')).read_text())
            rows[name]=dict(matches_original=equal,logits=logits,actual_mac_events=execution['audit_mac_events'])
        record['controls']['packed_weight_dependence']=rows
        fake=out/'fake_simulator'
        marker=out/'FAKE_WAS_RUN'
        fake.write_text('#!/bin/sh\ntouch "'+str(marker)+'"\nexit 0\n')
        fake.chmod(0o755)
        try:
            execute(dict(model='mlp',pixels=pixels),out/'fake_result',simulator=fake)
        except ValueError as error:
            require('Simulator' in str(error),'Unexpected simulator rejection')
            require(not marker.exists(),'Unverified executable was launched')
            record['controls']['unverified_binary_rejected_before_launch']=True
        else:
            raise ValueError('Unverified simulator was accepted')
        require(source_hashes()==sources,'Sources changed during audit')
        record.update(status='PASS_INDEPENDENT_RTL_AUDIT',finished_utc=datetime.now(timezone.utc).isoformat(),
                      scope='Fresh clean-build RTL, full network execution, golden-blind inference and negative controls; not FPGA board qualification')
        if publish:
            archive=out/'before_refresh'
            archive.mkdir()
            for name in ('APP_VALIDATION.json','INTERACTIVE_VALIDATION.json','TEST_RESULTS.log'):
                if (HERE/name).exists():
                    shutil.copy2(HERE/name,archive/name)
            for model in ('mlp','cnn'):
                target=HERE/'runs'/('validation_'+model)
                if target.exists():
                    shutil.copytree(target,archive/('validation_'+model))
                shutil.copytree(out/('baseline_'+model),target,dirs_exist_ok=True)
            (HERE/'LATEST_AUDIT.txt').write_text(out.relative_to(HERE).as_posix()+'\n')
        record['artifacts_sha256']={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='AUDIT.json'}
        save()
        print('PASS independent RTL audit:',out,flush=True)
        return out
    except Exception as error:
        record.update(status='FAIL',error=str(error),finished_utc=datetime.now(timezone.utc).isoformat())
        save()
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish',action='store_true')
    args=parser.parse_args()
    run(args.publish)
