"""Run whole-network CPU and CPU+NPU firmware on real prebuilt CVA6 RTL."""
from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import time

from model import HERE, ROOT, TRAINED, Models, matrix, binary
from golden_reference import pack_operands
import golden_ops
from simulator_binding import verified_simulator
from build_verified_simulator import project_inputs


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_hashes():
    fw = ROOT/'platform/cheshire_v0/firmware'
    paths = [HERE/'firmware.c', HERE/'rtl_backend.py', HERE/'model.py',HERE/'simulator_binding.py',
             HERE/'benchmark_suite.py', ROOT/'demos/npu_speedup/run_benchmark.py', ROOT/'demos/npu_speedup/benchmark.c',
             fw/'crt0.S', fw/'cheshire_npu.ld', fw.parent/'npu_hal.c', fw.parent/'npu_hal.h',
             ROOT/'p2/01_register_abi_interfaces/include/npu_csr.h',
             ROOT/'p3/02_quantized_mlp_cnn/cpu_ops.c', ROOT/'p3/02_quantized_mlp_cnn/cpu_ops.h',
             ROOT/'p3/02_quantized_mlp_cnn/golden_ops.py',
             ROOT/'p3/01_golden_model_vectors/golden_reference.py',
             TRAINED/'trained_data.py', TRAINED/'trained_golden.py',
             TRAINED/'artifacts/SHA256SUMS.txt', TRAINED/'artifacts/mlp.json', TRAINED/'artifacts/cnn.json']
    result={p.relative_to(ROOT).as_posix():sha(p) for p in paths}
    result.update(project_inputs())
    result['demos/mnist_app/rtl_build/manifest.json']=sha(HERE/'rtl_build/manifest.json')
    return result


def progress(message):
    print('PROGRESS|'+message, flush=True)


