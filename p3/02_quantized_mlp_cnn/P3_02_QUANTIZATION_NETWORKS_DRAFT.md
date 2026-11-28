# P3-02 — Quy tắc quantization và mạng mẫu V0

**BẢN LƯU LỊCH SỬ DRAFT R0-review.** Ngày review: 18/10/2026. Nguồn: bản nháp đề xuất của người dùng. Tại thời điểm bản nháp này được ghi, profile chưa được chốt và chưa có implementation. Sau đó người dùng đã chốt profile review và synthetic + LCG32; trạng thái/contract đang dùng ở [APPROVED_CONTRACT.md](APPROVED_CONTRACT.md). Các ô trống và câu chờ chốt bên dưới được giữ như lịch sử, không mô tả trạng thái implementation hiện tại.

Phạm vi: CPU-side và golden integer quanh lõi GEMM raw INT32 hiện có. Không đổi ABI 1.0, packing/stage contract hoặc tập INT8 đầy đủ của core. Các giới hạn weights dưới đây chỉ áp dụng profile mạng P3-02.

## 1. Quyết định quantization đề xuất

| ID | Vấn đề | Đề xuất sau làm rõ | Chốt? |
|---|---|---|---|
| Q-01 | Zero-point | 0 cho input, weights, activations và output INT8 | ☐ |
| Q-02 | Scale | Per-tensor activation/weights ở V0; một cặp `(M0,S)` cho mỗi layer có output requant INT8 | ☐ |
| Q-03 | Weights | Đối xứng `[-127,127]`, không nhận `-128` trong artifact mạng; core/P3-01 vẫn hỗ trợ signed INT8 đầy đủ | ☐ |
| Q-04 | Activations | Built-in integer INT8 `[-128,127]`; ReLU output vẫn là INT8, giá trị `0..127` | ☐ |
| Q-05 | Bias | Vector INT32 theo output channel, scale `s_x*s_w`, broadcast qua hàng M; cộng trước requant | ☐ |
| Q-06 | Chống tràn | **`abs(bias) <= 2^30`**, không chỉ `bias <= 2^30`. Tính `t=acc_raw+bias` trong INT64 rồi kiểm `abs(t)<2^31`; không wrap và không dựa vào Python `assert` | ☐ |
| Q-07 | Hệ số | M0 built-in integer, `2^30 <= M0 < 2^31`; S built-in integer, `31 <= S <= 62`; `M=M0/2^S` | ☐ |
| Q-08 | Nguồn chuẩn | `(M0,S)` ghi trong artifact là authoritative cho bit-exact. Nếu lưu scale, dùng Fraction/rational metadata; không tính lại hệ số từ float khi inference | ☐ |
| Q-09 | Requant | `p=t*M0` trong INT64, `y=sat8(round_shift(p,S))`; validate bounds trước phép toán phụ thuộc chúng | ☐ |
| Q-10 | Rounding | Half away from zero, đối xứng dấu, định nghĩa ở mục 2. Half-up là lựa chọn khác và chưa được chốt thay thế | ☐ |
| Q-11 | Saturation | Kẹp sau rounding về `[-128,127]`, không có saturation ở bias addition | ☐ |
| Q-12 | ReLU | Sau requant: `max(0,y)`; không đổi sang UINT8 | ☐ |
| Q-13 | Layer INT8 output | GEMM → +bias → requant → ReLU nếu graph có → pool nếu graph có | ☐ |
| Q-14 | Layer logits cuối | **Ngoại lệ của Q-13:** GEMM → +bias → giữ INT32; không requant/ReLU/pool. Argmax riêng mỗi sample, tie lấy index nhỏ nhất | ☐ |
| Q-15 | Input | Artifact INT8 là đầu vào inference trực tiếp, không quantize lại. Adapter pixel riêng nhận integer `0..255`, trả `pixel >> 1` (`0..127`); input sai miền/kiểu bị từ chối | ☐ |

Mọi phép kiểm kiểu phải loại bool và số float ở đường integer. Policy `abs(t)<2^31` của Q-06 là miền đối xứng chặt hơn toàn miền INT32 (loại `-2^31`); với bound bias/profile ở trên, giá trị đó không thể sinh từ input hợp lệ. Nếu muốn API cộng bias hỗ trợ toàn miền INT32, đó phải là một chỉnh sửa được chốt rõ thay cho policy này.

## 2. Số học bit-exact và bounds

Định nghĩa đề xuất, với `p` là INT64 trong miền đã kiểm và S trong Q-07:

```text
half = 1 << (S - 1)
if p >= 0:
    result = (p + half) >> S
else:
    result = -((-p + half) >> S)
```

Đường C-like phải nhân/nâng kiểu sang INT64 trước khi cộng/nhân; tạo hằng shift bằng kiểu INT64; không dịch phải số âm để thay công thức trên. Cả `-p` và phép cộng half an toàn dưới bounds đã nêu. Các kiểm tra contract phải còn hoạt động với Python `-O`.

