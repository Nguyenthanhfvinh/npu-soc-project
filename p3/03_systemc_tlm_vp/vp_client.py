"""Data transport and independent scoreboards for the actual SystemC executable.

This module does not implement the DUT CSR/FSM/DMA or compute. The P3-01
oracle supplies only expected packing/descriptor data, never DUT output.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
P301 = ROOT / 'p3/01_golden_model_vectors'
P302 = ROOT / 'p3/02_quantized_mlp_cnn'
sys.path.insert(0, str(P301))
from golden_reference import Job, sizes, pack_operands, expected_actions

OFFSETS = {item['name']: item['offset'] for item in json.loads(
    (ROOT / 'p2/01_register_abi_interfaces/spec/npu_csr_abi.json').read_text())['registers']}
RUNS = []


def require(condition, message):
    if not condition:
        raise ValueError(message)


def binary_path():
    value = os.environ.get('NPU_VP_BINARY')
    require(value is not None and Path(value).is_file(), 'Set NPU_VP_BINARY to a built SystemC executable')
    return str(Path(value).resolve())


def program(m, n, k, bases=(0x100000, 0x400000, 0x700000)):
    commands = []
    for name, address in zip(('A', 'B', 'C'), bases):
        commands += [f'WRITE {OFFSETS[name+"_LO"]} {address & 0xffffffff} 15',
                     f'WRITE {OFFSETS[name+"_HI"]} {address >> 32} 15']
    commands += [f'WRITE {OFFSETS[name]} {value} 15' for name, value in zip(('M', 'N', 'K'), (m, n, k))]
    return commands


def run_script(commands, images=None):
    """Run actual SC_THREAD host and sockets, return written images + trace.

    Image records are (base, bytes, writable). Only the SystemC memory target
    changes a writable image during a run; Python never supplies expected C.
    """
    with tempfile.TemporaryDirectory(prefix='npu_p303_case_') as temp:
        temp = Path(temp)
        setup, dumps = [], []
        for name, (base, payload, writable) in (images or {}).items():
            require(name.isidentifier() and isinstance(payload, bytes), 'Invalid image fixture')
            path = temp / (name + '.input.bin')
            path.write_bytes(payload)
            setup.append(f'MAP {name} {base} {int(writable)} {path}')
            dumps.append(f'DUMP {name} {temp / (name + ".actual.bin")}')
        script, trace = temp / 'driver.txt', temp / 'trace.json'
        script.write_text('\n'.join(setup + commands + dumps) + '\n', encoding='ascii')
        result = subprocess.run([binary_path(), str(script), str(trace)], capture_output=True,
                                encoding='utf-8', errors='replace', timeout=60)
        require(result.returncode == 0, 'SystemC VP failed:\n' + result.stdout + result.stderr)
        data = json.loads(trace.read_text())
        require(data['systemc'].startswith('SystemC '), 'Actual SystemC runtime identity missing')
        actual = {name: (temp / (name + '.actual.bin')).read_bytes() for name in (images or {})}
        data['image_sha256'] = {name: hashlib.sha256(payload).hexdigest() for name, payload in actual.items()}
        data['input_sha256'] = {name: hashlib.sha256(spec[1]).hexdigest() for name, spec in (images or {}).items()}
        RUNS.append(data)
        return data, actual


def golden_case(name):
    folder = P301 / 'vectors' / name
    data = json.loads((folder / 'case.json').read_text())
    payload = {key: (folder / f'{key.lower()}_packed.bin').read_bytes() for key in ('A', 'B', 'C')}
    return data, payload, json.loads((folder / 'actions.json').read_text())


def image_commands(m, n, k, bases, payload):
    return [f'ALLOW {base} {base + len(payload[name]) - 1}' for name, base in zip(('A', 'B', 'C'), bases)] + program(m, n, k, bases)


def scoreboard(trace, expected, *, m, n, k, stalled=False):
    require(len(trace['actions']) == len(expected), 'Stage count mismatch')
    tokens = set()
    for actual, wanted in zip(trace['actions'], expected):
        wire = {key: value for key, value in actual.items() if key not in ('index', 'token')}
        wanted_wire = dict(wanted['wire'])
        wire['addr'] = int(wire['addr'], 16)
        if isinstance(wanted_wire['addr'], str):
            wanted_wire['addr'] = int(wanted_wire['addr'], 16)
        require(actual['index'] == wanted['index'] and wire == wanted_wire, 'Full stage payload mismatch')
        require(actual['token'] not in tokens, 'Owner token reused')
        tokens.add(actual['token'])
    wanted_bursts = [(b['addr'], b['beats'], row['kind'] == 'WRITE_C') for row in expected for b in row['bursts']]
    actual_bursts = [(int(b['addr'], 16), b['beats'], b['write']) for b in trace['bursts']]
    require(actual_bursts == [(int(a, 16) if isinstance(a, str) else a, b, w) for a, b, w in wanted_bursts], 'Burst descriptor mismatch')
    require(all(b['success'] and b['quiesced'] for b in trace['bursts']), 'Non-successful memory transaction')
    require(all(1 <= b['beats'] <= 16 and int(b['addr'], 16) % 8 == 0 and
                (int(b['addr'], 16) & 4095) + 8*b['beats'] <= 4096 for b in trace['bursts']), 'Illegal burst geometry')
    tiles = ((m + 7)//8) * ((n + 7)//8)
    require(trace['macs'] == m*n*k and trace['clears'] == tiles, 'MAC/accumulator ownership mismatch')
    internal = tiles*(33 + k + 15*((k + 63)//64))
    require(trace['internal_cycles'] == internal, 'P2-02 nominal internal ledger mismatch')
    expected_dma = sum(b['beats'] + 1 for b in trace['bursts'])
    require(trace['dma_cycles'] >= expected_dma if stalled else trace['dma_cycles'] == expected_dma, 'DMA latency ledger mismatch')
    final = trace['checkpoints'][-1]
    require(final['status'] == 2 and final['irq_status'] == 1 and final['index'] == len(expected) and not final['owned'], 'No clean final completion')
    # START/poll dispatch and stage retirement are separately visible time.
    require(trace['cycles'] >= trace['internal_cycles'] + trace['dma_cycles'] + trace['compute_stalls'], 'Time accounting double overlap')
    require(trace['terminal_cycle'] > trace['job_start_cycle'] and
            trace['terminal_cycle']-trace['job_start_cycle'] >= internal+trace['dma_cycles']+trace['compute_stalls'],
            'START-to-terminal accounting mismatch')


def run_gemm(m, n, k, bases, packed_a, packed_b, expected, *, stalled=False, extra_commands=()):
    layout = sizes(m, n, k)
    images = {'A': (bases[0], packed_a, False), 'B': (bases[1], packed_b, False),
              'C': (bases[2], bytes([0xcc])*layout['c_bytes'], True)}
    payload = {'A': packed_a, 'B': packed_b, 'C': bytes(layout['c_bytes'])}
    commands = image_commands(m, n, k, bases, payload)
    if stalled:
        commands += ['STALL_PERIOD 3 5', 'CE_PERIOD 7']
    commands += list(extra_commands) + ['WRITE 12 3 15', 'WRITE 4 1 15', 'POLL 6 2000000']
    trace, actual = run_script(commands, images)
    scoreboard(trace, expected, m=m, n=n, k=k, stalled=stalled)
    require(actual['A'] == packed_a and actual['B'] == packed_b, 'Input memory corrupted')
    return actual['C'], trace


def matrix_from_packed(data, m, n):
    require(len(data) == ((m+7)//8)*((n+7)//8)*256, 'Packed-C length mismatch')
    output = [[0]*n for _ in range(m)]
    nt = (n+7)//8
    for offset in range(0, len(data), 256):
        tile = offset//256
        for lane, value in enumerate(struct.unpack_from('<64i', data, offset)):
            row, col = (tile//nt)*8+lane//8, (tile%nt)*8+lane%8
            if row < m and col < n:
                output[row][col] = value
            else:
                require(value == 0, 'Nonzero output padding')
    return output


def vp_gemm(a, b, *, stalled=False):
    m, n, k = len(a), len(b[0]), len(b)
    bases = (0x100ff8, 0x400ff8, 0x700ff8) if stalled else (0x100000, 0x400000, 0x700000)
    pa, pb = pack_operands(a, b)
    expected = expected_actions(Job(m, n, k, *bases), [(0, 1 << 64)])
    packed, trace = run_gemm(m, n, k, bases, pa, pb, expected, stalled=stalled)
    return matrix_from_packed(packed, m, n), {'shape': [m, n, k], 'packed_sha256': hashlib.sha256(packed).hexdigest(),
        'cycles': trace['cycles'], 'internal_cycles': trace['internal_cycles'], 'dma_cycles': trace['dma_cycles'],
        'compute_stalls': trace['compute_stalls'], 'actions': len(trace['actions']), 'bursts': len(trace['bursts']),
        'start_to_terminal_cycles': trace['terminal_cycle']-trace['job_start_cycle'],
        'systemc': trace['systemc'], 'physical_timing_verified': False}
