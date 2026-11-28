"""Drive real installed P2-04/01/02/03 with exported inputs; score independent C."""
from dataclasses import asdict
import argparse
from pathlib import Path
import sys

from golden_reference import unpack_c
from vector_package import (HERE, action_import, digest, generate, job_import, json_bytes,
                            read_case, regions_import, strict_json)
from installed_bindings import (ControllerFSMLiveIntegration, CSRController, Request, Controller,
    TileWave, DMASession, ImageMemory, Signals, State, OFFSETS, abi, protocol_trace_check, source_paths)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_live_case(out, name, *, stalled=False):
    case, files = read_case(out, name)
    job = job_import(case['job'])
    expected_actions = [action_import(a) for a in strict_json(files['actions.json'])]
    live = ControllerFSMLiveIntegration(case['a'], case['b'], autostart=False,
        dma_regions=regions_import(case['dma_regions']), dma_addr_bits=case['address_bits'],
        bases=(job.a_base, job.b_base, job.c_base))
    require(type(live.fsm) is Controller and type(live.csr) is CSRController, 'replacement controller detected')
    require(live.golden == files['c_packed.bin'], 'P1 prepared golden disagrees with independent artifact')
    # Initialize an ACTUAL ImageMemory from the exported operands, before START.
    # A/B remain read-only. Never replace FSM/DMA/compute or overwrite C with golden.
    live.memory = ImageMemory((('A', job.a_base, files['a_packed.bin']),
                              ('B', job.b_base, files['b_packed.bin']),
                              ('C', job.c_base, bytes([0xa5]) * case['sizes']['c_bytes'])))
    require(type(live.memory) is ImageMemory, 'replacement memory detected')
    response = live.write('CONTROL', abi.CTRL_START)
    require(not response.error, 'valid START bus error')
    for _ in range(200000):
        if live.fsm.state != State.RUN:
            break
        cycle = live.cycles
        pins = Signals(**{field: cycle % prime != 0 for field, prime in zip(
            vars(Signals()), (3, 5, 7, 11, 13, 17, 19))}) if stalled else Signals()
        live.step(ready=not stalled or cycle % 5 != 0,
                  ce=not stalled or cycle % 7 != 0, pins=pins)
    else:
        raise TimeoutError('live job did not complete; no ownership release assumed')
    require(live.output_valid and live.fsm.state == State.DONE and live.csr.phase == abi.Phase.DONE,
            f'job did not reach actual DONE: {name}')
    actual_c = live.memory.image('C')
    require(actual_c == files['c_packed.bin'], f'actual DMA C mismatch: {name}')
    require(unpack_c(actual_c, job.m, job.n, job.k) == case['expected_c'], 'logical C/padding mismatch')
    require((live.memory.image('A'), live.memory.image('B')) == (files['a_packed.bin'], files['b_packed.bin']),
            'input image changed')
    actual_actions = [a.tuple5() for a in live.accepted_actions]
    wanted_actions = [(a['kind'], a['tile'], -1 if a['chunk'] is None else a['chunk'],
                       -1 if a['addr'] is None else a['addr'], a['size']) for a in expected_actions]
    require(actual_actions == wanted_actions, 'independent full action tuple mismatch')
    require([asdict(c) for c in live.commands] == [a['wire'] for a in expected_actions], 'wire descriptor mismatch')
    require(len({a.token for a in live.accepted_actions}) == len(expected_actions), 'duplicate/missing acceptance')
    count = case['sizes']['action_count']
    require(live.fsm.index == live.csr.action_index == live.read('ACTION_COUNT') == count, 'index/count mismatch')
    require(live.read('IRQ_STATUS') == abi.IRQ_DONE and live.read('ERROR_CODE') == 0, 'terminal CSR mismatch')
    require(sum(c.clear_acc for c in live.commands) == case['sizes']['output_tiles'], 'tile clear count mismatch')
    require(sum(c.useful_macs for c in live.chunk_info) == job.m * job.n * job.k, 'useful MAC mismatch')
    dma_actions = [a for a in expected_actions if a['bursts']]
    require(len(live.sessions) == len(dma_actions), 'DMA session count mismatch')
    for session, action in zip(live.sessions, dma_actions):
        require(type(session) is DMASession and session.succeeded and session.quiesced, 'failed/replaced DMA')
        require(protocol_trace_check(session.trace), 'independent monitor rejected trace')
        bursts = [{'addr': b.addr, 'beats': b.beats, 'size': b.axi_size, 'len': b.axi_len, 'burst': 'INCR'}
                  for b in session.bursts]
        require(bursts == action['bursts'], 'independent burst plan mismatch')
    reads = case['sizes']['output_tiles'] * case['sizes']['k_chunks'] * 128
    writes = case['sizes']['output_tiles'] * 32
    require(len(live.memory.read_log) == reads and len(live.memory.write_log) == writes, 'beat counts mismatch')
    # Canonical inputs additionally satisfy the adapter's original internal oracle.
    # Dirty inputs are legal masked stimuli; its old canonical A/B snapshot differs,
    # so the external byte/action/trace scoreboard above is authoritative for those.
    if not case['padding_byte']:
        require(live.verify_result() == actual_c, 'installed canonical scoreboard failed')
    return {'id': name, 'stalled': stalled, 'status': 'PASS', 'actions': count,
            'dma_sessions': len(live.sessions), 'read_beats': reads, 'write_beats': writes,
            'actual_c_sha256': digest(actual_c), 'control_edges': live.cycles,
            'internal_modeled_cycles': live.internal_cycles, 'dma_modeled_cycles': live.dma_cycles,
            'physical_timing_verified': False}


