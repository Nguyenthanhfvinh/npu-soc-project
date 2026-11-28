"""Run CPU-only vs. NPU-accelerated benchmarks on the CVA6/Cheshire RTL simulator (WSL/Linux).

Every phase boundary in bench_main.c is read after FENCE iorw,iorw, so stores and dirty D-cache
lines written by a phase are charged to that phase (see README.md). The NPU "hw" phase is
HAL submit -> IRQ -> ISR return; it includes HAL validation, MMIO and interrupt latency.
"""
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [
    str(ROOT / 'p3/01_golden_model_vectors'),
    str(ROOT / 'p3/04_trained_workloads'),
    str(ROOT / 'p3/03_systemc_tlm_vp'),
    str(ROOT / 'p3/02_quantized_mlp_cnn'),
]
from golden_reference import pack_operands, gemm as gemm_raw_int32


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_benchmark_firmware():
    fw_dir = ROOT / 'platform/cheshire_v0/firmware'
    include = ROOT / 'p2/01_register_abi_interfaces/include'
    cpu = ROOT / 'p3/02_quantized_mlp_cnn'
    elf = HERE / 'bench_firmware.elf'
    bin_file = HERE / 'bench_firmware.bin'
    cmd = [
        'riscv64-unknown-elf-gcc',
        '-std=c11', '-O2', '-g',
        '-march=rv64imac_zicsr_zifencei', '-mabi=lp64', '-mcmodel=medany',
        '-ffreestanding', '-fno-builtin', '-fno-stack-protector',
        '-ffunction-sections', '-fdata-sections',
        '-nostdlib', '-nostartfiles',
        '-Wall', '-Wextra', '-Werror',
        f'-I{include}', f'-I{fw_dir.parent}', f'-I{cpu}',
        '-T', str(fw_dir / 'cheshire_npu.ld'),
        str(fw_dir / 'crt0.S'),
        str(HERE / 'bench_main.c'),
        str(fw_dir.parent / 'npu_hal.c'),
        str(cpu / 'cpu_ops.c'),
        '-Wl,--gc-sections', '-lgcc',
        '-o', str(elf),
    ]
    subprocess.run(cmd, check=True)
    subprocess.run(['riscv64-unknown-elf-objcopy', '-O', 'binary', str(elf), str(bin_file)], check=True)
    return elf, bin_file


def run_sim(bin_file, name, params, maps):
    with tempfile.TemporaryDirectory(prefix='npu_bench_') as tmp:
        tmp = Path(tmp)
        rows = []
        def add_map(addr, data):
            f = tmp / f'{len(rows)}.bin'
            f.write_bytes(data)
            rows.append(f'{addr:x} {f}')

        add_map(0x80100000, struct.pack('<28Q', *params))
        for addr, data in maps:
            add_map(addr, data)

        script = tmp / 'maps.txt'
        script.write_text('\n'.join(rows) + '\n')
        result_path = tmp / 'result.json'
        sim_bin = Path.home() / 'npu-tests/cheshire-boot-build/npu_cheshire'
        cmd = [str(sim_bin), str(bin_file), str(script), str(result_path), '0']
        log_path = HERE / f'log_{name}.txt'
        with log_path.open('w') as stream:
            stream.write(repr(cmd) + '\n')
            stream.flush()
            r = subprocess.run(cmd, cwd=tmp, stdout=stream, stderr=subprocess.STDOUT, timeout=900)
        if r.returncode != 0:
            raise RuntimeError(f'Simulation failed for {name}:\n' + log_path.read_text()[-3000:])
        res = json.loads(result_path.read_text())
        c_bin = Path(str(result_path) + '.C.bin').read_bytes()
        # 0x807cf000 is at offset 0xf000 inside the 64 KiB dump starting at 0x807c0000
        perf_words = struct.unpack_from('<16Q', c_bin, 0xf000)
        res['perf_counters'] = list(perf_words)
        res['log'] = log_path.relative_to(ROOT).as_posix()
        res['log_sha256'] = sha(log_path)
        return res


