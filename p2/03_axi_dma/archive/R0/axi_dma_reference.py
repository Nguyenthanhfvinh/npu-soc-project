"""NPU V0 P2-03 AXI4 behavioral, cycle-stepped DMA reference.

This is NOT RTL and does not directly connect to the user's P2-01 ABI.
One burst in flight, full-width aligned transfers, single active stage.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Optional

BEAT_BYTES = 8
MAX_BEATS = 16
PAGE_BYTES = 4096
OKAY, SLVERR, DECERR = "OKAY", "SLVERR", "DECERR"

@dataclass(frozen=True)
class Burst:
    addr: int
    beats: int
    @property
    def bytes(self): return self.beats * BEAT_BYTES
    @property
    def axi_len(self): return self.beats - 1
    @property
    def axi_size(self): return 3

def _integer(v, name):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"{name} must be int")

def legalize(addr: int, length: int) -> list[Burst]:
    _integer(addr, "addr"); _integer(length, "length")
    if addr < 0 or addr >= 1 << 64 or addr % BEAT_BYTES:
        raise ValueError("addr must be 8-byte aligned unsigned 64-bit")
    if length <= 0 or length % BEAT_BYTES or addr + length > (1 << 64):
        raise ValueError("length must be positive beat-aligned and fit address range")
    out = []
    rem = length
    at = addr
    while rem:
        page_beats = (PAGE_BYTES - at % PAGE_BYTES) // BEAT_BYTES
        n = min(rem // BEAT_BYTES, MAX_BEATS, page_beats)
        assert n > 0  # internal invariant, NOT input validation
        out.append(Burst(at, n))
        at += n * BEAT_BYTES; rem -= n * BEAT_BYTES
    return out

class ByteMemory:
    def __init__(self):
        self.regions: list[tuple[int, bytearray, bool]] = []
    def add(self, base: int, data: bytes, writable: bool = True):
        _integer(base, "base")
        if base < 0 or base + len(data) > 1 << 64 or not data:
            raise ValueError("invalid memory region")
        for a,b,_ in self.regions:
            if base < a + len(b) and a < base + len(data):
                raise ValueError("overlapping memory regions")
        self.regions.append((base, bytearray(data), writable))
    def _locate(self, addr, n, write=False):
        for base, data, writable in self.regions:
            if addr >= base and addr + n <= base + len(data):
                if write and not writable: raise ValueError("read only region")
                return data, addr - base
        raise ValueError("unmapped DDR access")
    def read(self, addr, n):
        data, off = self._locate(addr, n)
        return bytes(data[off:off+n])
    def write(self, addr, payload):
        data, off = self._locate(addr, len(payload), write=True)
        data[off:off+len(payload)] = payload

@dataclass(frozen=True)
class Signals:
    # Ready/availability are external testbench controls.
    ar_ready: bool = True
    r_offer: bool = True
    r_ready: bool = True
    aw_ready: bool = True
    w_ready: bool = True
    b_offer: bool = True
    b_ready: bool = True

class DMASession:
    """One READ_A, READ_B, or WRITE_C stage, with up to one burst outstanding.

    AXI source returns R data held stable once RVALID asserted. Writes commit on
    WVALID && WREADY even if BRESP later fails; caller must invalidate partial C.
    Soft abort drains any offered or accepted burst and prevents future bursts.
    """
    def __init__(self, kind: str, addr: int, size: int, memory: ByteMemory,
                 payload: Optional[bytes] = None, r_error: Optional[dict] = None,
                 b_error: Optional[dict] = None, rlast_override: Optional[dict] = None):
        if kind not in ("READ_A", "READ_B", "WRITE_C"):
            raise ValueError("unknown DMA stage")
        self.kind = kind
        self.is_write = kind == "WRITE_C"
        self.bursts = legalize(addr, size)
        if self.is_write:
            if not isinstance(payload, bytes) or len(payload) != size:
                raise ValueError("WRITE_C needs exactly size bytes")
        elif payload is not None:
            raise ValueError("READ stages must not carry payload")
        self.memory, self.payload = memory, payload
        self.r_error, self.b_error = r_error or {}, b_error or {}
        self.rlast_override = rlast_override or {}
        self.state = "AW" if self.is_write else "AR"
        self.burst_i = 0
        self.beat_i = 0
        self.stage_data = bytearray()
        self.trace: list[dict] = []
        self.cycles = 0
        self.bytes_accepted = 0
        self.fault = None
        self.abort_requested = False
        self.r_hold = None
        self.b_hold = None
        self.complete = False
        self.succeeded = False
        self.events = []
    @property
    def current(self): return self.bursts[self.burst_i]
    def abort(self):
        if not self.complete:
            self.abort_requested = True
    def _fault(self, code):
        if self.fault is None: self.fault = code
    def _end_burst(self):
        if self.fault or self.abort_requested or self.burst_i == len(self.bursts) - 1:
            self.state = "FINISHED"
            self.complete = True
            self.succeeded = not self.fault and not self.abort_requested
            if not self.succeeded: self.stage_data.clear()
            return
        self.burst_i += 1; self.beat_i = 0
        self.state = "AW" if self.is_write else "AR"
    def tick(self, pins: Signals = Signals()):
        if self.complete: raise ValueError("stage already complete")
        if not isinstance(pins, Signals): raise ValueError("expected Signals")
        b = self.current
        channel = self.state
        valid = True
        ready = False
        field = None
        if channel == "AR":
            ready = pins.ar_ready
            field = (b.addr, b.axi_len, b.axi_size, "INCR")
            if ready:
                self.state = "R"; self.beat_i = 0
                self.events.append(("AR", b.addr, b.beats))
        elif channel == "R":
            # Slave must hold RVALID/RDATA/RLAST until RREADY.
            if self.r_hold is None and pins.r_offer:
                beat_address = b.addr + self.beat_i * BEAT_BYTES
                try:
                    word = self.memory.read(beat_address, BEAT_BYTES)
                    resp = self.r_error.get((self.burst_i, self.beat_i), OKAY)
                except ValueError:
                    word, resp = bytes(BEAT_BYTES), DECERR
                expected_last = self.beat_i == b.beats-1
                last = self.rlast_override.get((self.burst_i, self.beat_i), expected_last)
                self.r_hold = (word, resp, last)
            valid = self.r_hold is not None
            ready = pins.r_ready
            field = self.r_hold
            if valid and ready:
                word, resp, last = self.r_hold
                if last != (self.beat_i == b.beats-1): self._fault("BAD_RLAST")
                if resp != OKAY: self._fault("RRESP_" + resp)
                self.stage_data.extend(word)
                self.bytes_accepted += BEAT_BYTES
                self.events.append(("R", b.addr + self.beat_i * BEAT_BYTES, resp, last))
                self.beat_i += 1
                self.r_hold = None
                if self.beat_i == b.beats: self._end_burst()
        elif channel == "AW":
            ready = pins.aw_ready
            field = (b.addr, b.axi_len, b.axi_size, "INCR")
            if ready:
                self.state = "W"; self.beat_i = 0
                self.events.append(("AW", b.addr, b.beats))
        elif channel == "W":
            start = (b.addr - self.bursts[0].addr) + self.beat_i * BEAT_BYTES
            word = self.payload[start:start+BEAT_BYTES]
            field = (word, 0xFF, self.beat_i == b.beats-1)
            ready = pins.w_ready
            if ready:
                try:
                    self.memory.write(b.addr + self.beat_i * BEAT_BYTES, word)
                except ValueError: self._fault("WRITE_ADDRESS")
                self.events.append(("W", b.addr + self.beat_i*BEAT_BYTES, field[2]))
                self.beat_i += 1; self.bytes_accepted += BEAT_BYTES
                if self.beat_i == b.beats: self.state = "B"
        elif channel == "B":
            if self.b_hold is None and pins.b_offer:
                self.b_hold = self.b_error.get(self.burst_i, OKAY)
            valid = self.b_hold is not None
            ready = pins.b_ready
            field = self.b_hold
            if valid and ready:
                if self.b_hold != OKAY: self._fault("BRESP_" + self.b_hold)
                self.events.append(("B", b.addr, self.b_hold))
                self.b_hold = None
                self._end_burst()
        else: raise RuntimeError("invalid FSM state")
        self.trace.append({"cycle":self.cycles,"channel":channel,"valid":valid,
                           "ready":ready,"payload":field,"handshake":valid and ready,
                           "burst":self.burst_i if not self.complete else None})
        self.cycles += 1
        return self.complete
    def run(self, policy: Optional[Callable[[int], Signals]] = None,
            limit: int = 100000, abort_cycle: Optional[int] = None):
        if isinstance(limit, bool) or not isinstance(limit,int) or limit < 1:
            raise ValueError("invalid cycle limit")
        while not self.complete:
            if self.cycles >= limit: raise TimeoutError("AXI stage did not complete; bus may be stuck")
            if abort_cycle is not None and self.cycles == abort_cycle: self.abort()
            self.tick(policy(self.cycles) if policy else Signals())
        return bytes(self.stage_data) if self.succeeded and not self.is_write else None

def periodic_stalls(t: int) -> Signals:
    return Signals(ar_ready=t%5!=0, r_offer=t%4!=0, r_ready=t%3!=0,
                   aw_ready=t%5!=1, w_ready=t%4!=1, b_offer=t%3!=1, b_ready=t%4!=2)

def protocol_trace_check(trace):
    """Limited independent AXI handshake, beat-count, LAST and held-payload checker.

    Checks one-in-flight INCR stages. This is NOT a full VIP or RTL proof.
    """
    previous = None
    rd_left = None
    wr_left = None
    for event in trace:
        if previous and previous["valid"] and not previous["ready"]:
            if (event["channel"],event["valid"],event["payload"]) != (previous["channel"],True,previous["payload"]):
                raise ValueError("VALID/payload changed under backpressure")
        if event["valid"] and event["ready"]:
            ch, p = event["channel"], event["payload"]
            if ch == "AR":
                if rd_left is not None or wr_left is not None:
                    raise ValueError("too many outstanding requests")
                if p[2] != 3 or p[3] != "INCR" or p[0] % 8:
                    raise ValueError("bad AR shape")
                rd_left = p[1] + 1
            elif ch == "R":
                if rd_left is None or rd_left <= 0:
                    raise ValueError("unsolicited R")
                if len(p[0]) != 8 or p[2] != (rd_left == 1):
                    raise ValueError("bad RLAST or beat width")
                rd_left -= 1
                if rd_left == 0: rd_left = None
            elif ch == "AW":
                if rd_left is not None or wr_left is not None:
                    raise ValueError("too many outstanding requests")
                if p[2] != 3 or p[3] != "INCR" or p[0] % 8:
                    raise ValueError("bad AW shape")
                wr_left = p[1] + 1
            elif ch == "W":
                if wr_left is None or wr_left <= 0:
                    raise ValueError("unsolicited W")
                if len(p[0]) != 8 or p[1] != 0xFF or p[2] != (wr_left == 1):
                    raise ValueError("bad WLAST or WSTRB")
                wr_left -= 1
            elif ch == "B":
                if wr_left != 0:
                    raise ValueError("premature B")
                wr_left = None
        previous = event
    return True

@dataclass(frozen=True)
class StageAction:
    kind: str
    tile: int
    chunk: int
    addr: int
    size: int


def execute_checked_stage(actual: StageAction, expected: StageAction, memory: ByteMemory,
                          payload: Optional[bytes] = None, policy=None, **faults):
    """Adapter seam for P2-01 current_action (five-field contract).

    Adapter must be connected to the installed P2-01 ABI externally. Complete
    tuple checked BEFORE any DDR access; returns (session, read_data or None).
    """
    if not isinstance(actual, StageAction) or not isinstance(expected, StageAction):
        raise ValueError("expected StageAction")
    if actual != expected:
        raise ValueError("DMA action mismatch (kind,tile,chunk,addr,size)")
    session = DMASession(actual.kind, actual.addr, actual.size, memory,
                         payload=payload, **faults)
    result = session.run(policy)
    return session, result
