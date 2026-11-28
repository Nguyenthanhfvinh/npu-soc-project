#ifndef NPU_P302_CPU_OPS_H
#define NPU_P302_CPU_OPS_H
#include <stddef.h>
#include <stdint.h>
#if defined(_WIN32)
#define NPU_API __declspec(dllexport)
#else
#define NPU_API
#endif
/* Host-tested scalar kernels, not a CVA6 BSP/device driver. No golden dependency. */
NPU_API int npu_round_shift(int64_t p, int shift, int64_t *result);
NPU_API int npu_sat8(int64_t value, int8_t *out);
NPU_API int npu_bias(const int32_t *raw, size_t rows, size_t cols,
                     const int32_t *bias, int32_t *out);
NPU_API int npu_requant(const int32_t *input, size_t count, int32_t multiplier,
                        int shift, int32_t *rounded, int8_t *out);
NPU_API int npu_relu(const int8_t *input, size_t count, int8_t *out);
NPU_API int npu_pixels(const uint8_t *input, size_t count, int8_t *out);
NPU_API int npu_im2col(const int8_t *input, size_t input_count, int h, int w, int cin,
                      int kh, int kw, int8_t *out, size_t output_count);
NPU_API int npu_weight_matrix(const int8_t *input, size_t count, int cout,
                             int kh, int kw, int cin, int8_t *out);
NPU_API int npu_pool2(const int8_t *input, size_t count, int h, int w, int channels,
                     int8_t *out, size_t output_count);
NPU_API int npu_argmax(const int32_t *input, size_t rows, size_t cols, uint32_t *out);
NPU_API int npu_copy_i8(const int8_t *input, size_t count, int8_t *out);
#endif
