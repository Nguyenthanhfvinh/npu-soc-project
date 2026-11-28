"""Independent integer CPU-operator oracle; no imports from the CPU path/P0/P1/P2."""

RAW_BOUND = 66584576
BIAS_BOUND = 1 << 30
SUM_BOUND = RAW_BOUND + BIAS_BOUND


def integer(value, low, high, name='value'):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'invalid {name}')
    return value


def values(data, count, low, high):
    if type(count) is not int or count < 1 or not isinstance(data, (list, tuple)) or len(data) != count:
        raise ValueError('tensor length mismatch')
    for value in data:
        integer(value, low, high)


def round_shift(p, shift):
    integer(p, -(1 << 62) + 1, (1 << 62) - 1, 'product')
    integer(shift, 31, 62, 'shift')
    # Division/remainder oracle, independent of C's add-half/shift implementation.
    quotient, remainder = divmod(abs(p), 1 << shift)
    magnitude = quotient + int(2 * remainder >= 1 << shift)
    return -magnitude if p < 0 else magnitude


def saturate(value):
    integer(value, -(1 << 63), (1 << 63) - 1)
    return max(-128, min(127, value))


def bias_add(raw, bias):
    if not isinstance(raw, (list, tuple)) or not raw or not isinstance(bias, (list, tuple)) or not bias:
        raise ValueError('nonempty raw matrix/bias required')
    values(bias, len(bias), -BIAS_BOUND, BIAS_BOUND)
    result = []
    for row in raw:
        values(row, len(bias), -RAW_BOUND, RAW_BOUND)
        sums = [a + b for a, b in zip(row, bias)]
        if any(not -(1 << 31) < t < 1 << 31 for t in sums):
            raise ValueError('bias sum overflow')
        result.append(sums)
    return result


def requantize(matrix, multiplier, shift):
    integer(multiplier, 1 << 30, (1 << 31) - 1, 'multiplier')
    integer(shift, 31, 62, 'shift')
    if not isinstance(matrix, (list, tuple)) or not matrix or not isinstance(matrix[0], (list, tuple)) or not matrix[0]:
        raise ValueError('nonempty matrix required')
    rounded, quantized = [], []
    for row in matrix:
        values(row, len(matrix[0]), -SUM_BOUND, SUM_BOUND)
        rr = [round_shift(t * multiplier, shift) for t in row]
        rounded.append(rr)
        quantized.append([saturate(t) for t in rr])
    return rounded, quantized


def relu(data):
    if not isinstance(data, (list, tuple)):
        raise ValueError('INT8 sequence required')
    values(data, len(data), -128, 127)
    return [max(0, x) for x in data]


def pixels_to_int8(data):
    if not isinstance(data, (list, tuple)):
        raise ValueError('pixel sequence required')
    values(data, len(data), 0, 255)
    return [p // 2 for p in data]


def im2col(data, height, width, channels, kh=3, kw=3):
    for dim in (height, width, channels, kh, kw):
        integer(dim, 1, 4096, 'dimension')
    if kh > height or kw > width:
        raise ValueError('kernel exceeds input')
    values(data, height * width * channels, -128, 127)
    return [[data[((oh + r) * width + ow + c) * channels + ch]
             for r in range(kh) for c in range(kw) for ch in range(channels)]
            for oh in range(height - kh + 1) for ow in range(width - kw + 1)]


def weights_to_matrix(data, cout, kh, kw, cin):
    for dim in (cout, kh, kw, cin):
        integer(dim, 1, 4096, 'dimension')
    k = kh * kw * cin
    values(data, cout * k, -127, 127)
    return [[data[n * k + q] for n in range(cout)] for q in range(k)]


def pool2(data, height, width, channels):
    integer(height, 2, 4096, 'height')
    integer(width, 2, 4096, 'width')
    integer(channels, 1, 4096, 'channels')
    values(data, height * width * channels, -128, 127)
    return [max(data[((2 * y + dy) * width + 2 * x + dx) * channels + ch]
                for dy in (0, 1) for dx in (0, 1))
            for y in range(height // 2) for x in range(width // 2) for ch in range(channels)]


def argmax(matrix):
    if not isinstance(matrix, (list, tuple)) or not matrix or not isinstance(matrix[0], (list, tuple)) or not matrix[0]:
        raise ValueError('nonempty logits required')
    for row in matrix:
        values(row, len(matrix[0]), -(1 << 31), (1 << 31) - 1)
    return [max(range(len(row)), key=row.__getitem__) for row in matrix]
