"""Actual P2 GEMM + independent C11 CPU path; no golden layer imports/calls."""
from dataclasses import asdict
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '01_golden_model_vectors'))
from installed_bindings import (ControllerFSMLiveIntegration, Controller, CSRController,
    TileWave, DMASession, ImageMemory, Signals, State, abi, protocol_trace_check, source_paths)
from golden_reference import Job, sizes, pack_operands, expected_actions
from tensor_io import tensor, matrix, flatten, digest
from model_schema import validate, validate_input


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unpack_actual(data, m, n):
    """CPU-side packed-C decode, separate implementation from P3-01 unpack."""
    nt = (n + 7) // 8
    if len(data) != ((m + 7) // 8) * nt * 256:
        raise ValueError('actual C length mismatch')
    result = [[0] * n for _ in range(m)]
    for offset in range(0, len(data), 256):
        tile = offset // 256
        lanes = struct.unpack_from('<64i', data, offset)
        for r in range(8):
            for col in range(8):
                i, j = (tile // nt) * 8 + r, (tile % nt) * 8 + col
                value = lanes[r * 8 + col]
                if i < m and j < n:
                    result[i][j] = value
                elif value != 0:
                    raise ValueError('nonzero actual C padding')
    return result


def live_gemm(a, b, *, stalled=False):
    m, n, k = len(a), len(b[0]), len(b)
    layout = sizes(m, n, k)
    bases = (0x100ff8, 0x400ff8, 0x700ff8) if stalled else (0x100000, 0x400000, 0x700000)
    regions = tuple((base, base + length) for base, length in zip(bases,
                    (layout['a_bytes'], layout['b_bytes'], layout['c_bytes'])))
    owner = ControllerFSMLiveIntegration(a, b, dma_regions=regions, bases=bases, autostart=False)
    require(type(owner.fsm) is Controller and type(owner.csr) is CSRController and type(owner.memory) is ImageMemory,
            'unexpected installed engine type')
    pa, pb = pack_operands(a, b)
    require(owner.sources == (pa, pb), 'P1 packing disagrees with independent P3-01 packing')
    plan = expected_actions(Job(m, n, k, *bases), regions)
    require(not owner.write('CONTROL', abi.CTRL_START).error, 'START bus error')
    result = owner.run(
        ready_policy=(lambda current: current.cycles % 5 != 0) if stalled else None,
        ce_policy=(lambda current: current.cycles % 7 != 0) if stalled else None,
        pins_policy=(lambda current: Signals(**{key: current.cycles % period != 0 for key, period in
                          zip(vars(Signals()), (3, 5, 7, 11, 13, 17, 19))})) if stalled else None)
    require(owner.fsm.state == State.DONE and owner.output_valid and type(owner.wave) is TileWave,
            'no successful completion on actual engines')
    require(owner.memory.image('A') == pa and owner.memory.image('B') == pb, 'inputs changed')
    expected = [(p['kind'], p['tile'], -1 if p['chunk'] is None else p['chunk'],
                 -1 if p['addr'] is None else p['addr'], p['size']) for p in plan]
    require([x.tuple5() for x in owner.accepted_actions] == expected, 'stage tuples mismatch')
    require([asdict(c) for c in owner.commands] == [p['wire'] for p in plan], 'ABI wire payload mismatch')
    require(len({x.token for x in owner.accepted_actions}) == len(plan), 'duplicate token acceptance')
    dma_plan = [p for p in plan if p['bursts']]
    require(len(dma_plan) == len(owner.sessions), 'session count mismatch')
    for session, desc in zip(owner.sessions, dma_plan):
        require(type(session) is DMASession and session.succeeded and session.quiesced, 'bad actual DMA session')
        protocol_trace_check(session.trace)
        require([(b.addr, b.beats) for b in session.bursts] == [(b['addr'], b['beats']) for b in desc['bursts']],
                'burst geometry mismatch')
    require(len(owner.memory.read_log) == layout['output_tiles'] * layout['k_chunks'] * 128 and
            len(owner.memory.write_log) == layout['output_tiles'] * 32, 'beat count mismatch')
    require(sum(c.clear_acc for c in owner.commands) == layout['output_tiles'] and
            sum(c.useful_macs for c in owner.chunk_info) == m * n * k, 'clear/MAC count mismatch')
    require(owner.csr.action_index == len(plan) and owner.fsm.index == len(plan), 'index mismatch')
    record = {'shape': [m, n, k], 'actions': len(plan), 'sessions': len(owner.sessions),
              'raw_packed_sha256': digest(result), 'control_edges': owner.cycles,
              'internal_modeled_cycles': owner.internal_cycles, 'dma_modeled_cycles': owner.dma_cycles,
              'physical_timing_verified': False, 'stalled': stalled}
    return unpack_actual(result, m, n), record


def evaluate(model, p, inp, cpu, *, stalled=False):
    validate(model, p)
    validate_input(model, inp)
    traces = {'input': tensor(inp['shape'], inp['data'])}
    ledger = []
    if model == 'mlp':
        batch = inp['shape'][0]
        first, info = live_gemm(matrix(inp), matrix(p['weights1']), stalled=stalled)
        ledger.append(dict(info, layer='fc1'))
        traces['fc1.raw'] = tensor([batch, 100], flatten(first), 'i32')
        bias = cpu.bias_add(first, p['bias1']['data'])
        traces['fc1.biased'] = tensor([batch, 100], flatten(bias), 'i32')
        rr, qq = cpu.requantize(bias, p['requant1']['M0'], p['requant1']['S'])
        traces['fc1.rounded'] = tensor([batch, 100], flatten(rr), 'i32')
        traces['fc1.quant'] = tensor([batch, 100], flatten(qq))
        act = cpu.relu(flatten(qq))
        traces['fc1.relu'] = tensor([batch, 100], act)
        traces['fc2.input'] = tensor([batch, 100], cpu.copy(act))
        second, info = live_gemm(matrix(traces['fc2.input']), matrix(p['weights2']), stalled=stalled)
        ledger.append(dict(info, layer='fc2'))
        traces['fc2.raw'] = tensor([batch, 10], flatten(second), 'i32')
        logits = cpu.bias_add(second, p['bias2']['data'])
        traces['fc2.logits'] = tensor([batch, 10], flatten(logits), 'i32')
        traces['argmax'] = tensor([batch], cpu.argmax(logits), 'i32')
    elif model == 'cnn':
        cols = cpu.im2col(inp['data'], 28, 28, 1)
        weights = cpu.weights_to_matrix(p['conv_weights']['data'], 8, 3, 3, 1)
        traces['im2col'] = tensor([676, 9], flatten(cols))
        traces['conv.weights_b'] = tensor([9, 8], flatten(weights))
        first, info = live_gemm(cols, weights, stalled=stalled)
        ledger.append(dict(info, layer='conv'))
        traces['conv.raw'] = tensor([676, 8], flatten(first), 'i32')
        bias = cpu.bias_add(first, p['conv_bias']['data'])
        traces['conv.biased'] = tensor([676, 8], flatten(bias), 'i32')
        rr, qq = cpu.requantize(bias, p['requant_conv']['M0'], p['requant_conv']['S'])
        traces['conv.rounded'] = tensor([676, 8], flatten(rr), 'i32')
        traces['conv.quant'] = tensor([1, 26, 26, 8], flatten(qq))
        act = cpu.relu(flatten(qq))
        traces['conv.relu'] = tensor([1, 26, 26, 8], act)
        pooled = cpu.pool2(act, 26, 26, 8)
        traces['pool'] = tensor([1, 13, 13, 8], pooled)
        traces['flatten'] = tensor([1, 1352], cpu.copy(pooled))
        second, info = live_gemm(matrix(traces['flatten']), matrix(p['fc_weights']), stalled=stalled)
        ledger.append(dict(info, layer='fc'))
        traces['fc.raw'] = tensor([1, 10], flatten(second), 'i32')
        logits = cpu.bias_add(second, p['fc_bias']['data'])
        traces['fc.logits'] = tensor([1, 10], flatten(logits), 'i32')
        traces['argmax'] = tensor([1], cpu.argmax(logits), 'i32')
    else:
        raise ValueError('unknown model')
    return traces, ledger


def compare(actual, expected):
    require(list(actual) == list(expected), 'intermediate tensor names/order mismatch')
    for name in expected:
        require(actual[name] == expected[name], 'bit-exact intermediate mismatch: ' + name)
    return len(expected)
