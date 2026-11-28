# P3-02 — Approved software quantization/network contract V0 R0

Ngày: 18/10/2026. Người dùng đã chọn **“Chốt profile đã review”** và **“Synthetic + LCG32 đã pin ở P3-01”**. Phê duyệt này áp dụng profile phần mềm/dữ liệu chức năng; không phải sign-off RTL/SoC/FPGA hoặc độ chính xác trained model. [Draft](P3_02_QUANTIZATION_NETWORKS_DRAFT.md) và [review](REVIEW_NOTES.md) được giữ như lịch sử.

## Quyết định đã chốt

| ID | Contract |
|---|---|
| Q-01 | Zero-point = 0 cho input/weights/activation INT8 |
| Q-02 | Per-tensor scales; một M0/S mỗi layer requant |
| Q-03 | Weights mạng trong [-127,127], không -128; core/P3-01 vẫn signed INT8 đầy đủ |
| Q-04 | Activations signed INT8 [-128,127] |
| Q-05 | Bias vector INT32 theo output channel, scale sx*sw, broadcast trên M, trước requant |
| Q-06 | abs(bias)≤2^30; raw profile abs≤66 584 576; cộng bằng INT64 rồi abs(sum)<2^31, không wrap |
| Q-07 | M0 integer [2^30,2^31-1], S integer [31,62], M=M0/2^S; không hệ số0/1/>1 |
| Q-08 | M0/S trong artifact là authoritative; scales rational metadata kiểm bằng integer, không suy lại từ float |
| Q-09 | Product INT64; abs(product)<2^62; round rồi sat8 |
| Q-10 | Half away from zero: với half=2^(S-1), p≥0: (p+half)>>S, p<0: -((-p+half)>>S) |
| Q-11 | Saturate một lần sau round vào [-128,127] |
| Q-12 | ReLU riêng sau requant, max(0,y), vẫn INT8 |
| Q-13 | Hidden layer: GEMM → bias → requant → ReLU; CNN tiếp tục maxpool |
| Q-14 | Final layer: GEMM → bias → INT32 logits; không requant/ReLU. Argmax mỗi row, hòa lấy index nhỏ nhất |
| Q-15 | Artifact INT8 vào trực tiếp. Adapter pixel riêng nhận built-in int0..255, trả pixel>>1; không double-quantize |

Bounds: abs(raw+bias)≤1 140 326 400 <2^31; product≤2 448 832 296 242 380 800 <2^62. Half≤2^61 nên add-half và -p an toàn trong INT64. Miền đối xứng strict Q-06 loại -2^31; giá trị này không thể sinh với input/weights/bias hợp lệ. bool/float/invalid ranges bị từ chối; kiểm tra không dựa vào Python assert nên không mất với `-O`.

## Mạng và layout

- MLP: [batch,784] → FC100+bias+requant+ReLU → FC10+bias INT32 → argmax. Hai fixture batch1 và13, rows khác nhau; batch1 là first row của batch13. Các GEMM1x100x784/1x10x100 hoặc13x100x784/13x10x100. Đây là graph mới hidden100; không sửa P1-05 hidden128.
- CNN: input NHWC1x28x28x1 → Conv3x3 valid/stride1,8 channels → bias/requant/ReLU NHWC1x26x26x8 → maxpool2x2 stride2 valid →1x13x13x8 → flatten NHWC1x1352 → FC10+bias INT32 → argmax. GEMM676x8x9 và1x10x1352.
- im2col rows(oh,ow), K(kh,kw,cin) với cin nhanh nhất. Conv weights [cout,kh,kw,cin] được transpose thành B[K,cout], không reshape đơn thuần. Pool theo từng channel. CPU chỉ postprocess logical C sau unpack; packed padding C phải zero.
- Actual intermediate của layer trước là input layer sau. Expected tensor chỉ phục vụ so sánh, không được cấp vào path live.

## Synthetic fixture đã pin

LCG32 y hệt P3-01: mỗi tensor reset từ seed; state=(1664525*state+1013904223) mod2^32; byte=updated_state>>24; fill row-major. Weights lấy byte%41-20; bias lấy byte-128; input pixel byte>>1 **một lần khi export**, sau đó input artifact là INT8. Các seeds/values explicit nằm trong models JSON; generator không dùng random/NumPy hoặc tìm scale lại khi chạy.

| Tensor | Seed hex |
|---|---|
| MLP W1 / bias1 / W2 / bias2 | 0x30200001 / 0x30200002 / 0x30200003 / 0x30200004 |
| CNN conv W / conv bias / FC W / FC bias | 0x30210001 / 0x30210002 / 0x30210003 / 0x30210004 |
| MLP input, batch1/13 cùng stream | 0x30220001 |
| CNN input | 0x30220002 |

| Layer hidden | M0 | S | Hệ số exact | sx / sw / sy |
|---|---:|---:|---|---|
| MLP FC1 | 1 073 741 824 | 39 | 1/512 | 1 / 1 / 512 |
| CNN Conv1 | 1 073 741 824 | 37 | 1/128 | 1 / 1 / 128 |

Final weight scale=1; logits scale512 cho MLP và128 cho CNN. Đây là tham số fixture được pin trong phạm vi synthetic đã chốt, không phải learned calibration. Chúng thỏa ratio sx*sw/sy bằng M0/2^S chính xác. Generator kiểm trước tiêu chí cố định: ReLU có cả zero/nonzero, ≥4 giá trị phân biệt; số quant values ở -128/127 <1/4 tổng. Không tự tune coefficients để làm regression pass.

## Cách triển khai và phạm vi

Golden operators Python độc lập dùng division/remainder cho rounding; chỉ reuse GEMM độc lập P3-01. CPU path là C11 scalar thật, build host GCC và gọi qua ctypes; không gọi toán tử golden. Chỉ schema/serialization/constant profile và dữ liệu input được dùng chung. Từng raw/biased/rounded/INT8/ReLU/pool/flatten/logit/argmax đều có shape/dtype và byte expected.

Live dùng trực tiếp Controller/CSRController/TileWave/DMASession/ImageMemory hiện có. Không thêm FSM/DMA fake, không nạp golden C vào DDR hoặc inject completion thành công. NPU raw C thực → unpack riêng → C11 CPU ops → pack input job kế tiếp. Opcode/error local CPU API không phải mã lỗi CSR ABI mới.

Host C11 không chứng minh firmware CVA6, fences/cache/IRQ hoặc hiệu năng. Float diagnostics chỉ so với dequantized synthetic network, không quyết định integer PASS hoặc classification accuracy. VP/RTL/SoC/FPGA vẫn OPEN.