Với weights Q-03, `K<=4096`:

```text
abs(acc_raw) <= 4096*128*127 = 66 584 576 < 2^26
abs(t) <= 66 584 576 + 2^30 = 1 140 326 400 < 2^31
abs(p) <= 1 140 326 400*(2^31-1)
       = 2 448 832 296 242 380 800 < 2^62
half <= 2^61
abs(p)+half < 2^63
```

Miền biểu diễn chính xác của Q-07 là **`2^-32 <= M <= 1-2^-31`**, là các điểm rời rạc `M0/2^S`, không phải mọi rational trong khoảng. Không biểu diễn hệ số 0, 1 hoặc >1. Artifact yêu cầu hệ số ngoài miền phải bị từ chối hoặc sửa profile trước; không clip hay ngầm dùng left shift. Nếu muốn hỗ trợ hệ số lớn hơn/nhỏ hơn, cần chốt lại miền S, overflow proof và vectors.

Rational scales tham khảo nếu có phải chỉ rõ quan hệ `ratio=s_x*s_w/s_y` cho layer requant. Artifact cần phân biệt ratio mong muốn và hệ số thực thi `M0/2^S`, ghi quy tắc chọn/tolerance nếu có. INT32 logits cuối có scale `s_x*s_w`, không cần cặp requant. Golden integer/live chỉ dùng cặp thực thi đã lưu.

## 3. Graph mạng đề xuất

### CNN batch 1

| Layer | Tensor / thao tác | GEMM M × N × K |
|---|---|---|
| Input | `1x28x28x1` INT8 NHWC | — |
| Conv1 | Kernel 3x3, stride 1, valid, 1→8; raw output `26x26x8` | `676x8x9` |
| CPU postprocess | Bias → requant → ReLU, giữ NHWC `26x26x8` | — |
| Max pool | 2x2, stride 2, valid, riêng từng channel → `13x13x8` | — |
| Flatten/FC | Flatten NHWC, 10 logits INT32 sau bias | `1x10x1352` |

`28-3+1=26`, `26^2=676`, `13*13*8=1352`.

### MLP có tails

| Layer | Batch 1 | Biến thể batch 13 | Postprocess |
|---|---|---|---|
| FC1 | `1x100x784` | `13x100x784` | Bias → requant → ReLU |
| FC2 | `1x10x100` | `13x10x100` | Bias → logits INT32 → argmax |

Hidden=100 là **workload P3-02 mới**, khác MLP hidden=128 đã dùng trong P1-05. Không ghi đè CSV/JSON hoặc dùng lại cycle sum của hidden=128 cho graph mới. Batch 13 cần samples khác nhau để quan sát lỗi row order/M tail; không chỉ lặp một sample giống nhau.

Tất cả job đề xuất nằm trong action cap V0:

| Job | T | Q | Actions `T*(3Q+2)` |
|---|---:|---:|---:|
| CNN Conv `676x8x9` | 85 | 1 | 425 |
| CNN FC `1x10x1352` | 2 | 22 | 136 |
| MLP FC1 `1x100x784` | 13 | 13 | 533 |
| MLP FC2 `1x10x100` | 2 | 2 | 16 |
| MLP FC1 batch `13x100x784` | 26 | 13 | 1 066 |
| MLP FC2 batch `13x10x100` | 4 | 2 | 32 |

Đây là kiểm tra công thức/giới hạn, chưa phải số job đã chạy hoặc kết quả cycle/inference.

## 4. Layout và chuyển tensor

- Activations NHWC row-major; conv weights `[Cout][kh][kw][Cin]`.
- A im2col có hàng `(oh,ow)` row-major; cột K theo `(kh,kw,cin)`, cin nhanh nhất. `B[k][n]=W[n][kh][kw][cin]` theo cùng mapping.
- Pool giữ channel, output theo `(oh,ow,c)` NHWC. Flatten sau pool dùng đúng NHWC; FC weights theo cùng thứ tự K.
- CPU chỉ postprocess phần C **logical hợp lệ sau unpack**. Không cộng bias lên packed padding lanes rồi đưa chúng vào tensor kế tiếp.
- Live path: matrix/packing input → GEMM thực qua P2 → actual packed C → unpack → CPU postprocess → tensor INT8 logical → repack làm A layer sau. Không đọc tensor expected để cấp dữ liệu cho layer kế tiếp.
- Mỗi stage chuyển cần so cả shape/layout/dtype và mọi giá trị; raw C, C+bias, rounded/preclip nếu được xuất, INT8 requant, ReLU, pool, flatten và logits được định danh rõ. Argmax batch trả một index/sample.

## 5. Artifacts và dữ liệu tái lập — còn chờ chốt

