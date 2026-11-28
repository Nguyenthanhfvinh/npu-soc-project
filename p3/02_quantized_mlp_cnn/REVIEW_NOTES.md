# Review bản nháp P3-02

Trạng thái: **bản lưu review trước khi chốt**, không phải hardware sign-off. Đã đối chiếu [P0 V0](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md), [P1-05 workload](../../p1/05_performance_has_review/P1_05_PERFORMANCE_HAS_REVIEW_V0.md), [P3-01 golden](../01_golden_model_vectors/golden_reference.py) và hợp đồng P2. Tại thời điểm review này chưa có implementation; sau đó người dùng đã chốt profile và synthetic + LCG32. Contract và trạng thái hiện tại ở [APPROVED_CONTRACT.md](APPROVED_CONTRACT.md) và [README](README.md).

## Những điểm cần làm rõ trước khi chốt

| Điểm | Kết luận / đề xuất |
|---|---|
| Q-06 `bias <= 2^30` | Thiếu cận âm. Sửa thành `abs(bias)<=2^30`; validate trước khi thực thi. `assert` có thể mất dưới `-O`, nên dùng kiểm tra lỗi tường minh |
| Bound accumulator | Với weight không có -128: bound chính xác `4096*128*127 = 66 584 576`, thấp hơn bound tổng quát của core. Sau bias bound là `1 140 326 400`, vẫn <2^31 |
| Q-07 miền hệ số | Chỉ biểu diễn các điểm `M0/2^S` trong `[2^-32,1-2^-31]`. Không có 0,1 hoặc >1. Cần chấp nhận hạn chế này hoặc sửa profile trước artifacts |
| Q-09/10 an toàn INT64 | Với bound đã chốt, product <2^62; thêm half≤2^61 vẫn <2^63. C-like phải nâng kiểu trước cộng/nhân và không dùng signed-negative shift làm shortcut |
| Q-13 vs Q-14 | Cần ghi rõ layer cuối là ngoại lệ: GEMM+bias→INT32 logits, không áp requant/ReLU/pool |
| Q-15 hai nguồn input | Artifact INT8 vào trực tiếp. Pixel adapter riêng validate0..255 rồi >>1; không áp lại >>1 lên artifact. Test -128 là INT8 test, không phải kết quả pixel adapter |
| Hidden MLP | P1-05 dùng hidden=128; draft mới dùng100. Đây là workload mới hợp lệ, không được tái dùng budget/sum hidden128 như số đo của hidden100 |
| Ties/saturation/pool | Tie phải nằm trong bound p; saturation INT8 có cận +127/-128; negative pool test là operator standalone vì graph có ReLU trước pool |
| PRNG | Chưa pin chính xác splitmix→xorshift seed/state/constants/byte mapping. Tái dùng LCG32 P3-01 là lựa chọn thay thế, chưa quyết định |
| Float scope | Mục float diagnostics và câu “dequantize float để sau” cần thống nhất: optional analysis ngoài inference integer, chỉ có ý nghĩa khi scales/provenance được xác định |
| Trained vs synthetic | Cần ghi nguồn weights/model. Synthetic fixture chứng minh chức năng số học, không chứng minh classification accuracy |

## Kết quả tính giới hạn (không phải test PASS P3-02)

- `abs(raw)<=66 584 576`; `abs(raw+bias)<=1 140 326 400` nếu `abs(bias)<=2^30`.
- Product bound `2 448 832 296 242 380 800 < 2^62`; cộng max half vẫn trong INT64.
- CNN Conv/FC: 425/136 action.
- MLP batch1 FC1/FC2: 533/16 action.
- MLP batch13 FC1/FC2: 1 066/32 action.
- Các shape đều hợp giới hạn kích thước và action cap của V0. Không thực thi network hoặc sinh vector ở lượt review này.

## Đề xuất để người giữ spec chốt

Giữ per-tensor, half-away-from-zero, logits cuối INT32, hai input API phân biệt như draft đã làm rõ. Giữ core signed INT8 đầy đủ; cấm weight -128 chỉ ở validator mạng. Chấp nhận miền hệ số nhỏ hơn1 nếu artifacts đáp ứng; lỗi rõ khi không biểu diễn được. Dùng graph hidden100 như workload mới, không sửa kết quả P1-05.

Provenance weights, PRNG chính xác và hệ số từng layer còn mở. Đề xuất bắt đầu bằng **synthetic functional fixtures** rồi bổ sung trained artifacts riêng; PRNG có thể chọn tái dùng LCG32 đã pin hoặc pin đầy đủ thuật toán mới. Đây vẫn là đề xuất cần xác nhận, không được tự coi đã được chấp thuận.

Các file nguồn, vectors và bằng chứng P3-01/P1/P2 được giữ nguyên. `run_verification.py --check` của P3-01 vẫn PASS trước/sau việc thêm tài liệu draft này; kết quả đó không xác minh P3-02.
