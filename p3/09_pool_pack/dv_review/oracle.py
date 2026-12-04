"""Independent C1 pool/pack oracle using logical pixels and byte intervals."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Shape:
    m: int
    n: int
    k: int
    height: int
    width: int
    pool: bool = True
    vgu: bool = True
    fixed: bool = False
    op: int = 0


@dataclass(frozen=True)
class Span:
    base: int
    size: int

    @property
    def end(self) -> int:
        return self.base + self.size


def actions(shape: Shape) -> int:
    """PK-F-02 and WG-A-01, including the logical silent writes."""
    return ((shape.m + 7) // 8) * ((shape.n + 7) // 8) * (3 * ((shape.k + 63) // 64) + 2)


def pool_reason(shape: Shape) -> int:
    """PK-V-01 and C-D2, with N=0 handled by the inherited dimension check."""
    if not shape.pool:
        return 0
    if not shape.vgu or shape.fixed:
        return 1
    if shape.op != 0:
        return 2
    if shape.height < 2 or shape.height % 2 or not 8 <= shape.width <= 128 or shape.width % 2:
        return 3
    if shape.height * shape.width != shape.m:
        return 4
    if shape.n % 8 or shape.n > 32:
        return 5
    return 0


def reject(
    shape: Shape,
    a: Span,
    b: Span,
    c_base: int,
    regions: tuple[tuple[int, int], ...],
    address_bits: int,
    *,
    inherited_fault: bool = False,
) -> tuple[int, int]:
    """Return (ERROR_CODE, PK_STS). A/B sizes and aperture are inherited inputs.

    Regions are half-open. The approved priority is PK reason before inherited
    code-1 causes, then alignment and wrap within each operand in A/B/C order.
    """
    reason = pool_reason(shape)
    if reason:
        return 1, reason
    if (
        inherited_fault
        or not 1 <= shape.m <= 1024
        or not 1 <= shape.n <= 256
        or not 1 <= shape.k <= 4096
        or actions(shape) > 65536
        or (shape.vgu and (shape.n > 32 or shape.fixed))
        or (shape.fixed and (shape.m, shape.n, shape.k) != (676, 8, 9))
    ):
        return 1, 0
    tiles = ((shape.m + 7) // 8) * ((shape.n + 7) // 8)
    c_size = shape.m * shape.n // 4 if shape.pool else tiles * (64 if shape.vgu or shape.fixed else 256)
    spans = (a, b, Span(c_base, c_size))
    for span in spans:
        if span.base % 8:
            return 2, 0
        if span.end > 1 << 64:
            return 3, 0
    for i, left in enumerate(spans):
        for right in spans[i + 1:]:
            if max(left.base, right.base) < min(left.end, right.end):
                return 4, 0
    for span in spans:
        if span.end > 1 << address_bits or not any(
            low <= span.base < span.end <= high for low, high in regions
        ):
            return 9, 0
    return 0, 0


def requant(acc: int, bias: int, m0: int, shift: int, relu: bool) -> int:
    """VGU-Q-05 through Q-10, in logical signed INT8 units."""
    product = (acc + bias) * m0
    magnitude = (abs(product) + 2 ** (shift - 1)) // 2 ** shift
    rounded = -magnitude if product < 0 else magnitude
    return max(0 if relu else -128, min(127, rounded))


def pool_bytes(shape: Shape, y: bytes) -> bytes:
    """PK-T-02 and PK-L-01 over raster NHWC VGU bytes, without padded rows."""
    if len(y) != shape.m * shape.n:
        raise ValueError("expected one VGU byte per logical element")
    signed = [byte if byte < 128 else byte - 256 for byte in y]
    return bytes(
        max(
            signed[((oh + dy) * shape.width + ow + dx) * shape.n + channel]
            for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1))
        ) % 256
        for oh in range(0, shape.height, 2)
        for ow in range(0, shape.width, 2)
        for channel in range(shape.n)
    )


def row_writes(shape: Shape, c_base: int) -> list[dict]:
    """PK-B-04 and PK-F-01, with greedy DMA bursts within each 512-byte command."""
    if c_base % 8:
        raise ValueError("expected an aligned C base")
    writes = []
    row_size = shape.width // 2 * shape.n
    for py in range(shape.height // 2):
        row_base = c_base + py * row_size
        commands = []
        for offset in range(0, row_size, 512):
            addr = row_base + offset
            size = min(512, row_size - offset)
            bursts = []
            for current in _burst_addresses(addr, size):
                burst_bytes = min(128, addr + size - current, 4096 - current % 4096)
                bursts.append((current, burst_bytes // 8))
            commands.append({"address": addr, "bytes": size, "bursts": bursts})
        writes.append({
            "py": py,
            "mt": ((2 * py + 2) * shape.width - 1) // 8,
            "nt": shape.n // 8 - 1,
            "address": row_base,
            "bytes": row_size,
            "commands": commands,
        })
    return writes


def _burst_addresses(address: int, size: int):
    end = address + size
    while address < end:
        yield address
        address += min(128, end - address, 4096 - address % 4096)


if __name__ == "__main__":
    example = Shape(24, 8, 65, 2, 12)
    y = bytes(v for v in (0x80, 0xFF, 0xFE, 0xFD) for _ in range(8)) + bytes([0x80]) * 160
    assert pool_bytes(example, y) == bytes([0xFF] * 8 + [0xFE] * 8 + [0x80] * 32)
    assert actions(example) == 24
    assert requant(-1, 0, 1 << 30, 31, False) == -1
    assert requant(-1, 0, 1 << 30, 31, True) == 0
    write, = row_writes(example, 0xFF8)
    assert (write["mt"], write["nt"]) == (2, 0)
    assert write["commands"][0]["bursts"] == [(0xFF8, 1), (0x1000, 5)]
    wide = row_writes(Shape(256, 32, 64, 2, 128), 0x1000)[0]
    assert [c["bytes"] for c in wide["commands"]] == [512] * 4
    regions = ((0, 0x10000),)
    a, b = Span(0, 0x100), Span(0x100, 0x100)
    assert reject(example, a, b, 0xFFD0, regions, 32) == (0, 0)
    assert reject(example, a, b, 0xFFD8, regions, 32) == (9, 0)
    assert reject(example, a, b, 0x1F8, regions, 32) == (4, 0)
    assert reject(example, Span(2**64 - 8, 16), b, 0x201, regions, 32) == (3, 0)
    assert reject(Shape(25, 10, 65, 2, 12, vgu=False, op=3), a, b, 0x201, regions, 32) == (1, 1)
    assert reject(Shape(24, 8, 0, 2, 12, vgu=False), a, b, 0x200, regions, 32) == (1, 1)
    print("Independent oracle self-check PASS")
