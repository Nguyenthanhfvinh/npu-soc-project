"""Educational cycle-stepped, ideal output-stationary systolic array model.

Not a SystemVerilog simulator or a timing-accurate DDR/DMA model.
Only uses Python stdlib. Validates skew, registered A/B hops, and K-chunk
accumulator preservation for at most 8x8 tile shapes.
"""
import random
import unittest


def matmul_ref(a, b):
    m = len(a)
    k = len(a[0])
    n = len(b[0])
    return [[sum(a[i][q] * b[q][j] for q in range(k))
             for j in range(n)] for i in range(m)]


def ideal_systolic_tile(a, b, chunk=64, dim=8):
    """Compute m×n tile with K split into drained, sequential chunks."""
    m = len(a)
    assert 1 <= m <= dim
    ktotal = len(a[0])
    n = len(b[0])
    assert 1 <= n <= dim and len(b) == ktotal
    assert all(len(row) == ktotal for row in a)
    assert all(len(row) == n for row in b)
    assert 1 <= ktotal <= 4096
    assert all(-128 <= x <= 127 for row in a for x in row)
    assert all(-128 <= x <= 127 for row in b for x in row)
    assert chunk > 0

    acc = [[0] * dim for _ in range(dim)]
    cycles = 0
    for start in range(0, ktotal, chunk):
        end = min(start + chunk, ktotal)
        kk = end - start
        # A flows east; B flows south, with one register per hop.
        apre = [[None] * dim for _ in range(dim)]
        bpre = [[None] * dim for _ in range(dim)]
        for t in range(kk + 2 * (dim - 1)):
            anew = [[None] * dim for _ in range(dim)]
            bnew = [[None] * dim for _ in range(dim)]
            for i in range(dim):
                for j in range(dim):
                    if j == 0:
                        ka = t - i
                        aval = a[i][start + ka] if i < m and 0 <= ka < kk else None
                    else:
                        aval = apre[i][j - 1]
                    if i == 0:
                        kb = t - j
                        bval = b[start + kb][j] if j < n and 0 <= kb < kk else None
                    else:
                        bval = bpre[i - 1][j]
                    anew[i][j] = aval
                    bnew[i][j] = bval
                    if aval is not None and bval is not None:
                        acc[i][j] += aval * bval
            apre, bpre = anew, bnew
            cycles += 1
    return [row[:n] for row in acc[:m]], cycles


class SystolicTests(unittest.TestCase):
    def check(self, m, n, k, chunk):
        rng = random.Random(123 + 100*m + 10*n + k)
        a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(m)]
        b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
        got, cycles = ideal_systolic_tile(a, b, chunk)
        self.assertEqual(matmul_ref(a, b), got)
        self.assertEqual(cycles, k + 14 * ((k + chunk - 1) // chunk))

    def test_full_8x8_k1(self):
        self.check(8, 8, 1, 1)

    def test_full_8x8_k64(self):
        self.check(8, 8, 64, 64)

    def test_partial_1x8(self):
        self.check(1, 8, 11, 11)

    def test_tail_3x5(self):
        self.check(3, 5, 19, 19)

    def test_k_chunks_preserve_acc(self):
        self.check(8, 8, 19, 8)

    def test_extreme_signed(self):
        a = [[-128] * 64 for _ in range(8)]
        b = [[-128] * 8 for _ in range(64)]
        got, cycles = ideal_systolic_tile(a, b, chunk=16)
        self.assertEqual(cycles, 64 + 14 * 4)
        self.assertTrue(all(x == 64*16384 for row in got for x in row))

    def test_k_4096_one_output(self):
        a = [[-128] * 4096]
        b = [[-128] for _ in range(4096)]
        got, _ = ideal_systolic_tile(a, b, chunk=256)
        self.assertEqual(got, [[4096 * 16384]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
