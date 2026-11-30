"""B1 service model. Run with Python 3 from any directory. Units are PL clocks and bytes."""

from dataclasses import dataclass

from golden import CIFAR_LAYERS, MNIST_CONV


@dataclass(frozen=True)
class Service:
    name: str
    burst_gap: int  # exposed clocks per burst, including AR and memory delay
    beat_period: int

    def read(self, addr, length):
        cycles = 2  # issue and completion of one DMA command
        while length:
            burst = min(length, 128, 4096 - addr % 4096)
            cycles += self.burst_gap + burst // 8 * self.beat_period
            addr += burst
            length -= burst
        return cycles


def source_row(g, y, service):
    start = y * g.row_bytes
    end = start + g.row_bytes
    lo, hi = start // 8 * 8, (end + 7) // 8 * 8
    cycles = 0
    for addr in range(lo, hi, 512):
        length = min(512, hi - addr)
        cycles += service.read(addr, length)
        if g.cin > 8 and g.cin % 8:
            # Slow path first receives the whole command, then scatters it.
            for beat in range(addr, addr + length, 8):
                groups = {}
                for offset in range(max(beat, start), min(beat + 8, end)):
                    x, c = divmod(offset - start, g.cin)
                    groups.setdefault(x % 8, set()).add((x // 8, c // 8))
                cycles += max(map(len, groups.values()))
    return cycles, hi - lo


def simulate(g, service, trim):
    # Page-aligned independent A/B allocations. No collector, C DMA, CPU or FC time.
    next_row = row_clocks = tensor_bytes = time = waits = words = 0
    for mt in range(g.mt):
        first, last = 8 * mt, min(8 * mt + 7, g.m - 1)
        hi = min(g.h - 1, last // g.wout + 2 - g.pad)
        while next_row <= hi:
            clocks, payload = source_row(g, next_row, service)
            row_clocks += clocks
            time += clocks
            tensor_bytes += payload
            next_row += 1
        passes = 1 + int(first // g.wout != last // g.wout)
        for nt in range(g.nt):
            compute_end = time
            for q in range(g.q):
                vk = g.valid_k(q)
                words += vk
                t = mt * g.nt + nt
                b_addr = 512 * (t * g.q + q)
                # Fill a free bank, then fetch B. Both may overlap previous COMPUTE.
                ready = time + vk * passes + 2 + service.read(b_addr, 8 * vk if trim else 512)
                waits += max(0, ready - compute_end) if q else 0
                time = max(ready, compute_end)
                compute_end = time + vk + 17
            time = compute_end  # next tile follows collection and C write (elided)
    legacy = 8 * words if trim else g.span_bytes
    return tensor_bytes, legacy - tensor_bytes, row_clocks, waits, time


if __name__ == "__main__":
    layers = [(name, g) for name, (g, _) in CIFAR_LAYERS.items()]
    for service in (Service("fast", 2, 1), Service("delayed", 16, 2)):
        for trim in (False, True):
            print(f"{service.name} TRIM_K={int(trim)}")
            print("layer   source_B    saved_B   row_clk   wait_clk   subtotal_clk")
            total = [0] * 5
            for name, g in layers + [("MNIST", MNIST_CONV)]:
                row = simulate(g, service, trim)
                if name != "MNIST":
                    total = [a + b for a, b in zip(total, row)]
                print(f"{name:6s}", *(f"{v:10d}" for v in row))
            print("CIFAR ", *(f"{v:10d}" for v in total))
