"""P2-04 V0 stage-level controller FSM / abort / completion model.

Not AXI RTL, physical reset isolation, a P2-01 register implementation,
or a P2-03 R1 timing model. A token is an INTERNAL adapter-generation
identity, not an AXI ID or a new software ABI field.
"""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

D = 8
K_TILE = 64
MAX_ACTIONS = 65536
UINT64_END = 1 << 64

class State(str, Enum):
    IDLE = 'IDLE'
    RUN = 'RUN'
    QUIESCE = 'QUIESCE'
    DONE = 'DONE'
    ERROR = 'ERROR'
    FAULT_HOLD = 'FAULT_HOLD'


@dataclass(frozen=True)
class Job:
    m: int
    n: int
    k: int
    a_base: int
    b_base: int
    c_base: int

    @property
    def ntiles(self): return ((self.m + 7) // 8) * ((self.n + 7) // 8)

    @property
    def q(self): return (self.k + 63) // 64

    @property
    def action_count(self): return self.ntiles * (3 * self.q + 2)

    def validate(self):
        for name in ('m', 'n', 'k', 'a_base', 'b_base', 'c_base'):
            x = getattr(self, name)
            if type(x) is not int:
                raise ValueError(f'{name} must be integer, not bool/float')
        if not (1 <= self.m <= 1024 and 1 <= self.n <= 256 and 1 <= self.k <= 4096):
            raise ValueError('BAD_DIM')
        if self.action_count > MAX_ACTIONS:
            raise ValueError('ACTION_LIMIT')
        sz_a = self.ntiles * self.q * 512
        sz_b = sz_a
        sz_c = self.ntiles * 256
        spans = []
        for base, size in ((self.a_base, sz_a), (self.b_base, sz_b), (self.c_base, sz_c)):
            if base < 0 or base % 8: raise ValueError('BAD_ALIGN')
            if base + size > UINT64_END: raise ValueError('ADDRESS_OVERFLOW')
            spans.append((base, base+size))
        for i in range(3):
            for j in range(i+1, 3):
                if max(spans[i][0], spans[j][0]) < min(spans[i][1], spans[j][1]):
                    raise ValueError('ADDRESS_OVERLAP')
        return self


@dataclass(frozen=True)
class Action:
    kind: str
    tile: int
    chunk: int
    addr: int
    size: int
    token: tuple[int, int]

    def tuple5(self):
        return self.kind, self.tile, self.chunk, self.addr, self.size


@dataclass(frozen=True)
class Completion:
    token: tuple[int, int]
    kind: str
    ok: bool
    quiesced: bool
    fault: str = ''


@dataclass(frozen=True)
class IsolationPins:
    """One explicit fabric-clock sample, not a software permission boolean."""
    owner_token: tuple[int, int]
    isolate_req: bool
    fabric_isolated: bool
    old_responses_blocked: bool
    domain_reset_done: bool
    read_pending: int
    write_pending: int


class Controller:
    """One active job, one active stage, on-demand stage generation.

    STEP semantics: every step represents one abstract controller clock.
    A pending stage with ready=False is held unchanged. With ready=True it
    handshakes and remains in-flight until a matching Completion arrives.
    Completion implies stage-level work ended; WRITE_C ok must only arrive
    after successful final AXI BRESP (the DMA adapter's responsibility).
    """
    def __init__(self):
        self.epoch = 0
        self.state = State.IDLE
        self.job = None
        self.index = 0
        self.inflight = None
        self.pending_abort_offer = None
        self.done_pending = False
        self.error_pending = False
        self.irq_enable_done = False
        self.irq_enable_error = False
        self.reject = False
        self.error = ''
        self.stale_count = 0
        self.completed_actions = []
        self.abort_reason = ''

    @property
    def irq(self):
        return (self.done_pending and self.irq_enable_done) or (self.error_pending and self.irq_enable_error)

    @property
    def busy(self): return self.state in (State.RUN, State.QUIESCE, State.FAULT_HOLD)

    @property
    def output_valid(self): return self.state == State.DONE and self.done_pending

    @property
    def abort_to_adapter(self): return self.state in (State.QUIESCE, State.FAULT_HOLD)

    @property
    def stage_valid(self):
        return self.inflight is None and (
            self.state == State.RUN or
            (self.state == State.QUIESCE and self.pending_abort_offer is not None)
        )

    def action(self):
        if not self.stage_valid: return None
        if self.state == State.QUIESCE:
            # SOFT_RESET must not withdraw a previously offered stalled VALID.
            return self.pending_abort_offer
        if self.job is None: raise RuntimeError('missing job')
        q = self.job.q
        tile, intra = divmod(self.index, 3*q + 2)
        if intra < 3*q:
            ch, op = divmod(intra, 3)
            kind = ('READ_A','READ_B','COMPUTE')[op]
            off = (tile*q+ch)*512
            addr = (self.job.a_base + off) if op == 0 else (self.job.b_base + off) if op == 1 else -1
            size = 512 if op < 2 else 0
        else:
            ch = -1
            kind = 'COLLECT' if intra == 3*q else 'WRITE_C'
            addr = -1 if kind == 'COLLECT' else self.job.c_base + tile*256
            size = 256
        return Action(kind, tile, ch, addr, size, (self.epoch, self.index))

    def start(self, job: Job) -> bool:
        if not isinstance(job, Job): raise ValueError('expected Job')
        if self.state != State.IDLE:
            self.reject = True
            return False
        job.validate()  # An ABI adapter must map these rejects to P2-01 error codes
        self.epoch += 1
        self.job = job
        self.index = 0
        self.inflight = None
        self.pending_abort_offer = None
        self.completed_actions = []
        self.error = ''
        # COMMAND_REJECT is sticky: START/terminal acknowledge do not clear it.
        self.done_pending = False
        self.error_pending = False
        self.state = State.RUN
        return True

    def _clear_job_for_idle(self):
        """Common state cleanup; does not touch sticky reject or IRQ mask."""
        self.epoch += 1  # invalidate all prior stage tokens
        self.state = State.IDLE
        self.job = None
        self.index = 0
        self.inflight = None
        self.pending_abort_offer = None
        self.error = ''
        self.done_pending = False
        self.error_pending = False
        self.abort_reason = ''
        self.completed_actions = []

    def _idle_reset(self):
        """P2-01 soft reset: clear config/status, IRQ enables and rejection."""
        self._clear_job_for_idle()
        self.irq_enable_done = False
        self.irq_enable_error = False
        self.reject = False

    def soft_reset(self):
        if self.state in (State.IDLE, State.DONE, State.ERROR):
            if self.inflight is not None:
                raise RuntimeError('terminal state still has inflight')
            self._idle_reset()
        elif self.state == State.RUN:
            self.abort_reason = 'SOFT_RESET'
            if self.inflight is None:
                # Offered VALID is already visible externally even without READY.
                # Snapshot once; retain unchanged through READY/VALID handshake.
                self.pending_abort_offer = self.action()
            self.state = State.QUIESCE
        elif self.state in (State.QUIESCE, State.FAULT_HOLD):
            self.abort_reason = 'SOFT_RESET'
            # FAULT_HOLD remains locked until explicit verified isolation.
        else:
            raise RuntimeError('unexpected state')

    @staticmethod
    def _validate_completion(c: Completion):
        if not isinstance(c, Completion):
            raise ValueError('completion must be Completion')
        if (type(c.token) is not tuple or len(c.token) != 2 or
                any(type(x) is not int for x in c.token) or
                type(c.kind) is not str or type(c.ok) is not bool or
                type(c.quiesced) is not bool or type(c.fault) is not str):
            raise ValueError('invalid completion fields')

    def step(self, ready: bool = False, completion: Completion | None = None):
        """One clock edge. Offered handshake and stale callback are independent.

        Handshake eligibility is sampled BEFORE completion handling. A completion
        received on the same edge as an initially unaccepted stage cannot
        consume that newly accepted stage (it had no pre-edge ownership).
        """
        if type(ready) is not bool:
            raise ValueError('ready must be bool')
        if completion is not None:
            self._validate_completion(completion)  # no state mutation on bad fields
        pending = self.action() if self.stage_valid else None
        pre_edge_inflight = self.inflight
        result = None
        if completion is not None:
            if pre_edge_inflight is None:
                self.stale_count += 1
                result = False
            else:
                result = self._complete(completion)
        # Even a stale callback must never swallow a valid && ready edge.
        # Use the pre-edge offer; do not issue a second stage after completion.
        if pending is not None and ready:
            if self.inflight is not None:
                raise RuntimeError('double accept')
            self.inflight = pending
            self.pending_abort_offer = None
            return pending
        return result

    def _complete(self, c: Completion):
        if (self.inflight is None or c.token != self.inflight.token
                or c.kind != self.inflight.kind):
            self.stale_count += 1
            return False
        if self.state == State.FAULT_HOLD:
            # No ordinary callback (even quiesced=True) can prove that an
            # earlier protocol fault has been isolated. Preserve ownership.
            return False
        if not c.quiesced:
            self.error = c.fault or 'UNPROVEN_DRAIN'
            self.state = State.FAULT_HOLD
            self.error_pending = True
            return True
        if self.state == State.QUIESCE:
            self._idle_reset()       # acceptance + safely completed/drained work
            return True
        if self.state != State.RUN:
            raise RuntimeError('active completion outside RUN')
        self.inflight = None
        if not c.ok:
            self.error = c.fault or 'STAGE_ERROR'
            self.state = State.ERROR
            self.error_pending = True
            return True
        self.completed_actions.append(self.index)
        self.index += 1
        if self.index == self.job.action_count:
            if c.kind != 'WRITE_C':
                raise RuntimeError('DONE without final WRITE_C')
            self.state = State.DONE
            self.done_pending = True
        return True

    def acknowledge(self, event: str):
        """Represent P2-01 terminal W1C, NOT SOFT_RESET.

        IRQ enable and COMMAND_REJECT survive DONE/ERROR acknowledge.
        """
        if event == 'DONE' and self.state == State.DONE and self.done_pending:
            self._clear_job_for_idle()
            return True
        if event == 'ERROR' and self.state == State.ERROR and self.error_pending:
            self._clear_job_for_idle()
            return True
        return False

    def w1c_reject(self):
        """Explicit reject-status W1C event; adapter supplies ABI register mapping."""
        previous = self.reject
        self.reject = False
        return previous

    def isolation_edge(self, pins=None):
        """Sample the platform isolation protocol; require two qualified edges.

        Real hardware must produce the fabric/reset/suppression acknowledgements.
        This event model checks their ordering and retained-owner epoch only.
        """
        if pins is None:
            self._isolation_sample=None
            return False
        if not isinstance(pins,IsolationPins) or any(type(getattr(pins,key)) is not bool for key in
             ('isolate_req','fabric_isolated','old_responses_blocked','domain_reset_done')) or any(
             type(getattr(pins,key)) is not int or getattr(pins,key)<0 for key in ('read_pending','write_pending')):
            raise ValueError('typed fabric isolation pin sample required')
        safe=(self.state==State.FAULT_HOLD and self.inflight is not None and pins.owner_token==self.inflight.token
              and pins.isolate_req and pins.fabric_isolated and pins.old_responses_blocked
              and pins.domain_reset_done)
        if not safe:
            self._isolation_sample=None
            return False
        if getattr(self,'_isolation_sample',None)!=pins:
            self._isolation_sample=pins
            return False
        self._isolation_sample=None
        self.inflight = None
        if self.abort_reason == 'SOFT_RESET':
            self._idle_reset()
        else:
            self.state = State.ERROR
        return True
