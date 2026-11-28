"""P2-02 V0: cycle-stepped output-stationary PE/feeder model.

Independent of P2-01 register offset/bitfield choices. This is NOT RTL nor
an AXI timing simulation. SRAM sync-read latency=1 cycle, global pipeline
stall freezes all PE/feeder registers; serialized K chunks fully drain.
"""
from dataclasses import dataclass
from typing import FrozenSet

D = 8
K_TILE = 64
K_MAX = 4096


def _int(name, v, lo=1, hi=None):
    if type(v) is not int or v < lo or (hi is not None and v > hi):
        raise ValueError(f"{name} invalid")


def _validate(a,b):
    if not isinstance(a,(list,tuple)) or not a or not isinstance(b,(list,tuple)) or not b:
        raise ValueError('nonempty matrices required')
    if not isinstance(a[0],(list,tuple)) or not a[0] or not isinstance(b[0],(list,tuple)) or not b[0]:
        raise ValueError('2-D matrices required')
    m,k,n=len(a),len(a[0]),len(b[0]); _int('K',k,1,K_MAX)
    if len(b)!=k: raise ValueError('shape mismatch')
    for tag, mat, width in [('A',a,k),('B',b,n)]:
        for row in mat:
            if not isinstance(row,(list,tuple)) or len(row)!=width: raise ValueError(tag+' ragged')
            for v in row:
                if type(v) is not int or v < -128 or v > 127: raise ValueError(tag+' not signed INT8')
    return m,n,k


def golden(a,b):
    m,n,k = _validate(a,b)
    return [[sum(a[i][q]*b[q][j] for q in range(k)) for j in range(n)] for i in range(m)]


@dataclass(frozen=True)
class ChunkInfo:
    valid_k: int
    cycles_prime: int
    cycles_wave: int
    cycles_stall: int
    read_a_words: int
    read_b_words: int
    useful_macs: int


class SyncTileRAM:
    """8 lanes x 64 entries with one synchronous read port; DMA writes only in LOAD.

    read() launches a request; tick() makes it visible on the NEXT cycle.  A
    held response cannot be overwritten while the consumer is stalled.
    This RAM model is used as a contract for read port timing, not a physical macro.
    """
    def __init__(self, word_bytes):
        if len(word_bytes) != 512: raise ValueError('packed tile must be 512 bytes')
        self.words=[tuple(x if x<128 else x-256 for x in word_bytes[i*8:i*8+8]) for i in range(64)]
        self.pending=None
        self.ready=None
        self.read_count=0

    def request(self, index):
        _int('word_index',index,0,63)
        if self.pending is not None or self.ready is not None:
            raise ValueError('read port busy')
        self.pending=index

    def tick(self):
        if self.pending is not None:
            if self.ready is not None: raise ValueError('consumer did not accept data')
            self.ready=self.words[self.pending]
            self.pending=None
            self.read_count+=1

    def take(self):
        if self.ready is None: raise ValueError('no synchronous RAM response')
        w=self.ready; self.ready=None
        return w