def command(args, log, cancel, timeout=600):
    started=time.monotonic()
    with log.open('w', encoding='utf-8') as f:
        f.write(repr(list(map(str,args)))+'\n')
        f.flush()
        process=subprocess.Popen(list(map(str,args)),stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        while process.poll() is None:
            if cancel.exists() or time.monotonic()-started > timeout:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                raise RuntimeError('Measurement cancelled.' if cancel.exists() else 'Simulation timed out; see '+str(log))
            time.sleep(.2)
    require(process.returncode==0, 'Command failed; see '+str(log)+'\n'+log.read_text(errors='replace')[-2000:])


def build(out, cancel):
    fw=ROOT/'platform/cheshire_v0/firmware'
    cpu=ROOT/'p3/02_quantized_mlp_cnn'
    progress('Compiling RISC-V firmware with -O2')
    command(['riscv64-unknown-elf-gcc','-std=c11','-O2','-g','-march=rv64imac_zicsr_zifencei',
             '-mabi=lp64','-mcmodel=medany','-ffreestanding','-fno-builtin','-fno-stack-protector',
             '-ffunction-sections','-fdata-sections','-nostdlib','-nostartfiles','-Wall','-Wextra','-Werror',
             '-I'+str(fw.parent),'-I'+str(ROOT/'p2/01_register_abi_interfaces/include'),'-I'+str(cpu),
             '-T',fw/'cheshire_npu.ld',fw/'crt0.S',HERE/'firmware.c',fw.parent/'npu_hal.c',cpu/'cpu_ops.c',
             '-Wl,--gc-sections','-lgcc','-o',out/'firmware.elf'],out/'compile.log',cancel,120)
    command(['riscv64-unknown-elf-objcopy','-O','binary',out/'firmware.elf',out/'firmware.bin'],out/'objcopy.log',cancel,30)


def execute(request, out, simulator=None):
    require(os.name!='nt','The RTL backend must run in Ubuntu WSL.')
    bound_simulator,manifest,manifest_sha=verified_simulator()
    simulator=simulator or bound_simulator
    require(simulator.is_file() and sha(simulator)==manifest['binary_sha256'],'The simulator does not belong to the verified clean RTL build.')
    out=out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cancel=out/'cancel_requested'
    sources=source_hashes()
    record=dict(status='RUNNING',started_utc=datetime.now(timezone.utc).isoformat(),
                model=request['model'],pixels=request['pixels'],sources_sha256=sources,
                simulator_sha256=sha(simulator),simulator_build_sha256=manifest_sha,
                scope='Clean-built actual CVA6/Cheshire RTL with passive PE monitors; full INT8 network, 100 MHz modeled clock; not FPGA board',
                timing='rdcycle fences, fresh boot each mode, scalar GCC -O2; excludes boot/HAL init/golden checks/GUI/image preprocessing',
                weights='Static logical and NPU-packed weights preloaded; dynamic A packing, DMA, polling, unpack and CPU postprocessing included',
                clock_hz=100_000_000,executions={})
    target=out/'result.json'
    try:
        progress('Checking the INT8 model and generating reference results')
        models=Models()
        reference,traces=models.infer(request['pixels'],request['model'])
        record.update(reference=reference,input_sha256=reference['input_sha256'])
        cnn=request['model']=='cnn'
        p=models.parameters[request['model']]
        b1=golden_ops.weights_to_matrix(p['conv_weights']['data'],8,3,3,1) if cnn else matrix(p['weights1'])
        b2=matrix(p['fc_weights'] if cnn else p['weights2'])
        # Only shape placeholders are needed to serialize static B weights.
        _,bp1=pack_operands([[0]*(9 if cnn else 784) for _ in range(676 if cnn else 1)],b1)
        _,bp2=pack_operands([[0]*(1352 if cnn else 100)],b2)
        fixtures=[]
        def add(address,name,data):
            (out/name).write_bytes(data)
            fixtures.append((address,name))
        add(0x80101000,'input.bin',bytes(request['pixels']))
        add(0x80110000,'w1.bin',bytes(v&255 for row in b1 for v in row))
        add(0x80140000,'w2.bin',bytes(v&255 for row in b2 for v in row))
        add(0x80150000,'bias1.bin',binary(p['conv_bias'] if cnn else p['bias1']))
        add(0x80151000,'bias2.bin',binary(p['fc_bias'] if cnn else p['bias2']))
        add(0x80152000,'golden_logits.bin',struct.pack('<10i',*reference['logits']))
        add(0x80600000,'packed_w1.bin',bp1)
        add(0x80640000,'packed_w2.bin',bp2)
        coefficient=p['requant_conv' if cnn else 'requant1']
        build(out,cancel)
        for mode,name in enumerate(('cpu','npu')):
            require(not cancel.exists(),'Measurement cancelled.')
            progress('Running the entire network on the CVA6 CPU' if not mode else 'Running the entire network on CVA6 + NPU')
            params=struct.pack('<10Q',int(cnn),mode,0x80101000,0x80110000,0x80140000,
                               0x80150000,0x80151000,coefficient['M0'],coefficient['S'],0x80152000)
            (out/(name+'.params.bin')).write_bytes(params)
            maps=out/(name+'.maps.txt')
            maps.write_text(f'80100000 {out/(name+".params.bin")}\n'+''.join(f'{a:x} {out/n}\n' for a,n in fixtures))
            raw=out/(name+'.json')
            command([simulator,out/'firmware.bin',maps,raw,'0'],out/(name+'.log'),cancel,600)
            execution=json.loads(raw.read_text())
            require(execution['status']=='PASS' and execution['actual_cva6'] and execution['actual_cheshire'] and execution['assertions_enabled'],'Missing CPU RTL evidence')
            image=Path(str(raw)+'.C.bin').read_bytes()
            magic,total,pre,g1,post,g2,final,retired,prediction,model_id,mode_id=struct.unpack_from('<11Q',image,0xf000)
            require(magic==0x4d4e495354 and total>0 and total==pre+g1+post+g2+final,'Counter/phase accounting mismatch')
            require(model_id==int(cnn) and mode_id==mode,'Wrong firmware mode')
            require((execution['npu_write_beats']>0)==bool(mode),'NPU traffic/mode mismatch')
            require(execution['audit_mac_events']==((62192 if cnn else 79400) if mode else 0),'Actual PE MAC-event count mismatch')
            require(execution['audit_job_starts']==(2 if mode else 0),'Actual CSR START count mismatch')
            require(execution['audit_compute_starts']==((129 if cnn else 173) if mode else 0),'Actual compute chunk count mismatch')
            require(execution['retired_rdcycle']==6 and execution['retired_rdinstret']==2,'CPU did not retire expected timing instructions')
            require(execution['isr_claims']==execution['isr_completes']==execution['mret_instructions']==0,'Polling demo must not report interrupt-handler execution')
            expected=[(0,'conv.raw' if cnn else 'fc1.raw'),(0x6000,'conv.relu' if cnn else 'fc1.relu'),
                      (0x9000,'flatten' if cnn else 'fc2.input'),(0x8100,'fc.raw' if cnn else 'fc2.raw'),
                      (0x8000,'fc.logits' if cnn else 'fc2.logits')]
            hashes={}
            for offset,key in expected:
                data=binary(traces[key])
                require(image[offset:offset+len(data)]==data,'RTL tensor mismatch: '+key)
                hashes[key]=hashlib.sha256(data).hexdigest()
            require(prediction==reference['prediction'],'Prediction mismatch')
            record['executions'][name]=dict(cycles=total,inference_ms=total/100000,retired_instructions=retired,
                                            prediction=prediction,logits=list(struct.unpack_from('<10i',image,0x8000)),
                                            phases=dict(preprocess=pre,gemm1=g1,cpu_postprocess=post,gemm2=g2,final=final),
                                            tensor_sha256=hashes,execution=execution)
        require(record['executions']['cpu']['logits']==record['executions']['npu']['logits'],'CPU/NPU logits differ')
        require(source_hashes()==sources,'Sources changed during measurement; please measure again.')
        record['speedup']=record['executions']['cpu']['cycles']/record['executions']['npu']['cycles']
        record.update(status='PASS',firmware_sha256=sha(out/'firmware.elf'),finished_utc=datetime.now(timezone.utc).isoformat())
        record['artifacts_sha256']={p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name not in ('result.json','request.json','worker.log','cancel_requested')}
        progress('PASS: CPU and NPU match all 5 tensors; entire network measured')
        return record
    except Exception as error:
        record.update(status='CANCELLED' if cancel.exists() else 'FAIL',error=str(error),finished_utc=datetime.now(timezone.utc).isoformat())
        raise
    finally:
        target.write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def validate_result(path, current_sources=True):
    path=Path(path)
    record=json.loads(path.read_text(encoding='utf-8'))
    require(record['status']=='PASS','RTL result is not PASS')
    if current_sources:
        require(record['sources_sha256']==source_hashes(),'RTL result belongs to an older revision; remeasurement is required.')
        _,manifest,manifest_sha=verified_simulator()
        require(record['simulator_build_sha256']==manifest_sha and record['simulator_sha256']==manifest['binary_sha256'],'Simulator binding mismatch')
    require(record['clock_hz']==100_000_000,'Wrong clock conversion')
    require(record['model'] in ('mlp','cnn'),'Unknown model')
    pixels=record['pixels']
    require(record['input_sha256']==hashlib.sha256(bytes(pixels)).hexdigest(),'Input binding mismatch')
    reference,traces=Models().infer(pixels,record['model'])
    require(record['reference']['prediction']==reference['prediction'] and record['reference']['logits']==reference['logits'],'Independent model result mismatch')
    needed={'firmware.elf','firmware.bin','cpu.json','npu.json','cpu.json.C.bin','npu.json.C.bin',
            'cpu.params.bin','npu.params.bin','input.bin','w1.bin','w2.bin','packed_w1.bin','packed_w2.bin',
            'cpu.log','npu.log','compile.log','golden_logits.bin'}
    require(needed.issubset(record['artifacts_sha256']),'Missing artifact inventory')
    for name,digest in record['artifacts_sha256'].items():
        require(Path(name).name==name and sha(path.parent/name)==digest,'Artifact drift: '+name)
    require((path.parent/'input.bin').read_bytes()==bytes(pixels),'Input bytes mismatch')
    require(sha(path.parent/'firmware.elf')==record['firmware_sha256'],'ELF binding mismatch')
    cnn=record['model']=='cnn'
    expected=[(0,'conv.raw' if cnn else 'fc1.raw'),(0x6000,'conv.relu' if cnn else 'fc1.relu'),
              (0x9000,'flatten' if cnn else 'fc2.input'),(0x8100,'fc.raw' if cnn else 'fc2.raw'),
              (0x8000,'fc.logits' if cnn else 'fc2.logits')]
    for mode,name in enumerate(('cpu','npu')):
        row=record['executions'][name]
        image=(path.parent/(name+'.json.C.bin')).read_bytes()
        magic,total,pre,g1,post,g2,final,retired,prediction,model_id,mode_id=struct.unpack_from('<11Q',image,0xf000)
        require(magic==0x4d4e495354 and total==row['cycles']>0 and model_id==int(cnn) and mode_id==mode,'Counter/model/mode drift')
        require([pre,g1,post,g2,final]==[row['phases'][k] for k in ('preprocess','gemm1','cpu_postprocess','gemm2','final')],'Phase counters drift')
        require(retired==row['retired_instructions']>0 and prediction==row['prediction']==reference['prediction'],'Retirement/prediction drift')
        require(row['inference_ms']==total/100000,'Latency conversion drift')
        require(list(struct.unpack_from('<10i',image,0x8000))==row['logits']==record['reference']['logits'],'Logit drift')
        require(sum(row['phases'].values())==row['cycles'],'Phase sum drift')
        execution=json.loads((path.parent/(name+'.json')).read_text())
        require(execution==row['execution'] and execution['status']=='PASS' and execution['actual_cva6'] and execution['actual_cheshire'] and execution['assertions_enabled'],'Raw execution drift')
        require(execution['audit_mac_events']==((62192 if cnn else 79400) if mode else 0),'PE MAC provenance drift')
        require(execution['audit_job_starts']==(2 if mode else 0),'CSR START provenance drift')
        require(execution['audit_compute_starts']==((129 if cnn else 173) if mode else 0),'Compute chunk provenance drift')
        require(execution['retired_rdcycle']==6 and execution['retired_rdinstret']==2,'Timing instruction provenance drift')
        require(execution['isr_claims']==execution['isr_completes']==execution['mret_instructions']==0,'Polling/ISR metadata drift')
        require((execution['npu_write_beats']>0)==bool(mode),'NPU DMA provenance drift')
        require(set(row['tensor_sha256'])=={key for _,key in expected},'Incomplete tensor inventory')
        for offset,key in expected:
            data=binary(traces[key])
            require(image[offset:offset+len(data)]==data and hashlib.sha256(data).hexdigest()==row['tensor_sha256'][key],'Tensor drift: '+key)
    require(record['speedup']==record['executions']['cpu']['cycles']/record['executions']['npu']['cycles'],'Speedup drift')
    return record


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--check',type=Path)
    args=parser.parse_args()
    if args.check:
        d=validate_result(args.check)
        print('PASS: '+d['model']+' full-network RTL result and hashes.')
    else:
        require(args.request is not None and args.out is not None,'Use --request and --out, or --check')
        execute(json.loads(args.request.read_text(encoding='utf-8')),args.out)
