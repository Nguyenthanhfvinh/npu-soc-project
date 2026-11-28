"""Independent small oracles for weight layout, spatial padding and channel tiles."""

import unittest

import numpy as np

from directed import pack, vectors
from export_model import multiplier
from reference import convolution, infer, requant


class ReferenceTest(unittest.TestCase):
    def test_asymmetric_convolution(self):
        # VGU-L-02/03: deliberately vary height, width, channel and output slot.
        x = (np.arange(24).reshape(1, 3, 4, 2) - 12).astype(np.int8)
        w = ((np.arange(17*3*3*2).reshape(17, 3, 3, 2) % 37) - 18).astype(np.int8)
        actual = convolution(x, w)
        for h, col, oc in np.ndindex(3, 4, 17):
            total = 0
            for kh, kw, ic in np.ndindex(3, 3, 2):
                ih, iw = h+kh-1, col+kw-1
                if 0 <= ih < 3 and 0 <= iw < 4:
                    total += int(x[0, ih, iw, ic]) * int(w[oc, kh, kw, ic])
            self.assertEqual(actual[0, h, col, oc], total)

    def test_pool_flatten_logits_tie(self):
        # VGU-W-05/06 and VGU-Q-12: negative pool data, NHWC flatten and tie.
        x = (np.arange(16).reshape(1, 2, 4, 2) - 16).astype(np.int8)
        weights = np.array([[1, 1], [2, 3], [4, 4], [8, 8]], dtype=np.int8)
        layers = [dict(op="maxpool2d", id="pool", kernel=2), dict(op="fc", id="fc")]
        tensors = infer(x, {"fc.w": weights, "fc.bias": np.array([0, 5])}, layers)
        self.assertEqual(tensors["flatten"].tolist(), [[-6, -5, -2, -1]])
        self.assertEqual(tensors["fc.acc"].tolist(), [[-32, -37]])
        self.assertEqual(tensors["logits"].tolist(), [[-32, -32]])
        self.assertEqual(tensors["argmax"].item(), 0)

    def test_packed_tiles_and_tails(self):
        jobs = vectors()["sequence"]
        for index, job in enumerate(jobs["jobs"]):
            packed = np.frombuffer(bytes.fromhex(job["packed_hex"]), dtype=job["dtype"])
            m, n = jobs["shape"]
            for slot, item in enumerate(packed):
                tile, lane = divmod(slot, 64)
                mt, nt = divmod(tile, (n+7)//8)
                row, col = 8*mt + lane//8, 8*nt + lane%8
                expected = 0
                if row < m and col < n:
                    expected = jobs["acc"][row][col]
                    if index == 1:
                        product = (expected + jobs["bias"][col]) * jobs["m0"][col]
                        shift = jobs["shift"][col]
                        expected = min(127, max(0, (product + 2**(shift-1)) >> shift))
                self.assertEqual(item, expected)
        self.assertEqual(pack(np.array([[-3]]), 4)[:4], b"\xfd\xff\xff\xff")

    def test_multiplier_limits(self):
        self.assertEqual(multiplier(2**-32), (2**30, 62))
        self.assertEqual(multiplier(0.5), (2**30, 31))
        for value in (0, 1, 2**-33):
            with self.assertRaises(ValueError):
                multiplier(value)
        for m0, shift in ((0, 31), (2**31, 31), (2**30, 30), (2**30, 63)):
            with self.assertRaises(ValueError):
                requant(0, 0, m0, shift, False)


if __name__ == "__main__":
    unittest.main()
