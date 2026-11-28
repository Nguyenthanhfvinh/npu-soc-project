#include "cpu_ops.h"
#include <limits.h>
#include <string.h>

_Static_assert(sizeof(int8_t) == 1 && sizeof(int32_t) == 4 && sizeof(int64_t) == 8,
               "exact-width integer types required");
#define RAW_BOUND INT64_C(66584576)
#define BIAS_BOUND INT64_C(1073741824)
#define SUM_BOUND INT64_C(1140326400)

static int count3(size_t a, size_t b, size_t c, size_t *out) {
    if (a == 0 || b == 0 || c == 0 || a > SIZE_MAX / b || a * b > SIZE_MAX / c) return 1;
    *out = a * b * c;
    return 0;
}

int npu_round_shift(int64_t p, int shift, int64_t *result) {
    if (result == NULL || shift < 31 || shift > 62) return 1;
    if (p <= -(INT64_C(1) << 62) || p >= (INT64_C(1) << 62)) return 2;
    const int64_t half = INT64_C(1) << (shift - 1);
    *result = p >= 0 ? (p + half) >> shift : -((-p + half) >> shift);
    return 0;
}

int npu_sat8(int64_t value, int8_t *out) {
    if (out == NULL) return 1;
    *out = value > 127 ? INT8_C(127) : value < -128 ? -INT8_C(128) : (int8_t)value;
    return 0;
}

int npu_bias(const int32_t *raw, size_t rows, size_t cols, const int32_t *bias, int32_t *out) {
    size_t count;
    if (raw == NULL || bias == NULL || out == NULL || count3(rows, cols, 1, &count)) return 1;
    for (size_t j = 0; j < cols; ++j)
        if ((int64_t)bias[j] < -BIAS_BOUND || (int64_t)bias[j] > BIAS_BOUND) return 2;
    for (size_t i = 0; i < count; ++i) {
        if ((int64_t)raw[i] < -RAW_BOUND || (int64_t)raw[i] > RAW_BOUND) return 2;
        const int64_t sum = (int64_t)raw[i] + (int64_t)bias[i % cols];
        if (sum <= INT32_MIN || sum > INT32_MAX) return 2;
    }
    for (size_t i = 0; i < count; ++i) out[i] = (int32_t)((int64_t)raw[i] + (int64_t)bias[i % cols]);
    return 0;
}

int npu_requant(const int32_t *input, size_t count, int32_t multiplier,
                int shift, int32_t *rounded, int8_t *out) {
    if (input == NULL || rounded == NULL || out == NULL || count == 0 ||
        multiplier < INT32_C(1073741824) || shift < 31 || shift > 62) return 1;
    for (size_t i = 0; i < count; ++i)
        if ((int64_t)input[i] < -SUM_BOUND || (int64_t)input[i] > SUM_BOUND) return 2;
    for (size_t i = 0; i < count; ++i) {
        int64_t r;
        const int64_t product = (int64_t)input[i] * (int64_t)multiplier;
        if (npu_round_shift(product, shift, &r) != 0) return 2;
        rounded[i] = (int32_t)r;
        (void)npu_sat8(r, &out[i]);
    }
    return 0;
}

int npu_relu(const int8_t *input, size_t count, int8_t *out) {
    if (input == NULL || out == NULL || count == 0) return 1;
    for (size_t i = 0; i < count; ++i) out[i] = input[i] < 0 ? 0 : input[i];
    return 0;
}

int npu_pixels(const uint8_t *input, size_t count, int8_t *out) {
    if (input == NULL || out == NULL || count == 0) return 1;
    for (size_t i = 0; i < count; ++i) out[i] = (int8_t)(input[i] >> 1);
    return 0;
}

int npu_copy_i8(const int8_t *input, size_t count, int8_t *out) {
    if (input == NULL || out == NULL || count == 0) return 1;
    memmove(out, input, count * sizeof(int8_t));
    return 0;
}

int npu_im2col(const int8_t *input, size_t input_count, int h, int w, int cin,
              int kh, int kw, int8_t *out, size_t output_count) {
    size_t source, k, total;
    if (input == NULL || out == NULL || h <= 0 || w <= 0 || cin <= 0 || kh <= 0 || kw <= 0 || kh > h || kw > w) return 1;
    const size_t oh = (size_t)(h - kh + 1), ow = (size_t)(w - kw + 1);
    if (count3((size_t)h, (size_t)w, (size_t)cin, &source) ||
        count3((size_t)kh, (size_t)kw, (size_t)cin, &k) || count3(oh, ow, k, &total) ||
        source != input_count || total != output_count) return 1;
    size_t index = 0;
    for (size_t y = 0; y < oh; ++y)
        for (size_t x = 0; x < ow; ++x)
            for (int r = 0; r < kh; ++r)
                for (int s = 0; s < kw; ++s)
                    for (int c = 0; c < cin; ++c)
                        out[index++] = input[((y + (size_t)r) * (size_t)w + x + (size_t)s) * (size_t)cin + (size_t)c];
    return 0;
}

int npu_weight_matrix(const int8_t *input, size_t count, int cout, int kh, int kw, int cin, int8_t *out) {
    size_t k, total;
    if (input == NULL || out == NULL || cout <= 0 || kh <= 0 || kw <= 0 || cin <= 0 ||
        count3((size_t)kh, (size_t)kw, (size_t)cin, &k) || count3(k, (size_t)cout, 1, &total) || total != count) return 1;
    for (size_t i = 0; i < count; ++i) if (input[i] == INT8_MIN) return 2;
    for (size_t q = 0; q < k; ++q)
        for (int n = 0; n < cout; ++n) out[q * (size_t)cout + (size_t)n] = input[(size_t)n * k + q];
    return 0;
}

int npu_pool2(const int8_t *input, size_t count, int h, int w, int channels,
             int8_t *out, size_t output_count) {
    size_t source, total;
    if (input == NULL || out == NULL || h < 2 || w < 2 || channels < 1 ||
        count3((size_t)h, (size_t)w, (size_t)channels, &source) ||
        count3((size_t)(h / 2), (size_t)(w / 2), (size_t)channels, &total) ||
        source != count || total != output_count) return 1;
    size_t index = 0;
    for (int y = 0; y < h / 2; ++y) for (int x = 0; x < w / 2; ++x) for (int c = 0; c < channels; ++c) {
        int8_t maximum = INT8_MIN;
        for (int r = 0; r < 2; ++r) for (int s = 0; s < 2; ++s) {
            const int8_t value = input[((size_t)(2 * y + r) * (size_t)w + (size_t)(2 * x + s)) * (size_t)channels + (size_t)c];
            if (value > maximum) maximum = value;
        }
        out[index++] = maximum;
    }
    return 0;
}

int npu_argmax(const int32_t *input, size_t rows, size_t cols, uint32_t *out) {
    size_t total;
    if (input == NULL || out == NULL || cols > UINT32_MAX || count3(rows, cols, 1, &total)) return 1;
    (void)total;
    for (size_t r = 0; r < rows; ++r) {
        uint32_t best = 0;
        for (size_t j = 1; j < cols; ++j)
            if (input[r * cols + j] > input[r * cols + best]) best = (uint32_t)j;
        out[r] = best;
    }
    return 0;
}
