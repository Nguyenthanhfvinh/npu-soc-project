"""Educational ideal, cycle-stepped output-stationary systolic GEMM model.

V0 numerical contract:
  A[M,K], B[K,N]: built-in Python integers in signed INT8 range [-128,127].
  C[M,N]: exact signed INT32 mathematical sums, with 1 <= K <= 4096.
  All invalid requests raise ValueError, even under ``python -O``.

The timing estimate models registered PE-to-PE hops and sequential K chunks,
including complete wavefront drain after EACH chunk. It excludes DMA, load,
output extraction, setup, stalls and physical RTL pipeline overhead.
"""

import random
import unittest

INT8_MIN, INT8_MAX = -128, 127
K_MAX = 4096


def _positive_int(name, value):
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def _check_matrices(a, b):
    if not isinstance(a, (list, tuple)) or not a:
        raise ValueError("A must be a nonempty 2D list/tuple")
    if not isinstance(b, (list, tuple)) or not b:
        raise ValueError("B must be a nonempty 2D list/tuple")
    if not isinstance(a[0], (list, tuple)) or not a[0]:
        raise ValueError("A must have at least one column")
    if not isinstance(b[0], (list, tuple)) or not b[0]:
        raise ValueError("B must have at least one column")

    m, k, n = len(a), len(a[0]), len(b[0])
    if k > K_MAX:
        raise ValueError(f"K must be <= {K_MAX}")
    if len(b) != k:
        raise ValueError("A columns (K) must equal B rows")

    for name, rows, expected in (("A", a, k), ("B", b, n)):
        for row_idx, row in enumerate(rows):
            if not isinstance(row, (list, tuple)) or len(row) != expected:
                raise ValueError(f"{name} row {row_idx} has invalid shape")
            for col_idx, value in enumerate(row):
                if type(value) is not int or not (INT8_MIN <= value <= INT8_MAX):
                    raise ValueError(
                        f"{name}[{row_idx}][{col_idx}] must be a signed INT8 integer"
                    )
    return m, n, k


def matmul_ref(a, b):
    """Reference GEMM, validated to the same V0 INT8->INT32 contract."""
    m, n, k = _check_matrices(a, b)
    return [[sum(a[i][q] * b[q][j] for q in range(k))
             for j in range(n)] for i in range(m)]