def check_request_case(row):
    job, regions = job_import(row['job']), regions_import(row['regions'])
    controller = CSRController(dma_regions=regions, dma_addr_bits=row['address_bits'])
    for name, value in (('A_LO', job.a_base & 0xffffffff), ('A_HI', job.a_base >> 32),
                        ('B_LO', job.b_base & 0xffffffff), ('B_HI', job.b_base >> 32),
                        ('C_LO', job.c_base & 0xffffffff), ('C_HI', job.c_base >> 32),
                        ('M', job.m), ('N', job.n), ('K', job.k), ('CONTROL', abi.CTRL_START)):
        response = controller.cycle(Request(OFFSETS[name], True, value))
        require(response.ready and not response.error, f'unexpected programming bus error: {row["id"]}')
    require(controller.read(OFFSETS['ERROR_CODE']) == row['expected_error'], 'request error code mismatch')
    require(controller.read(OFFSETS['ACTION_COUNT']) == row['expected_actions'], 'request action count mismatch')
    if row['expected_error']:
        require(controller.phase == abi.Phase.ERROR and controller.current_action is None, 'invalid job offered action')
        require(controller.irq_status == abi.IRQ_ERROR and controller.job_count == 0, 'invalid job IRQ/count mismatch')
    else:
        require(controller.phase == abi.Phase.READ_A and controller.current_action is not None, 'valid request not accepted')
    return {'id': row['id'], 'status': 'PASS', 'error_code': row['expected_error'],
            'action_count': row['expected_actions'], 'scope': 'real CSR START validation; not executed GEMM'}


def run_crosschecks(out):
    index = generate(out, check=True)
    records = []
    for name in index['cases']:
        print(f'LIVE {name}', flush=True)
        records.append(check_live_case(out, name))
    for name in ('chunk_cancellation', 'page_edge', 'dirty_1x10x65'):
        print(f'LIVE {name} with deterministic stalls', flush=True)
        records.append(check_live_case(out, name, stalled=True))
    requests = strict_json((Path(out) / 'request_cases.json').read_bytes())
    request_records = [check_request_case(row) for row in requests['cases']]
    return {'status': 'PASS', 'scope': 'actual installed Python models; functional vectors, not VP/RTL',
            'python': sys.version, 'optimization': sys.flags.optimize,
            'installed_sources': source_paths(), 'live_cases': records, 'requests': request_records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vectors', type=Path, default=HERE / 'vectors')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    record = {'status': 'RUNNING', 'optimization': sys.flags.optimize}
    try:
        record = run_crosschecks(args.vectors)
    except Exception as error:
        record.update(status='FAIL', error=str(error))
        raise
    finally:
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_bytes(json_bytes(record))
    print(f'PASS: {len(record["live_cases"])} actual live runs, {len(record["requests"])} CSR request cases')


if __name__ == '__main__':
    main()
