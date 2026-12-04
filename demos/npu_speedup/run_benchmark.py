"""Measure real RV64 instructions on existing CVA6/Cheshire RTL, no host timing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import statistics
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'p3/01_golden_model_vectors'))
from golden_reference import gemm, pack_operands, logical_i8, logical_i32


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def command(args, log, timeout=600):
    with log.open('w') as stream:
        stream.write(repr(list(map(str, args))) + '\n')
        stream.flush()
        result = subprocess.run(list(map(str, args)), stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
    require(result.returncode == 0, log.read_text()[-4000:])


def build(out):
    fw = ROOT / 'platform/cheshire_v0/firmware'
    command(['riscv64-unknown-elf-gcc', '-std=c11', '-O2', '-g',
             '-march=rv64imac_zicsr_zifencei', '-mabi=lp64', '-mcmodel=medany',
             '-ffreestanding', '-fno-builtin', '-fno-stack-protector',
             '-ffunction-sections', '-fdata-sections', '-nostdlib', '-nostartfiles',
             '-Wall', '-Wextra', '-Werror', '-I'+str(fw.parent),
             '-I'+str(ROOT/'p2/01_register_abi_interfaces/include'),
             '-T', fw/'cheshire_npu.ld', fw/'crt0.S', HERE/'benchmark.c',
             fw.parent/'npu_hal.c', '-Wl,--gc-sections', '-lgcc', '-o', out/'benchmark.elf'], out/'compile.log')
    command(['riscv64-unknown-elf-objcopy', '-O', 'binary', out/'benchmark.elf', out/'benchmark.bin'], out/'objcopy.log')
    command(['riscv64-unknown-elf-objdump', '-d', out/'benchmark.elf'], out/'benchmark.dump')


def run(out, simulator, repetitions, real_cases=None):
    require(os.name != 'nt', 'Run this script inside Ubuntu WSL (see run.ps1).')
    require(simulator.is_file(), 'Missing CVA6 simulator; use tools/soc_milestone/build_boot.py first.')
    out.mkdir(parents=True, exist_ok=True)
    build(out)
    record = dict(status='RUNNING', started_utc=datetime.now(timezone.utc).isoformat(),
                  scope='CVA6/Cheshire RTL simulation; 100 MHz modeled clock; not board measurements',
                  weights='Static B prepacked offline for NPU; logical B cached for CPU. Dynamic A packing included.',
                  cpu='RV64IMAC scalar C GEMM, GCC -O2; private caches enabled; fresh boot each sample',
                  timing='rdcycle with memory fences; setup HAL init and golden comparisons excluded in both modes; polling completion',
                  simulator=str(simulator), simulator_sha256=sha(simulator),
                  firmware_sha256=sha(out/'benchmark.elf'), source_sha256=sha(HERE/'benchmark.c'),
                  repetitions=repetitions, cases=[])
    (out/'results.json').write_text(json.dumps(record, indent=2)+'\n')
    cases=real_cases or [(None,m,n,k,None,None) for m,n,k in [(1,8,64),(8,8,64),(13,10,65),(16,16,128),(32,32,128)]]
    for case_name, m, n, k, real_a, real_b in cases:
        folder = out / f'm{m}_n{n}_k{k}'
        folder.mkdir(exist_ok=True)
        a = real_a if real_a is not None else [[((i*13+q*7+3) % 31)-15 for q in range(k)] for i in range(m)]
        b = real_b if real_b is not None else [[((q*11+j*3+1) % 29)-14 for j in range(n)] for q in range(k)]
        _, pb = pack_operands(a, b)
        expected = logical_i32(gemm(a, b))
        fixtures = [(0x80101000, 'a.bin', logical_i8(a)), (0x80180000, 'b.bin', logical_i8(b)),
                    (0x80200000, 'golden.bin', expected), (0x80600000, 'b_packed.bin', pb)]
        for _, name, data in fixtures:
            (folder/name).write_bytes(data)
        samples = {'cpu': [], 'npu': []}
        for mode, name in enumerate(samples):
            for repeat in range(repetitions):
                tag = f'{name}_{repeat}'
                param = folder/(tag+'.params.bin')
                param.write_bytes(struct.pack('<4Q', m,n,k,mode))
                mapping = folder/(tag+'.maps.txt')
                mapping.write_text(f'80100000 {param}\n'+''.join(f'{addr:x} {folder/file}\n' for addr,file,_ in fixtures))
                result = folder/(tag+'.json')
                command([simulator, out/'benchmark.bin', mapping, result, '0'], folder/(tag+'.log'))
                execution = json.loads(result.read_text())
                require(execution['status']=='PASS' and execution['actual_cva6'] and execution['actual_cheshire'] and execution['assertions_enabled'], 'Missing actual RTL CPU')
                require(execution['audit_mac_events']==(m*n*k if mode else 0), 'PE MAC count mismatch')
                require(execution['audit_job_starts']==mode, 'START count mismatch')
                image = Path(str(result)+'.C.bin').read_bytes()
                require(image[0x8000:0x8000+len(expected)] == expected, 'Output mismatch')
                magic, total, packing, accelerator, unpacking, retired = struct.unpack_from('<6Q', image, 0xf000)
                require(magic == 0x4e505542 and total > 0 and retired > 0, 'Missing firmware counters')
                require((execution['npu_write_beats'] > 0) == bool(mode), 'CPU/NPU mode mismatch')
                if mode:
                    require(total == packing+accelerator+unpacking, 'Phase accounting mismatch')
                samples[name].append(dict(cycles=total, packing_cycles=packing, submit_dma_compute_poll_cycles=accelerator,
                                          unpack_cycles=unpacking, retired_instructions=retired,
                                          output_sha256=hashlib.sha256(expected).hexdigest(), execution=execution))
        c, v = samples['cpu'][0], samples['npu'][0]
        row = dict(m=m,n=n,k=k,macs=m*n*k,speedup=c['cycles']/v['cycles'],
                   cpu_cycles=c['cycles'],npu_cycles=v['cycles'],samples=samples)
        record['cases'].append(row)
        row['dataset']='trained_mnist' if real_cases else 'synthetic_formula'
        row['name']=case_name or f'synthetic_{m}x{n}x{k}'
        row['statistics']={mode:dict(median=statistics.median(s['cycles'] for s in rows),minimum=min(s['cycles'] for s in rows),maximum=max(s['cycles'] for s in rows)) for mode,rows in samples.items()}
        row['cpu_cycles']=row['statistics']['cpu']['median']
        row['npu_cycles']=row['statistics']['npu']['median']
        row['speedup']=row['cpu_cycles']/row['npu_cycles']
        print(f'{m:2}x{n:2}x{k:3}: CPU {c["cycles"]:9,} | CPU+NPU {v["cycles"]:9,} | {row["speedup"]:.3f}x', flush=True)
        (out/'results.json').write_text(json.dumps(record, indent=2)+'\n')
    record.update(status='PASS', finished_utc=datetime.now(timezone.utc).isoformat())
    record['artifacts_sha256'] = {str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name not in ('results.json','RESULTS.md')}
    (out/'results.json').write_text(json.dumps(record, indent=2)+'\n')
    lines = ['# CVA6 CPU versus CPU + NPU', '', 'Measured on the real CVA6/Cheshire RTL with a 100 MHz model clock. Not a board measurement.', '',
             'B is a static weight matrix, prepacked offline. The NPU figure includes pack A, HAL/CSR, DMA, compute, polling and unpack C.',
             'The CPU uses scalar C GEMM compiled with GCC -O2, with caches enabled. Each sample boots fresh; the golden check is outside the measured region.', '',
             '| M × N × K | CPU cycles | CPU+NPU cycles | Speedup | Pack A | NPU + driver | Unpack |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for r in record['cases']:
        s=r['samples']['npu'][0]
        lines.append(f'| {r["m"]} × {r["n"]} × {r["k"]} | {r["cpu_cycles"]:,} | {r["npu_cycles"]:,} | {r["speedup"]:.3f}× | {s["packing_cycles"]:,} | {s["submit_dma_compute_poll_cycles"]:,} | {s["unpack_cycles"]:,} |')
    lines += ['', f'{repetitions} runs/mode/case, bit-exact against the independent Python golden reference. Speedup = CPU cycles / CPU+NPU cycles.',
              '1 cycle = 10 ns at the assumed clock. This comparison is for GEMM; it is not the whole-network MLP/CNN speedup.',
              'The NPU uses polling, so the CPU instruction count does not represent CPU offload with IRQ/WFI. Firmware startup and weight prepacking are outside the measured region; caches are not warmed before measurement.', '']
    (out/'RESULTS.md').write_text('\n'.join(lines), encoding='utf-8')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=HERE/'results')
    parser.add_argument('--simulator',type=Path,default=ROOT/'demos/mnist_app/rtl_build/npu_cheshire')
    parser.add_argument('--repetitions',type=int,default=2)
    args=parser.parse_args()
    require(args.repetitions > 0, 'Repetitions must be positive')
    sys.path.insert(0,str(ROOT/'demos/mnist_app'))
    from simulator_binding import verified_simulator
    bound,_,_=verified_simulator()
    require(sha(args.simulator)==sha(bound),'Use verified current simulator')
    run(args.out.resolve(), args.simulator.resolve(), args.repetitions)
