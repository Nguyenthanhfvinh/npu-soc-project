"""Antialiased strokes -> MNIST-style 20px bounding box and center of mass."""
import math


class Ink:
    def __init__(self, size=280):
        self.size = size
        self.clear()

    def clear(self):
        self.data = [0] * (self.size * self.size)

    def line(self, x0, y0, x1, y1, radius=10):
        distance = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, math.ceil(distance / 3))
        for step in range(steps + 1):
            x = x0 + (x1 - x0) * step / steps
            y = y0 + (y1 - y0) * step / steps
            for iy in range(max(0, int(y - radius - 1)), min(self.size, int(y + radius + 2))):
                for ix in range(max(0, int(x - radius - 1)), min(self.size, int(x + radius + 2))):
                    value = round(255 * max(0, min(1, radius + .5 - math.hypot(ix - x, iy - y))))
                    offset = iy * self.size + ix
                    self.data[offset] = max(self.data[offset], value)

    def mnist(self):
        points = [(i % self.size, i // self.size) for i, v in enumerate(self.data) if v >= 16]
        if not points:
            return [0] * 784
        xs, ys = zip(*points)
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        width, height = x1 - x0 + 1, y1 - y0 + 1
        scale = 20 / max(width, height)
        rw, rh = max(1, round(width * scale)), max(1, round(height * scale))
        small = [0] * 784
        left, top = (28 - rw) // 2, (28 - rh) // 2
        # Area sampling preserves thin/diagonal strokes when reducing 280 -> 28.
        for dy in range(rh):
            ya, yb = y0 + dy * height / rh, y0 + (dy + 1) * height / rh
            for dx in range(rw):
                xa, xb = x0 + dx * width / rw, x0 + (dx + 1) * width / rw
                total = weight = 0.0
                for iy in range(int(ya), min(self.size, math.ceil(yb))):
                    wy = max(0, min(yb, iy + 1) - max(ya, iy))
                    for ix in range(int(xa), min(self.size, math.ceil(xb))):
                        w = wy * max(0, min(xb, ix + 1) - max(xa, ix))
                        total += self.data[iy * self.size + ix] * w
                        weight += w
                small[(top + dy) * 28 + left + dx] = round(total / max(weight, 1e-9))
        mass = sum(small)
        if not mass:
            return [0] * 784
        cx = sum((i % 28) * value for i, value in enumerate(small)) / mass
        cy = sum((i // 28) * value for i, value in enumerate(small)) / mass
        sx, sy = round(13.5 - cx), round(13.5 - cy)
        result = [0] * 784
        for i, value in enumerate(small):
            x, y = i % 28 + sx, i // 28 + sy
            if 0 <= x < 28 and 0 <= y < 28:
                result[y * 28 + x] = min(127, value // 2)
        return result
