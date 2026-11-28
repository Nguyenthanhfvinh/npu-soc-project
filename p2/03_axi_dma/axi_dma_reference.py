"""P2-03 R1: one-burst AXI behavioral DMA, independent AW/W channels.

All five channels are recorded every clock. This is not RTL or AXI VIP.
The installed CSR/compute binding is in controller_dma_integration.py.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import groupby

BEAT_BYTES, MAX_BEATS, PAGE_BYTES = 8, 16, 4096
OKAY, SLVERR, DECERR = 'OKAY', 'SLVERR', 'DECERR'
RESPONSES = (OKAY, SLVERR, DECERR)
CHANNELS = ('AR', 'R', 'AW', 'W', 'B')


def _integer(value, name):
    if type(value) is not int:
        raise ValueError(f'{name} must be a built-in int')


def _range(addr, size):
    _integer(addr, 'address')
    _integer(size, 'size')
    if addr < 0 or size <= 0 or addr + size > 1 << 64:
        raise ValueError('positive access must fit uint64 address space')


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


def legalize(addr, length):
    _range(addr, length)
    if addr % BEAT_BYTES or length % BEAT_BYTES:
        raise ValueError('address/length must be 8-byte aligned')
    out = []
    while length:
        beats = min(length // 8, MAX_BEATS, (PAGE_BYTES - addr % PAGE_BYTES) // 8)
        out.append(Burst(addr, beats))
        addr += beats * 8
        length -= beats * 8
    return out


class ByteMemory:
    def __init__(self):
        self.regions = []
        self.read_log, self.write_log = [], []

    def add(self, base, data, writable=True):
        if not isinstance(data, (bytes, bytearray)) or type(writable) is not bool:
            raise ValueError('memory requires bytes/bytearray and boolean permission')
        _range(base, len(data))
        for start, previous, _ in self.regions:
            if base < start + len(previous) and start < base + len(data):
                raise ValueError('overlapping memory regions')
        self.regions.append((base, bytearray(data), writable))

    def _locate(self, addr, size, write=False):
        _range(addr, size)
        for base, data, writable in self.regions:
            if base <= addr and addr + size <= base + len(data):
                if write and not writable:
                    raise ValueError('read only region')
                return data, addr - base
        raise ValueError('unmapped DDR access')

    def read(self, addr, size):
        data, offset = self._locate(addr, size)
        self.read_log.append((addr, size))
        return bytes(data[offset:offset+size])

    def write(self, addr, payload):
        if not isinstance(payload, (bytes, bytearray)):
            raise ValueError('write payload must be bytes/bytearray')
        data, offset = self._locate(addr, len(payload), write=True)
        data[offset:offset+len(payload)] = payload
        self.write_log.append((addr, bytes(payload)))


@dataclass(frozen=True)
class Signals:
    ar_ready: bool = True
    r_offer: bool = True
    r_ready: bool = True
    aw_ready: bool = True
    w_ready: bool = True
    b_offer: bool = True
    b_ready: bool = True


class DMASession:
    """Generic aligned transport; fixed 512/256 stage sizes are checked by adapter.

    AWVALID and WVALID never wait for AWREADY/WREADY. Accepted W data before
    AW is buffered by this modeled target, then committed once AW is accepted.
    B is offered on a later edge, after BOTH address and final W handshake.
    Abort drains this offered burst, then stops. No write rollback is implied.
    """
    def __init__(self, kind, addr, size, memory, payload=None,
                 r_error=None, b_error=None, rlast_override=None):
        if kind not in ('READ_A', 'READ_B', 'WRITE_C') or not isinstance(memory, ByteMemory):
            raise ValueError('invalid DMA kind or memory')
        self.kind, self.memory = kind, memory
        self.is_write = kind == 'WRITE_C'
        self.bursts = legalize(addr, size)
        if self.is_write:
            if type(payload) is not bytes or len(payload) != size:
                raise ValueError('WRITE_C needs exactly size bytes')
        elif payload is not None:
            raise ValueError('READ stages must not carry payload')
        self.payload = payload
        self.r_error = self._injections(r_error, 'RRESP')
        self.b_error = self._injections(b_error, 'BRESP')
        self.rlast_override = self._injections(rlast_override, 'RLAST')
        self.burst_i = self.beat_i = self.cycles = self.bytes_accepted = 0
        self.trace, self.events = [], []
        self.stage_data = bytearray()
        self.fault = None
        self.protocol_fault = False
        self.abort_requested = self.complete = self.succeeded = False
        self.r_hold = self.b_hold = None
        self._new_burst()

    def _injections(self, mapping, kind):
        if mapping is None:
            return {}
        if not isinstance(mapping, dict):
            raise ValueError('injections must be dict')
        for key, value in mapping.items():
            if kind == 'BRESP':
                indices = (key,)
            elif not isinstance(key, tuple) or len(key) != 2:
                raise ValueError('read injection key must be (burst, beat)')
            else:
                indices = key
            if any(type(i) is not int or i < 0 for i in indices) or indices[0] >= len(self.bursts):
                raise ValueError('bad injection burst')
            if kind != 'BRESP' and indices[1] >= self.bursts[indices[0]].beats:
                raise ValueError('bad injection beat')
            if (kind == 'RLAST' and type(value) is not bool) or (kind != 'RLAST' and value not in RESPONSES):
                raise ValueError('bad injection value')
        return dict(mapping)

    def _new_burst(self):
        self.state = 'WRITE' if self.is_write else 'AR'
        self.beat_i = 0
        self.aw_accepted = False
        self.pending_writes = []

    @property
    def current(self): return self.bursts[self.burst_i]

    @property
    def quiesced(self):
        # A malformed responder cannot be proven drained from beat count alone.
        return self.complete and not self.protocol_fault

    def outputs(self):
        """Pre-edge manager sources; usable by a READY-dependent target policy."""
        result = {ch: {'valid': False, 'payload': None} for ch in ('AR','AW','W')}
        if self.complete:
            return result
        burst = self.current
        address = (burst.addr, burst.axi_len, burst.axi_size, 'INCR')
        if self.state == 'AR':
            result['AR'] = {'valid': True, 'payload': address}
        elif self.state == 'WRITE':
            result['AW'] = {'valid': not self.aw_accepted, 'payload': address if not self.aw_accepted else None}
            if self.beat_i < burst.beats:
                offset = burst.addr - self.bursts[0].addr + self.beat_i * 8
                result['W'] = {'valid': True, 'payload': (self.payload[offset:offset+8], 0xff, self.beat_i == burst.beats-1)}
        return result

    def abort(self):
        if not self.complete:
            self.abort_requested = True

    def _fault(self, code):
        if self.fault is None:
            self.fault = code

    def _end_burst(self):
        if self.fault or self.abort_requested or self.burst_i == len(self.bursts)-1:
            self.state, self.complete = 'FINISHED', True
            self.succeeded = not self.fault and not self.abort_requested
            if not self.succeeded:
                self.stage_data.clear()
        else:
            self.burst_i += 1
            self._new_burst()

    def tick(self, pins=Signals()):
        if self.complete:
            raise ValueError('stage already complete')
        if not isinstance(pins, Signals) or any(type(v) is not bool for v in vars(pins).values()):
            raise ValueError('Signals fields must be bool')
        burst, index, state = self.current, self.burst_i, self.state
        sources = self.outputs()
        if state == 'R' and self.r_hold is None and pins.r_offer:
            try:
                word = self.memory.read(burst.addr + self.beat_i*8, 8)
                resp = self.r_error.get((index,self.beat_i),OKAY)
            except ValueError:
                word, resp = bytes(8), DECERR
            self.r_hold = (word, resp, self.rlast_override.get((index,self.beat_i),self.beat_i == burst.beats-1))
        if state == 'B' and self.b_hold is None and pins.b_offer:
            self.b_hold = self.b_error.get(index,OKAY)
        sources['R'] = {'valid': state == 'R' and self.r_hold is not None, 'payload': self.r_hold if state == 'R' else None}
        sources['B'] = {'valid': state == 'B' and self.b_hold is not None, 'payload': self.b_hold if state == 'B' else None}
        readiness = {'AR':pins.ar_ready,'R':pins.r_ready,'AW':pins.aw_ready,'W':pins.w_ready,'B':pins.b_ready}
        edges = {}
        for ch in CHANNELS:
            valid, value = sources[ch]['valid'], sources[ch]['payload']
            edges[ch] = valid and readiness[ch]
            self.trace.append({'cycle':self.cycles,'channel':ch,'valid':valid,'ready':readiness[ch],
                               'payload':value,'handshake':edges[ch],'burst':index})
        if edges['AR']:
            self.events.append(('AR',burst.addr,burst.beats))
            self.state = 'R'
        if edges['R']:
            word, resp, last = self.r_hold
            if last != (self.beat_i == burst.beats-1):
                self.protocol_fault = True
                self._fault('BAD_RLAST')
            if resp != OKAY:
                self._fault('RRESP_'+resp)
            self.stage_data.extend(word)
            self.bytes_accepted += 8
            self.events.append(('R',burst.addr+self.beat_i*8,resp,last))
            self.beat_i += 1
            self.r_hold = None
            if self.beat_i == burst.beats:
                self._end_burst()
        if state == 'WRITE':
            if edges['AW']:
                self.aw_accepted = True
                self.events.append(('AW',burst.addr,burst.beats))
            if edges['W']:
                word, _, last = sources['W']['payload']
                self.pending_writes.append((burst.addr+self.beat_i*8,word))
                self.events.append(('W',burst.addr+self.beat_i*8,last))
                self.beat_i += 1
                self.bytes_accepted += 8
            if self.aw_accepted:
                for addr, word in self.pending_writes:
                    try:
                        self.memory.write(addr,word)
                    except ValueError:
                        self._fault('WRITE_ADDRESS')
                self.pending_writes.clear()
            if self.aw_accepted and self.beat_i == burst.beats:
                self.state = 'B'
        if edges['B']:
            if self.b_hold != OKAY:
                self._fault('BRESP_'+self.b_hold)
            self.events.append(('B',burst.addr,self.b_hold))
            self.b_hold = None
            self._end_burst()
        self.cycles += 1
        return self.complete

    def run(self, policy=None, limit=100000, abort_cycle=None):
        _integer(limit,'limit')
        if limit < 1 or (policy is not None and not callable(policy)):
            raise ValueError('invalid limit/policy')
        if abort_cycle is not None:
            _integer(abort_cycle,'abort_cycle')
            if abort_cycle < 0:
                raise ValueError('abort_cycle must be nonnegative')
        while not self.complete:
            if self.cycles >= limit:
                raise TimeoutError('AXI stage did not complete; no forced bus reset')
            if self.cycles == abort_cycle:
                self.abort()
            self.tick(policy(self.cycles) if policy is not None else Signals())
        return bytes(self.stage_data) if self.succeeded and not self.is_write else None


def periodic_stalls(t):
    return Signals(ar_ready=t%5!=0,r_offer=t%4!=0,r_ready=t%3!=0,
                   aw_ready=t%5!=1,w_ready=t%4!=1,b_offer=t%3!=1,b_ready=t%4!=2)


def _address(payload):
    if not isinstance(payload,tuple) or len(payload) != 4:
        raise ValueError('bad address payload')
    addr, length, size, burst = payload
    _integer(length,'AxLEN')
    _integer(size,'AxSIZE')
    if not 0 <= length < MAX_BEATS or size != 3 or burst != 'INCR':
        raise ValueError('bad burst length/shape')
    _range(addr,(length+1)*8)
    if addr%8 or addr//4096 != (addr+(length+1)*8-1)//4096:
        raise ValueError('unaligned address or 4KiB crossing')
    return length+1


def protocol_trace_check(trace, *, require_complete=True):
    """Independent per-channel hold/geometry/ordering checker; full trace by default.

    Supports AW and W in either order, including concurrent handshakes. Missing
    channels in sparse input are inactive. Prefix mode explicitly permits live
    outstanding requests at the end, but never forgives a protocol violation.
    """
    if type(require_complete) is not bool or not isinstance(trace,(list,tuple)) or not trace:
        raise ValueError('nonempty trace and boolean completion mode required')
    if any(not isinstance(event,dict) for event in trace):
        raise ValueError('trace rows must be dictionaries')
    held, rd_left, write = {}, None, None
    previous_cycle = -1
    for cycle, rows in groupby(trace,key=lambda e:e.get('cycle')):
        _integer(cycle,'cycle')
        if cycle <= previous_cycle:
            raise ValueError('cycles must be ordered')
        if held and previous_cycle >= 0 and cycle != previous_cycle+1:
            raise ValueError('trace gap under backpressure')
        previous_cycle = cycle
        channels = {}
        for event in rows:
            ch = event.get('channel')
            if ch not in CHANNELS or ch in channels:
                raise ValueError('unknown or repeated channel in cycle')
            valid, ready = event.get('valid'), event.get('ready')
            if type(valid) is not bool or type(ready) is not bool:
                raise ValueError('VALID/READY must be bool')
            if 'handshake' in event and (type(event['handshake']) is not bool or event['handshake'] != (valid and ready)):
                raise ValueError('inconsistent handshake metadata')
            channels[ch] = event
        for ch, payload in held.items():
            e = channels.get(ch,{})
            if not e.get('valid') or e.get('payload') != payload:
                raise ValueError('VALID/payload changed under backpressure')
        held = {ch:e['payload'] for ch,e in channels.items() if e['valid'] and not e['ready']}
        active = {ch:e['payload'] for ch,e in channels.items() if e['valid']}
        accepted = {ch:payload for ch,payload in active.items() if channels[ch]['ready']}
        if 'AR' in active and ('AW' in active or 'W' in active):
            raise ValueError('read/write overlap')
        for ch,payload in active.items():
            if ch in ('AR','AW'):
                _address(payload)
            elif ch == 'W':
                if not isinstance(payload,tuple) or len(payload)!=3 or type(payload[0]) is not bytes or len(payload[0])!=8 or type(payload[1]) is not int or payload[1]!=0xff or type(payload[2]) is not bool:
                    raise ValueError('bad WLAST or WSTRB/width')
            elif ch == 'R':
                if rd_left is None:
                    raise ValueError('unsolicited R')
                if not isinstance(payload,tuple) or len(payload)!=3 or type(payload[0]) is not bytes or len(payload[0])!=8 or payload[1] not in RESPONSES or type(payload[2]) is not bool or payload[2]!=(rd_left==1):
                    raise ValueError('bad RLAST/response/width')
            elif ch == 'B':
                if write is None or write['beats'] is None or write['count']!=write['beats'] or not write['last']:
                    raise ValueError('premature B')
                if payload not in RESPONSES:
                    raise ValueError('bad BRESP')
        if 'R' in accepted:
            rd_left -= 1
            if rd_left == 0:
                rd_left = None
        if 'B' in accepted:
            write = None
        if 'AR' in accepted:
            if rd_left is not None or write is not None:
                raise ValueError('too many outstanding requests')
            rd_left = _address(accepted['AR'])
        if 'AW' in accepted or 'W' in accepted:
            if rd_left is not None:
                raise ValueError('read/write overlap')
            if write is None:
                write = {'beats':None,'count':0,'last':False,'last_flags':[]}
            if 'AW' in accepted:
                if write['beats'] is not None:
                    raise ValueError('too many outstanding requests')
                write['beats'] = _address(accepted['AW'])
            if 'W' in accepted:
                if write['last']:
                    raise ValueError('extra W after WLAST')
                write['count'] += 1
                write['last'] = accepted['W'][2]
                write['last_flags'].append(write['last'])
                if write['count'] > MAX_BEATS:
                    raise ValueError('too many W beats before address')
            if write['beats'] is not None:
                if write['count'] > write['beats'] or any(flag != (i==write['beats']-1) for i,flag in enumerate(write['last_flags'])):
                    raise ValueError('bad WLAST or beat count')
    if require_complete and (held or rd_left is not None or write is not None):
        raise ValueError('incomplete trace: outstanding request/response or held VALID')
    return True


@dataclass(frozen=True)
class StageAction:
    kind: str
    tile: int
    chunk: int
    addr: int
    size: int


def execute_checked_stage(actual, expected, memory, payload=None, policy=None, **faults):
    if not isinstance(actual,StageAction) or not isinstance(expected,StageAction):
        raise ValueError('expected StageAction')
    if actual != expected:
        raise ValueError('DMA action mismatch (kind,tile,chunk,addr,size)')
    for value in (actual.tile,actual.chunk,actual.addr,actual.size):
        _integer(value,'stage field')
    if actual.tile < 0 or actual.kind not in ('READ_A','READ_B','WRITE_C') or actual.size != (256 if actual.kind=='WRITE_C' else 512):
        raise ValueError('invalid fixed packed stage')
    # P1 current_action uses -1 for WRITE_C; ABI descriptor uses unused chunk=0.
    if (actual.kind == 'WRITE_C' and actual.chunk not in (-1,0)) or (actual.kind != 'WRITE_C' and actual.chunk < 0):
        raise ValueError('invalid stage chunk')
    session = DMASession(actual.kind,actual.addr,actual.size,memory,payload=payload,**faults)
    return session,session.run(policy)