def make_gemm_case(bin_file, name, m, n, k, seed):
    rng = random.Random(seed)
    a = [[rng.randint(-127, 127) for _ in range(k)] for _ in range(m)]
    b = [[rng.randint(-127, 127) for _ in range(n)] for _ in range(k)]
    c_gold = gemm_raw_int32(a, b)
    _, b_packed = pack_operands(a, b)

    a_bytes = struct.pack(f'<{m*k}b', *[v for row in a for v in row])
    b_bytes = struct.pack(f'<{k*n}b', *[v for row in b for v in row])
    c_bytes = struct.pack(f'<{m*n}i', *[v for row in c_gold for v in row])

    blob = bytearray()
    def append_aligned(data):
        blob.extend(b'\0' * ((-len(blob)) % 8))
        addr = 0x80101000 + len(blob)
        blob.extend(data)
        return addr

    a_addr = append_aligned(a_bytes)
    b_addr = append_aligned(b_bytes)
    c_gold_addr = append_aligned(c_bytes)

    params = [0] * 28
    params[0] = 0
    params[1] = m
    params[2] = n
    params[3] = k
    params[5] = a_addr
    params[6] = b_addr
    params[12] = c_gold_addr

    res = run_sim(bin_file, name, params, [(0x80101000, bytes(blob)), (0x80600000, b_packed)])
    p = res['perf_counters']
    macs = m * n * k
    return {
        'name': name,
        'shape': f'{m}x{n}x{k}',
        'M': m, 'N': n, 'K': k,
        'macs': macs,
        'pack_a_cycles': p[0],
        'fast_pack_a_cycles': p[10],
        'npu_hw_cycles': p[1],
        'unpack_c_cycles': p[2],
        'fast_unpack_c_cycles': p[11],
        'npu_e2e_cycles': p[3],
        'fast_npu_e2e_cycles': p[12],
        'fast_npu_hw_cycles': p[14],
        'cpu_only_cycles': p[4],
        'pack_a_instret': p[5],
        'npu_hw_instret': p[6],
        'unpack_c_instret': p[7],
        'npu_e2e_instret': p[8],
        'fast_npu_e2e_instret': p[13],
        'cpu_only_instret': p[9],
        'speedup_hw_only': round(p[4] / p[1], 3) if p[1] else None,
        'speedup_e2e': round(p[4] / p[3], 3) if p[3] else None,
        'speedup_e2e_fast': round(p[4] / p[12], 3) if p[12] else None,
        'pack_speedup': round(p[0] / p[10], 3) if p[10] else None,
        'instruction_reduction_ratio': round(p[9] / p[8], 3) if p[8] else None,
        'fast_instruction_reduction_ratio': round(p[9] / p[13], 3) if p[13] else None,
        'cpu_cycles_per_mac': round(p[4] / macs, 3),
        'npu_hw_cycles_per_mac': round(p[1] / macs, 4),
        'npu_hw_macs_per_cycle': round(macs / p[1], 3) if p[1] else None,
        'pe_utilization_pct': round(100.0 * macs / p[1] / 64, 2) if p[1] else None,
        'simulation': res,
    }


def make_network_case(bin_file, model_name, index=0):
    import trained_golden
    from trained_data import load
    from tensor_io import tensor, binary, matrix

    models, x, labels, training = load()
    p = models[model_name]
    inp = tensor([1, 784] if model_name == 'mlp' else [1, 28, 28, 1], x[index * 784 : (index + 1) * 784])
    expected = trained_golden.evaluate(model_name, p, inp)

    blob = bytearray()
    def add(data):
        blob.extend(b'\0' * ((-len(blob)) % 8))
        addr = 0x80101000 + len(blob)
        blob.extend(data)
        return addr

    params = [0] * 28
    params[0] = 10 if model_name == 'mlp' else 11
    params[5] = add(binary(inp))
    if model_name == 'mlp':
        params[6] = add(binary(p['weights1']))
        params[7] = add(binary(p['weights2']))
        params[8] = add(binary(p['bias1']))
        params[9] = add(binary(p['bias2']))
        params[10] = p['requant1']['M0']
        params[11] = p['requant1']['S']
        w1 = matrix(p['weights1'])
        w2 = matrix(p['weights2'])
        a1 = matrix(inp)
        a2 = matrix(expected['fc2.input'])
    else:
        params[6] = add(binary(p['conv_weights']))
        params[7] = add(binary(p['fc_weights']))
        params[8] = add(binary(p['conv_bias']))
        params[9] = add(binary(p['fc_bias']))
        params[10] = p['requant_conv']['M0']
        params[11] = p['requant_conv']['S']
        w1 = matrix(expected['conv.weights_b'])
        w2 = matrix(p['fc_weights'])
        a1 = matrix(expected['im2col'])
        a2 = matrix(expected['flatten'])

    _, b1 = pack_operands(a1, w1)
    _, b2 = pack_operands(a2, w2)
    name = f'net_{model_name}_{index:03d}'
    res = run_sim(bin_file, name, params, [(0x80101000, bytes(blob)), (0x80600000, b1), (0x80640000, b2)])
    c = res['perf_counters']
    return {
        'model': model_name,
        'index': index,
        'label': labels[index],
        'prediction': res['prediction'],
        'npu_net_total_cycles': c[0],
        'fast_npu_net_total_cycles': c[9],
        'npu_hw_gemm_cycles': c[1],
        'npu_pack_hw_unpack_cycles': c[2],
        'npu_cpu_non_gemm_cycles': c[3],
        'fast_pack_cycles': c[10],
        'fast_npu_hw_gemm_cycles': c[13],
        'fast_post_and_pool_cycles': c[11],
        'cpu_net_total_cycles': c[4],
        'cpu_gemm_cycles': c[5],
        'cpu_non_gemm_cycles': c[6],
        'npu_net_instret': c[7],
        'fast_npu_net_instret': c[12],
        'cpu_net_instret': c[8],
        'gemm_hw_speedup': round(c[5] / c[1], 3) if c[1] else None,
        'gemm_e2e_speedup': round(c[5] / c[2], 3) if c[2] else None,
        'end_to_end_network_speedup': round(c[4] / c[0], 3) if c[0] else None,
        'fast_end_to_end_network_speedup': round(c[4] / c[9], 3) if c[9] else None,
        'simulation': res,
    }