class TileWave:
    """Simulates signed INT8 PE propagation with exact per-cycle wavefront.

    SRAM read is scheduled 1 cycle ahead of each logical feeder step, a held
    global clock-enable freezes the wavefront on injected stall cycles.
    Outputs: packed C tile with 64 signed 32-bit values (row-major PE lanes).
    """
    def __init__(self, rows, cols):
        _int('rows',rows,1,8); _int('cols',cols,1,8)
        self.rows=rows; self.cols=cols
        self.acc=[[0]*8 for _ in range(8)]
        self.total_cycles=1  # PE accumulator clear cycle ONCE per output tile
        self.total_mac=0
        self.chunk_info=[]

    def run_chunk(self, a_packed, b_packed, valid_k, stall_ticks=frozenset()):
        _int('valid_k',valid_k,1,64)
        if len(a_packed)!=512 or len(b_packed)!=512: raise ValueError('chunk must contain two 512-B buffers')
        if not isinstance(stall_ticks, (set,frozenset)) or any(type(x) is not int or x<0 or x>=valid_k+14 for x in stall_ticks):
            raise ValueError('invalid stall specification')
        aram, bram=SyncTileRAM(a_packed),SyncTileRAM(b_packed)
        # PRIME tick: request first word and latch its result (read latency=1)
        aram.request(0); bram.request(0)
        aram.tick(); bram.tick()
        self.total_cycles+=1
        old_a=[[None]*8 for _ in range(8)]
        old_b=[[None]*8 for _ in range(8)]
        ahistory=[]; bhistory=[]
        wave_cycles=valid_k+14
        mac_count=0
        for t in range(wave_cycles):
            if t in stall_ticks:
                # Clock-enable low: freeze feeder word, PE data and accumulators.
                self.total_cycles+=1
            if t<valid_k:
                # word k=t has been issued one cycle earlier, or in PRIME.
                ahistory.append(aram.take())
                bhistory.append(bram.take())
            nxt_a=[[None]*8 for _ in range(8)]
            nxt_b=[[None]*8 for _ in range(8)]
            for i in range(8):
                for j in range(8):
                    if j==0:
                        ka=t-i
                        av=ahistory[ka][i] if i<self.rows and 0<=ka<len(ahistory) else None
                    else:
                        av=old_a[i][j-1]
                    if i==0:
                        kb=t-j
                        bv=bhistory[kb][j] if j<self.cols and 0<=kb<len(bhistory) else None
                    else:
                        bv=old_b[i-1][j]
                    nxt_a[i][j]=av; nxt_b[i][j]=bv
                    if i<self.rows and j<self.cols and av is not None and bv is not None:
                        self.acc[i][j]+=av*bv
                        mac_count+=1
            old_a,old_b=nxt_a,nxt_b
            self.total_cycles+=1
            # Issue next word after acceptance of current; deliver for next cycle.
            if t+1<valid_k:
                aram.request(t+1); bram.request(t+1)
                aram.tick(); bram.tick()
        expected=self.rows*self.cols*valid_k
        if mac_count!=expected: raise RuntimeError(f'mac schedule mismatch: {mac_count} vs {expected}')
        if aram.read_count!=valid_k or bram.read_count!=valid_k:
            raise RuntimeError('unexpected SRAM read count')
        self.total_mac+=mac_count
        self.chunk_info.append(ChunkInfo(valid_k,1,wave_cycles,len(stall_ticks),aram.read_count,bram.read_count,mac_count))

    def collect_packed(self):
        """32 consecutive 64-bit C writes; padding lanes always written as zero."""
        import struct
        flat=[self.acc[i][j] if i<self.rows and j<self.cols else 0 for i in range(8) for j in range(8)]
        self.collector_writes=[]
        for addr in range(32):
            word=struct.pack('<ii',flat[2*addr],flat[2*addr+1])
            self.collector_writes.append((addr,word))
            self.total_cycles+=1
        return b''.join(word for _,word in self.collector_writes)


def _pack_chunk(a,b,m0,n0,k0,k):
    m,n,_=_validate(a,b)
    ap=bytearray(512); bp=bytearray(512)
    for kk in range(min(K_TILE,k-k0)):
        for i in range(D):
            if m0+i<m: ap[kk*D+i]=a[m0+i][k0+kk]&255
        for j in range(D):
            if n0+j<n: bp[kk*D+j]=b[k0+kk][n0+j]&255
    return bytes(ap),bytes(bp)


def run_gemm(a,b,stall_by_chunk=None):
    """Per-tile SRAM+PE+collector model; no DDR, controller or CSR timing.

    stall_by_chunk maps (tile_idx, chunk_idx) to frozen logical wave ticks.
    """
    m,n,k=_validate(a,b)
    if stall_by_chunk is None: stall_by_chunk={}
    if not isinstance(stall_by_chunk,dict): raise ValueError('stall_by_chunk must be dict')
    output=[[0]*n for _ in range(m)]
    total=0; chunks=[]; tile_idx=0
    import struct
    for m0 in range(0,m,8):
        for n0 in range(0,n,8):
            rows=min(8,m-m0); cols=min(8,n-n0)
            tile=TileWave(rows,cols)
            for ch,k0 in enumerate(range(0,k,64)):
                ka,kb=_pack_chunk(a,b,m0,n0,k0,k)
                tile.run_chunk(ka,kb,min(64,k-k0),stall_by_chunk.get((tile_idx,ch),frozenset()))
            packed=tile.collect_packed()
            values=struct.unpack('<64i',packed)
            for i in range(rows):
                for j in range(cols): output[m0+i][n0+j]=values[8*i+j]
            total+=tile.total_cycles; chunks+=tile.chunk_info; tile_idx+=1
    return output,total,chunks


def expected_cycles(m,n,k,stall_count=0):
    for name,x in (('M',m),('N',n),('K',k)):
        _int(name,x)
    if k>K_MAX: raise ValueError('K out of range')
    tiles=((m+7)//8)*((n+7)//8)
    q=(k+63)//64
    # New proposal: 1 PE-clear / tile, 1 SRAM prime / chunk, 32 collect / tile
    return tiles*(1+k+14*q+q+32)+stall_count