Mạng mẫu có thể dùng weights tổng hợp nhỏ `[-20,20]` để kiểm chức năng; chưa có trained-model/dataset hoặc accuracy claim. Nếu chọn synthetic, artifact và mọi report phải ghi rõ provenance này. M0/S cố định theo layer được ghi vào artifact, chọn sao cho không toàn zero hoặc toàn saturation; tiêu chí kiểm phân bố phải được định nghĩa trước khi đóng gate.

PRNG hiện vẫn là quyết định mở: bản nháp người dùng đề xuất splitmix64→xorshift64*. Tên thuật toán chưa đủ để tạo byte tái lập: phải chốt seed→state, recurrence/constants, width/wrap, output byte extraction, tensor seed table và thứ tự fill. Một lựa chọn khác là tái dùng LCG32 đã pin trong P3-01; chưa tự đổi sang lựa chọn này.

Artifact sau khi chốt dự kiến gồm:

- Graph/version và provenance synthetic/trained; input INT8, weights, bias, cặp M0/S từng layer requant; scales rational nếu dùng cho diagnostics.
- Binary/JSON cùng C arrays có kiểu/kích thước rõ, little-endian ở file binary; seed/PRNG spec và hash.
- Toàn bộ intermediate tensors và logits/argmax expected từ golden; inputs cho live tách biệt expected outputs.
- `--check` kiểm source/spec/artifact freshness, byte reproduction và manifest; không gán PASS cho dữ liệu stale.

## 6. Ca kiểm chứng bắt buộc sau khi chốt

- Rounding half-away: 0, ±1; tie `p=±(2k+1)*2^(S-1)` và sát tie trong **miền p hợp lệ**. Với S=62 không được tạo tie k≥1 rồi coi là input hợp lệ vì vượt bound `abs(p)<2^62`.
- INT8 saturation bất đối xứng: biên output +127/-128, trước/đúng/sau ngưỡng rounding sang +128 hoặc -129. Không coi hai cận là ±127 hay ±128 đối xứng.
- ReLU tại và quanh 0. Pool equal values và toàn âm là unit cases của operator; graph có ReLU trước pool nên case toàn âm ở graph trở thành zero trước khi vào pool.
- Bias 0 và ±2^30; sai kiểu/out-of-range bị từ chối. Raw GEMM cực trị đạt ±66 584 576 theo profile weights, cùng pre-bias/bias-sum bounds.
- Input toàn 0, 127, -128 ở INT8 API; pixel adapter chỉ nhận 0..255. Test riêng không double-quantize artifact INT8.
- im2col và weight reshape có tensor đánh số tọa độ để bắt permutation K; NHWC flatten sau pool có mẫu phân biệt channel/row/column.
- Argmax tie chọn index nhỏ nhất; batch M=13 so từng row/sample.
- So tất cả intermediate tensors ở golden và actual live + CPU path, không chỉ logits/argmax.

Đường input hợp lệ không được ngầm wrap INT32/INT64. Trường hợp invalid input/parameter cần có tiêu chí lỗi rõ, không tạo output được đánh dấu hợp lệ.

## 7. Độc lập triển khai và float diagnostics

Golden layer không import P0/P1/P2, không gọi CPU path; GEMM reuse golden độc lập P3-01. CPU path integer là implementation riêng cho im2col, bias, requant, ReLU, pool, flatten, argmax; không import lại toán tử golden. Có thể dùng chung artifact schema/constants và dữ liệu input, nhưng không dùng chung logic tính expected.

Live GEMM dùng nguyên các model P2 đã cài. CPU output **thực tế** của layer trước là input layer sau. C-like/host C11 verification có thể bổ sung để kiểm semantics INT64 và tránh sai signed shift; chưa có firmware CVA6 được xây hay xác nhận.

Float reference nếu được chọn là **diagnostic tùy chọn**, ngoài đường inference integer và ngoài tiêu chí PASS. Chỉ báo cáo sai số khi có định nghĩa scales, nguồn float weights/input/bias và đơn vị logits nhất quán. Nếu chỉ dequantize synthetic integer artifacts, ghi đúng đó là so sánh với synthetic dequantized network, không phải accuracy/sai số với một trained model gốc. Phạm vi “không dequantize float trong core/CPU inference” không cấm diagnostic này.

## 8. Điều kiện triển khai tiếp

Người giữ spec cần chốt ít nhất Q-02/Q-10/Q-14/Q-15, Q-06 đã sửa trị tuyệt đối, miền Q-07 và graph hidden=100. Đồng thời chốt provenance synthetic/trained và PRNG/tensor seed policy trước khi sinh artifact. Tất cả ô Q vẫn để trống.

Sau đó mới triển khai golden/CPU path/artifact/live regression. Gate PASS sẽ cần bit-exact từng tensor, normal/-O, no-skip và byte/hash freshness. SystemC/TLM VP, RTL, FPGA, cache/IRQ và isolation vật lý vẫn ngoài phạm vi P3-02 này.