def main():
    started = datetime.now(timezone.utc).isoformat()
    print('Compiling benchmark firmware...', flush=True)
    elf, bin_file = compile_benchmark_firmware()

    gemm_shapes = [
        ('mlp_fc1_1x100x784', 1, 100, 784, 101),
        ('mlp_fc2_1x10x100', 1, 10, 100, 102),
        ('cnn_conv1_676x8x9', 676, 8, 9, 103),
        ('cnn_fc_1x10x1352', 1, 10, 1352, 104),
        ('tile_8x8x64', 8, 8, 64, 201),
        ('square_16x16x256', 16, 16, 256, 202),
        ('square_32x32x256', 32, 32, 256, 203),
        ('square_64x64x64', 64, 64, 64, 204),
    ]

    gemm_results = []
    for name, m, n, k, seed in gemm_shapes:
        print(f'Running GEMM benchmark {name} ({m}x{n}x{k})...', flush=True)
        row = make_gemm_case(bin_file, name, m, n, k, seed)
        print(f"  -> CPU-only: {row['cpu_only_cycles']:,} cyc | NPU HW: {row['npu_hw_cycles']:,} cyc ({row['speedup_hw_only']}x) | Base E2E: {row['npu_e2e_cycles']:,} cyc ({row['speedup_e2e']}x) | Fast E2E: {row['fast_npu_e2e_cycles']:,} cyc ({row['speedup_e2e_fast']}x)", flush=True)
        gemm_results.append(row)

    net_results = []
    for model_name in ('mlp', 'cnn'):
        print(f'Running full network benchmark {model_name}...', flush=True)
        row = make_network_case(bin_file, model_name, 0)
        print(f"  -> {model_name.upper()} CPU-only: {row['cpu_net_total_cycles']:,} cyc | Base NPU: {row['npu_net_total_cycles']:,} cyc ({row['end_to_end_network_speedup']}x) | Fast NPU: {row['fast_npu_net_total_cycles']:,} cyc ({row['fast_end_to_end_network_speedup']}x)", flush=True)
        net_results.append(row)

    out_data = {
        'status': 'PASS_CPU_VS_NPU_BENCHMARK',
        'measurement': ('Phase timestamps read after FENCE iorw,iorw; perf words zeroed at boot; '
                        'NPU hw phase = HAL submit to ISR return (includes MMIO/IRQ overhead); '
                        'CPU-only baseline = scalar C loop (-O2, rv64imac). RTL simulation at a '
                        'modelled 100 MHz, not silicon or board measurement.'),
        'supersedes': 'benchmark_results_20261114_unfenced_superseded.json',
        'started_utc': started,
        'finished_utc': datetime.now(timezone.utc).isoformat(),
        'clock_hz': 100000000,
        'firmware_elf_sha256': sha(elf),
        'firmware_bin_sha256': sha(bin_file),
        'gemm_benchmarks': gemm_results,
        'network_benchmarks': net_results,
    }
    (HERE / 'benchmark_results.json').write_text(json.dumps(out_data, indent=2) + '\n', encoding='utf-8')
    print('Saved benchmark_results.json successfully.', flush=True)


if __name__ == '__main__':
    main()
