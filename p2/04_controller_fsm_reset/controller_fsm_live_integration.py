"""P2-04 handshake owner bound to the installed P2-01/02/03 models.

No replacement FSM, DMA, arithmetic or memory responder: Controller owns
acceptance, CSRController owns MMIO, TileWave computes, DMASession moves data.
The collector retains P2-02's atomic 32-write cost model, not RTL edge timing.
"""
from dataclasses import dataclass
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
for sibling in ('01_register_abi_interfaces', '02_compute_timing_feeder', '03_axi_dma'):
    sys.path.insert(0, str(HERE.parent / sibling))

from csr_reference import CSRController, Request, Response, Completion as CSRCompletion, OFFSETS, p104 as abi, uint
from stage_interface import describe
from compute_timing_reference import TileWave
from axi_dma_reference import DMASession, Signals, protocol_trace_check
from controller_dma_integration import ImageMemory
import scratchpad_dma_reference as reference
from controller_fsm_reference import Controller, Job, Action, Completion, State

DMA_KINDS = ('READ_A', 'READ_B', 'WRITE_C')


@dataclass(frozen=True)
class LiveEdge:
    response: Response
    accepted: Action | None = None
    completed: Completion | None = None


class ControllerFSMLiveIntegration:
    """Control-edge adapter; no subclass/reimplementation of the connected models.

    All control writes use step()/write(); external direct mutation of csr/fsm
    is outside the contract and is checked before data access where possible.
    dma_faults maps action index to real DMASession injection dictionaries.
    """
    def __init__(self, a, b, *, dma_regions, bases=(0x100000, 0x400000, 0x700000),
                 dma_addr_bits=64, csr_base=0, dma_faults=None, autostart=True):
        if type(autostart) is not bool:
            raise ValueError('autostart must be bool')
        self.csr = CSRController(dma_regions=dma_regions, dma_addr_bits=dma_addr_bits, csr_base=csr_base)
        self.fsm = Controller()
        self.cycles = 0
        self.audit = []
        self.isolation_records = []
        self._owner_snapshot = None
        self._active = None
        self.dma = self.wave = None
        self.a_spm = self.b_spm = self.c_spm = None
        if dma_faults is not None and not isinstance(dma_faults, dict):
            raise ValueError('dma_faults must map action index to real DMA injections')
        self.dma_faults = {} if dma_faults is None else dict(dma_faults)
        self.sessions = []
        self.accepted_actions = []
        self.commands = []
        self.completions = []
        self.chunk_info = []
        self.dma_cycles = self.internal_cycles = 0
        self.prepare_job(a, b, bases=bases)
        if autostart:
            self.write('CONTROL', abi.CTRL_START)

    @property
    def irq(self): return self.csr.irq

    @property
    def output_valid(self):
        return self.fsm.output_valid and self.csr.phase == abi.Phase.DONE and bool(self.csr.irq_status & abi.IRQ_DONE)

    @property
    def modeled_cycles(self): return self.dma_cycles + self.internal_cycles

    def prepare_job(self, a, b, *, bases=(0x100000, 0x400000, 0x700000)):
        if self.fsm.state != State.IDLE or self.csr.phase != abi.Phase.IDLE or self._active is not None:
            raise ValueError('acknowledge/drain before replacing job memory')
        m, n, k = reference.validate_matrix(a, b)
        if len(bases) != 3:
            raise ValueError('three physical bases required')
        self.prepared_cfg = abi.JobConfig(m, n, k, *bases)
        pa, pb = reference.pack_operands(a, b)
        self.shape = reference.shapes(m, n, k)
        self.golden = reference.pack_logical_c(reference.matmul_golden(a, b), m, n, k)
        self.memory = ImageMemory((('A', bases[0], pa), ('B', bases[1], pb),
                                   ('C', bases[2], bytes([0xa5]) * self.shape['c_size'])))
        self.sources = (pa, pb)
        # The existing software programming helper performs real CSR writes.
        abi.program(self.csr, self.prepared_cfg)

    def read(self, name):
        return self.csr.read(OFFSETS[name])

    def write(self, name, value, *, wstrb=15):
        return self.step(request=Request(self.csr.csr_base + OFFSETS[name], True, value, wstrb), ready=False).response

    def _request_fields(self, request):
        # Interface widths only. Register policy/access errors remain CSRController's.
        if request is None:
            return None, None
        if not isinstance(request, Request) or type(request.valid) is not bool:
            raise ValueError('invalid request')
        if not request.valid:
            return None, None
        if (not uint(request.addr, self.csr.csr_addr_bits) or type(request.write) is not bool
                or not uint(request.wdata, 32) or not uint(request.wstrb, 4)):
            raise ValueError('invalid request field widths')
        if not request.write or request.wstrb != 15:
            return None, None
        return request.addr - self.csr.csr_base, request.wdata

    def _bind_start(self):
        cfg = self.csr._accepted_job
        if cfg is None or self.fsm.state != State.IDLE:
            raise RuntimeError('START ownership mismatch')
        self.fsm.start(Job(cfg.m, cfg.n, cfg.k, cfg.a_base, cfg.b_base, cfg.c_base))
        self.cfg = cfg
        self._owner_snapshot = cfg
        self.expected_plan = reference.dma_plan(cfg.m, cfg.n, cfg.k, cfg.a_base, cfg.b_base, cfg.c_base)
        for index, injection in self.dma_faults.items():
            if type(index) is not int or not 0 <= index < len(self.expected_plan) or not isinstance(injection, dict):
                raise ValueError('invalid injection action')
            if self.expected_plan[index].kind not in DMA_KINDS or set(injection) - {'r_error', 'b_error', 'rlast_override'}:
                raise ValueError('invalid injection stage/fields')
        self.sessions, self.accepted_actions, self.commands, self.completions, self.chunk_info = [], [], [], [], []
        self.memory.read_log.clear()
        self.memory.write_log.clear()
        self.dma_cycles = self.internal_cycles = 0
        self._drop_buffers()
        self.audit.append(('START', self.cycles, self.fsm.epoch))

    def _drop_buffers(self):
        self._active = self.dma = self.wave = None
        self.a_spm = self.b_spm = self.c_spm = None

    def _check_action(self, action):
        if self.csr._accepted_job is not self._owner_snapshot:
            raise ValueError('accepted snapshot ownership changed')
        if not isinstance(action, Action) or any(type(x) is not int for x in (action.tile, action.chunk, action.addr, action.size)):
            raise ValueError('invalid offered action')
        index = action.token[1]
        current = self.csr.current_action
        if not 0 <= index < len(self.expected_plan) or current is None:
            raise ValueError('unexpected stage')
        expected = self.expected_plan[index]
        identity = lambda a: (a.kind, a.tile, a.chunk, a.addr, a.size)
        if action.tuple5() != identity(expected) or action.tuple5() != identity(current) or self.csr.action_index != index:
            raise ValueError('five-field stage/index mismatch before data access')
        # Real ABI wire conversion, including zero sentinel and tail fields.
        return describe(abi.Action(*action.tuple5()), self.cfg, self.csr.job_count)

    def _accept(self, action):
        command = self._check_action(action)
        if self._active is not None:
            raise RuntimeError('second stage accepted before completion')
        if action.kind in DMA_KINDS:
            payload = self.c_spm if action.kind == 'WRITE_C' else None
            self.dma = DMASession(action.kind, action.addr, action.size, self.memory, payload=payload,
                                  **self.dma_faults.get(action.token[1], {}))
            self.sessions.append(self.dma)
            if command.clear_acc:
                self.wave = TileWave(command.m_valid, command.n_valid)
                self.internal_cycles += 1
        elif action.kind == 'COMPUTE':
            if self.wave is None or self.a_spm is None or self.b_spm is None:
                raise ValueError('both real operand loads required')
            self.wave.begin_chunk(self.a_spm, self.b_spm, command.k_valid)
        elif action.kind == 'COLLECT':
            if self.wave is None or self.wave.phase != 'CHUNK_DONE' or self.wave.total_k != self.cfg.k:
                raise ValueError('final compute drain required before collect')
        else:
            raise ValueError('unsupported stage')
        self._active = action
        self.accepted_actions.append(action)
        self.commands.append(command)
        self.audit.append(('ACCEPT', self.cycles, action))

    def _tick_engine(self, pins, ce, abort):
        action = self._active
        if action is None:
            return None
        if self.fsm.inflight != action:
            raise ValueError('engine no longer owns current FSM token')
        self._check_action(action)
        if action.kind in DMA_KINDS:
            if abort:
                self.dma.abort()
            self.dma.tick(pins)
            self.dma_cycles += 1
            if not self.dma.complete:
                return None
            if self.dma.protocol_fault:
                try:
                    protocol_trace_check(self.dma.trace)
                except ValueError as error:
                    self.audit.append(('PROTOCOL_REJECT', self.cycles, str(error)))
                else:
                    raise RuntimeError('monitor accepted malformed target trace')
            else:
                protocol_trace_check(self.dma.trace)
            return Completion(action.token, action.kind, self.dma.succeeded, self.dma.quiesced, self.dma.fault or '')
        if action.kind == 'COMPUTE':
            self.wave.step(ce)
            self.internal_cycles += 1
            if self.wave.phase != 'CHUNK_DONE':
                return None
            self.chunk_info.append(self.wave.chunk_info[-1])
            return Completion(action.token, action.kind, True, True)
        # Reuse the actual collector. It batches 32 writes, as in P2-02/03;
        # this control edge is not claimed to be 32 physical SRAM clock edges.
        self.c_spm = self.wave.collect_packed()
        self.internal_cycles += 32
        return Completion(action.token, action.kind, True, True)

    def _fault_projection(self):
        """Map FAULT_HOLD to existing ABI fields; add no new register/state code.

        QUIESCE protects writes/START. ERROR IRQ remains set while hold is live;
        a W1C clear is dominated by the still-latched FSM fault source.
        """
        kind = self.fsm.inflight.kind
        code = abi.ErrorCode.DMA_WRITE_ERROR if kind == 'WRITE_C' else abi.ErrorCode.DMA_READ_ERROR
        self.csr._raise_error(code)
        self.csr.phase = abi.Phase.QUIESCE

    def _sync_event_fields(self):
        self.fsm.irq_enable_done = bool(self.csr.irq_enable & abi.IRQ_DONE)
        self.fsm.irq_enable_error = bool(self.csr.irq_enable & abi.IRQ_ERROR)
        self.fsm.reject = bool(self.csr.reject_status)

    def step(self, *, request=None, ready=True, pins=Signals(), ce=True, completion=None):
        """One control edge; completion is only for stale-callback injection.

        Matching callbacks without a real engine result cannot advance RUN or
        QUIESCE. Matching callbacks in FAULT_HOLD are passed to the real FSM,
        which must retain ownership; they are not isolation evidence.
        """
        if type(ready) is not bool or type(ce) is not bool:
            raise ValueError('ready/CE must be bool')
        if not isinstance(pins, Signals) or any(type(x) is not bool for x in vars(pins).values()):
            raise ValueError('real DMA Signals with boolean fields required')
        offset, value = self._request_fields(request)
        if completion is not None:
            Controller._validate_completion(completion)
            if self.fsm.state != State.FAULT_HOLD and self.fsm.inflight is not None:
                if completion.token == self.fsm.inflight.token and completion.kind == self.fsm.inflight.kind:
                    raise ValueError('unproven callback: completion must originate from the real engine')
        pre_offer = self.fsm.action()
        if pre_offer is not None:
            self._check_action(pre_offer)
        previous_state = self.fsm.state
        previous_snapshot = self.csr._accepted_job
        accepted = None
        reset = offset == OFFSETS['CONTROL'] and value == abi.CTRL_SOFT_RESET
        # Apply reset intent to the already offered/owned stage before its edge.
        if reset:
            self.fsm.soft_reset()
        real_completion = None
        if self._active is not None and self.fsm.state != State.FAULT_HOLD:
            real_completion = self._tick_engine(pins, ce, self.fsm.abort_to_adapter)
        csr_completion = None
        if real_completion is not None and real_completion.quiesced:
            csr_completion = CSRCompletion(real_completion.kind, real_completion.ok)
        # Actual CSR edge handles pre-state START rejection and W1C set priority.
        response = self.csr.cycle(request, completion=csr_completion)
        if real_completion is not None:
            if completion is not None:
                self.fsm.step(completion=completion)  # stale, independent of real result
            self.fsm.step(completion=real_completion)
            self.completions.append(real_completion)
            self.audit.append(('COMPLETE', self.cycles, real_completion))
            if not real_completion.quiesced:
                self._fault_projection()
            else:
                if real_completion.ok and not reset and previous_state != State.QUIESCE:
                    if real_completion.kind == 'READ_A':
                        self.a_spm = bytes(self.dma.stage_data)
                    elif real_completion.kind == 'READ_B':
                        self.b_spm = bytes(self.dma.stage_data)
                    elif real_completion.kind == 'COMPUTE':
                        self.a_spm = self.b_spm = None
                    elif real_completion.kind == 'WRITE_C':
                        self.c_spm = None
                self._active = self.dma = None
                if self.fsm.state in (State.IDLE, State.ERROR):
                    self._drop_buffers()
        else:
            accepted = self.fsm.step(ready=ready and pre_offer is not None, completion=completion)
            if isinstance(accepted, Action):
                self._accept(accepted)
            else:
                accepted = None
        # START was validated by the real CSR model; only then snapshot into FSM.
        if self.csr._accepted_job is not None and self.csr._accepted_job is not previous_snapshot:
            self._bind_start()
        if previous_state == State.DONE and self.csr.phase == abi.Phase.IDLE:
            self.fsm.acknowledge('DONE')
        elif previous_state == State.ERROR and self.csr.phase == abi.Phase.IDLE:
            self.fsm.acknowledge('ERROR')
        if not response.error and offset == OFFSETS['REJECT_STATUS'] and value & abi.REJECT_BUSY_START:
            self.fsm.w1c_reject()
        if self.fsm.state == State.FAULT_HOLD:
            self._fault_projection()
        if self.fsm.state == State.IDLE and self.csr.phase == abi.Phase.IDLE:
            self._owner_snapshot = None
            self._drop_buffers()
        self._sync_event_fields()
        self.cycles += 1
        return LiveEdge(response, accepted if real_completion is None else None, real_completion)

    def isolation_edge(self, pins=None):
        """One platform fabric-clock sample; no software boolean bypass."""
        token = self.fsm.inflight.token if self.fsm.inflight is not None else None
        accepted = self.fsm.isolation_edge(pins)
        if not accepted:
            return False
        self.isolation_records.append((self.cycles, token))
        self._drop_buffers()
        if self.fsm.state == State.IDLE:
            self.csr.hard_reset()
            self._owner_snapshot = None
        else:
            self.csr._raise_error(self.csr.error_code)
        self._sync_event_fields()
        return True

    def verify_result(self):
        if not self.output_valid or self.cfg != self.prepared_cfg:
            raise ValueError('no successful prepared-job output')
        if [a.tuple5() for a in self.accepted_actions] != [(a.kind, a.tile, a.chunk, a.addr, a.size) for a in self.expected_plan]:
            raise ValueError('missing/reordered actual accepted stages')
        if self.memory.image('C') != self.golden or (self.memory.image('A'), self.memory.image('B')) != self.sources:
            raise ValueError('real DDR images differ from independent P1-03 golden')
        if len(self.memory.write_log) != self.shape['output_tiles'] * 32 or len(self.memory.read_log) != self.shape['output_tiles'] * self.shape['k_chunks'] * 128:
            raise ValueError('incorrect actual memory beat count')
        if self.fsm.index != self.csr.action_index or self.csr.action_index != len(self.expected_plan):
            raise ValueError('controller index mismatch')
        return self.memory.image('C')

    def run(self, *, ready_policy=None, pins_policy=None, ce_policy=None, limit=1000000):
        if type(limit) is not int or limit <= 0:
            raise ValueError('limit must be positive integer')
        start = self.cycles
        while self.fsm.state in (State.RUN, State.QUIESCE):
            if self.cycles - start >= limit:
                raise TimeoutError('live integration stalled; ownership retained')
            self.step(ready=ready_policy(self) if ready_policy else True,
                      pins=pins_policy(self) if pins_policy else Signals(),
                      ce=ce_policy(self) if ce_policy else True)
        return self.verify_result()
