"""P2-01 Regbus edge contract, reusing the installed P1-04 stage controller.

No AXI transactions, backpressure, clock frequency or physical reset proof.
"""
from dataclasses import dataclass
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'p1/04_control_csr_integration'))
import controller_reference as p104
from generate_abi import load_schema

SPEC = load_schema()
REGISTERS = {r['offset']: r for r in SPEC['registers']}
OFFSETS = {r['name']: r['offset'] for r in SPEC['registers']}
ERROR_DMA_ADDRESS_RANGE = SPEC['errors']['DMA_ADDRESS_RANGE']


def uint(value, bits):
    return type(value) is int and 0 <= value < (1 << bits)


@dataclass(frozen=True)
class Request:
    addr: int = 0
    write: bool = False
    wdata: int = 0
    wstrb: int = 15
    valid: bool = True


@dataclass(frozen=True)
class Response:
    rdata: int = 0
    error: bool = False
    ready: bool = True


@dataclass(frozen=True)
class Completion:
    kind: str
    ok: bool = True


class CSRController(p104.NPUController):
    """Platform must explicitly supply DMA RAM regions, as half-open intervals."""

    def __init__(self, *, dma_regions, dma_addr_bits=64, csr_base=0, csr_addr_bits=32):
        if type(dma_addr_bits) is not int or not 1 <= dma_addr_bits <= 64:
            raise ValueError('DMA address width must be 1..64')
        if type(csr_addr_bits) is not int or not 8 <= csr_addr_bits <= 64:
            raise ValueError('CSR address width must be 8..64')
        if not uint(csr_base, csr_addr_bits) or csr_base % SPEC['window_bytes'] or csr_base + SPEC['window_bytes'] > 1 << csr_addr_bits:
            raise ValueError('CSR window must fit and be 256-byte aligned')
        try:
            regions = tuple(tuple(region) for region in dma_regions)
        except TypeError as exc:
            raise ValueError('expected DMA region intervals') from exc
        if not regions or any(len(r) != 2 or not uint(r[0], dma_addr_bits) or
                              type(r[1]) is not int or not r[0] < r[1] <= 1 << dma_addr_bits for r in regions):
            raise ValueError('DMA regions must be nonempty half-open RAM intervals')
        self.dma_regions = regions
        self.dma_addr_bits = dma_addr_bits
        self.csr_base = csr_base
        self.csr_addr_bits = csr_addr_bits
        super().__init__()

    def read(self, offset):
        if type(offset) is not int or offset not in REGISTERS:
            raise ValueError('unmapped register')
        if offset not in self._REGS:
            return REGISTERS[offset]['reset']
        return super().read(offset)

    def write(self, offset, value):
        if type(offset) is not int or offset not in REGISTERS or not uint(value, 32):
            raise ValueError('invalid register write')
        reg = REGISTERS[offset]
        if reg['access'] == 'RO' or value & ~reg['write_mask']:
            raise ValueError('read-only register or reserved bits')
        super().write(offset, value)

    def _start(self):
        if self.phase == p104.Phase.IDLE:
            cfg = self._config()
            if not p104.validate_job(cfg):
                tiles = ((cfg.m + 7) // 8) * ((cfg.n + 7) // 8)
                chunks = (cfg.k + 63) // 64
                for base, size in ((cfg.a_base, tiles * chunks * 512),
                                   (cfg.b_base, tiles * chunks * 512), (cfg.c_base, tiles * 256)):
                    if not any(lo <= base and base + size <= hi for lo, hi in self.dma_regions):
                        self._raise_error(ERROR_DMA_ADDRESS_RANGE)
                        return
        super()._start()
        self.job_count &= 0xffffffff

    def _raise_error(self, code):
        if code == ERROR_DMA_ADDRESS_RANGE:
            self.error_code = code
            self.phase = p104.Phase.ERROR
            self.irq_status |= p104.IRQ_ERROR
        else:
            super()._raise_error(code)

    def cycle(self, req=None, *, completion=None, reset=False):
        """Return pre-edge response; apply write then completion at this edge.

        Reset dominates. Concurrent completion SET dominates IRQ W1C. Malformed
        Python events raise ValueError before state changes; bus errors respond
        error=True and do not suppress an independent valid stage completion.
        """
        if type(reset) is not bool:
            raise ValueError('reset must be bool')
        if reset:
            self.hard_reset()
            return Response(ready=False)
        if completion is not None:
            active = self.current_action
            if not isinstance(completion, Completion) or active is None or completion.kind != active.kind or type(completion.ok) is not bool:
                raise ValueError('invalid completion event')
        if req is not None:
            if not isinstance(req, Request) or type(req.valid) is not bool:
                raise ValueError('invalid request')
            if req.valid and (not uint(req.addr, self.csr_addr_bits) or type(req.write) is not bool or not uint(req.wdata, 32) or not uint(req.wstrb, 4)):
                raise ValueError('request fields must fit bus widths')
        response = Response()
        if req is not None and req.valid:
            offset = req.addr - self.csr_base
            try:
                # Decode even for writes with zero strobe; no address aliases.
                if offset not in REGISTERS:
                    raise ValueError('unmapped address')
                if req.write:
                    if req.wstrb != SPEC['write_strobe']:
                        raise ValueError('full-word writes required')
                    self.write(offset, req.wdata)
                else:
                    response = Response(rdata=self.read(offset))
            except ValueError:
                response = Response(error=True)
        if completion is not None:
            self.complete(completion.kind, ok=completion.ok)
        return response