def ideal_cycles(m, n, k, dim=8, chunk=None):
    """Ideal compute-wave cycles for serialized M/N tiles, no memory traffic.

    chunk=None models a single contiguous K stream per output tile.
    chunk=int models sequential, completely drained chunks.
    """
    for name, val in (("M", m), ("N", n), ("K", k), ("dim", dim)):
        _positive_int(name, val)
    if k > K_MAX:
        raise ValueError(f"K must be <= {K_MAX}")
    if chunk is None:
        chunks = 1
    else:
        _positive_int("chunk", chunk)
        chunks = (k + chunk - 1) // chunk
    ntiles = ((m + dim - 1) // dim) * ((n + dim - 1) // dim)
    return ntiles * (k + chunks * (2 * dim - 2))


def _run_tile_validated(a, b, m, n, ktotal, chunk, dim):
    """Execute one already-validated M<=dim, N<=dim tile."""
    acc = [[0] * dim for _ in range(dim)]
    cycles = 0
    for start in range(0, ktotal, chunk):
        end = min(start + chunk, ktotal)
        kk = end - start
        # Reset wavefront pipes at chunk start; KEEP acc across chunks.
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
                    anew[i][j], bnew[i][j] = aval, bval
                    if aval is not None and bval is not None:
                        acc[i][j] += aval * bval
            apre, bpre = anew, bnew
            cycles += 1
    return [row[:n] for row in acc[:m]], cycles


def ideal_systolic_tile(a, b, chunk=64, dim=8):
    """One M<=dim, N<=dim output tile. Raises ValueError for bad requests."""
    _positive_int("chunk", chunk)
    _positive_int("dim", dim)
    m, n, k = _check_matrices(a, b)
    if m > dim or n > dim:
        raise ValueError("output tile M and N must not exceed dim; use ideal_systolic_gemm")
    return _run_tile_validated(a, b, m, n, k, chunk, dim)


def ideal_systolic_gemm(a, b, chunk=64, dim=8):
    """Multi-output-tile GEMM with serialized M/N tiles and K chunks.

    Returns (INT32 matrix, ideal total compute-wave cycles).
    Tile stores, DMA and controller overhead are deliberately NOT modeled.
    """
    _positive_int("chunk", chunk)
    _positive_int("dim", dim)
    m, n, k = _check_matrices(a, b)
    out = [[0] * n for _ in range(m)]
    cycles = 0
    for row_start in range(0, m, dim):
        a_tile = a[row_start: row_start + dim]
        rows = len(a_tile)
        for col_start in range(0, n, dim):
            b_tile = [row[col_start: col_start + dim] for row in b]
            cols = len(b_tile[0])
            tile, t = _run_tile_validated(a_tile, b_tile, rows, cols, k, chunk, dim)
            for i in range(rows):
                out[row_start + i][col_start:col_start + cols] = tile[i]
            cycles += t
    return out, cycles


class SystolicTests(unittest.TestCase):
    def check(self, m, n, k, chunk, dim=8):
        rng = random.Random(123 + 100 * m + 10 * n + k)
        a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(m)]
        b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
        if m <= dim and n <= dim:
            got, cycles = ideal_systolic_tile(a, b, chunk, dim)
        else:
            got, cycles = ideal_systolic_gemm(a, b, chunk, dim)
        self.assertEqual(matmul_ref(a, b), got)
        self.assertEqual(cycles, ideal_cycles(m, n, k, dim, chunk))
        self.assertTrue(all(type(x) is int for row in got for x in row))

    def test_full_8x8_k1(self): self.check(8, 8, 1, 1)
    def test_full_8x8_k64(self): self.check(8, 8, 64, 64)
    def test_partial_1x8(self): self.check(1, 8, 11, 11)
    def test_tail_3x5(self): self.check(3, 5, 19, 19)
    def test_k_chunks_preserve_acc(self): self.check(8, 8, 19, 8)

    def test_extreme_signed(self):
        a = [[-128] * 64 for _ in range(8)]
        b = [[-128] * 8 for _ in range(64)]
        got, cycles = ideal_systolic_tile(a, b, chunk=16)
        self.assertEqual(cycles, 64 + 14 * 4)
        self.assertTrue(all(x == 64 * 16384 for row in got for x in row))

    def test_k_4096_one_output(self):
        a = [[-128] * 4096]
        b = [[-128] for _ in range(4096)]
        got, _ = ideal_systolic_tile(a, b, chunk=256)
        self.assertEqual(got, [[67_108_864]])

    def test_multi_tile_1x10(self): self.check(1, 10, 1352, 64)
    def test_multi_tile_17x19(self): self.check(17, 19, 21, 8)
    def test_multi_tile_tail_mn(self): self.check(9, 1, 7, 3)
    def test_multi_tile_dim4(self): self.check(5, 10, 17, 4, dim=4)
    def test_multi_tile_dim16(self): self.check(1, 10, 17, 7, dim=16)

    def test_cycle_estimate_continuous_vs_chunk(self):
        for dim, cont, chunked in ((4, 4074, 4452), (8, 2732, 3320), (16, 1382, 2012)):
            with self.subTest(dim=dim):
                self.assertEqual(ideal_cycles(1, 10, 1352, dim), cont)
                self.assertEqual(ideal_cycles(1, 10, 1352, dim, 64), chunked)

    def test_cycle_matches_simulation_for_skinny_layer(self):
        for dim, target in ((4, 4452), (8, 3320), (16, 2012)):
            with self.subTest(dim=dim):
                a = [[1] * 1352]
                b = [[2] * 10 for _ in range(1352)]
                result, cycles = ideal_systolic_gemm(a, b, 64, dim)
                self.assertEqual(cycles, target)
                self.assertEqual(result, [[2704] * 10])

    def test_reject_non_int8_values(self):
        for invalid in (0.5, 200, -129, True, '4', None):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    ideal_systolic_tile([[invalid]], [[1]])
                with self.assertRaises(ValueError):
                    matmul_ref([[invalid]], [[1]])
        with self.assertRaises(ValueError):
            ideal_systolic_gemm([[1]], [[0.5]])

    def test_reject_k_out_of_range(self):
        a = [[1] * 4097]
        b = [[1] for _ in range(4097)]
        for f in (ideal_systolic_tile, ideal_systolic_gemm, matmul_ref):
            with self.subTest(fn=f.__name__):
                with self.assertRaises(ValueError):
                    f(a, b)

    def test_reject_empty_ragged_or_mismatched(self):
        cases = [([], [[1]]), ([[1]], []), ([[]], [[1]]), ([[1]], [[]]),
                 ([[1, 2], [3]], [[1], [2]]),
                 ([[1, 2]], [[1]]), ([[1]], [[1], [2]]),
                 ([[1]], [[1], [2, 3]]), (['X'], [[1]])]
        for a, b in cases:
            with self.subTest(a=a, b=b):
                with self.assertRaises(ValueError):
                    ideal_systolic_gemm(a, b)

    def test_reject_invalid_configuration(self):
        for key, val in (("chunk", 0), ("chunk", -1), ("chunk", 2.0),
                         ("chunk", True), ("dim", 0), ("dim", -4), ("dim", 8.0)):
            with self.subTest(key=key, val=val):
                params = {key: val}
                with self.assertRaises(ValueError):
                    ideal_systolic_tile([[1]], [[1]], **params)
                with self.assertRaises(ValueError):
                    ideal_systolic_gemm([[1]], [[1]], **params)
        for params in ({"m": 0, "n": 1, "k": 1},
                       {"m": 1, "n": 1, "k": 4097},
                       {"m": 1, "n": 1, "k": 1, "chunk": 0}):
            with self.assertRaises(ValueError):
                ideal_cycles(**params)

    def test_tile_api_rejects_multi_tile(self):
        with self.assertRaises(ValueError):
            ideal_systolic_tile([[1]] * 9, [[1]])
        with self.assertRaises(ValueError):
            ideal_systolic_tile([[1]], [[1] * 9])


if __name__ == "__main__":
    unittest.main(verbosity=2)
