# Lint RTL top ASIC — 30/10/2026

Đã chạy Verilator 5.032 `--lint-only -Wall -Wno-fatal -DSYNTHESIS` trên
toàn bộ `p4/rtl/*.sv` với top `npu_asic_top`. Mã trả về 0, input/tool hash
không đổi; mọi warning được giữ nguyên tại [rtl_lint.log](rtl_lint.log),
command/version inputs trong [RTL_LINT_EXECUTION.json](RTL_LINT_EXECUTION.json).
`-Wno-fatal` cho phép xuất hết warning, không có nghĩa warning được nghiệm thu.

| Warning | Số | Phân loại và phạm vi |
| --- | --- | --- |
| PINCONNECTEMPTY | 40 | Các output monitor/không dùng của wrapper/top và output tùy chọn của RAMB36; không phải input thiếu driver |
| GENUNNAMED | 6 | Generate block chưa đặt tên trong array/skew; vấn đề naming/maintainability |
| UNUSEDSIGNAL | 28 | Tín hiệu hoặc phần bit không được dùng trong cấu hình elaborated này; danh sách vị trí được giữ trong log |
| SYNCASYNCNET | 1 | Reset cũng tham gia enable SRAM: cần qualification reset riêng, chưa đóng bằng lint |

Warning cuối nối tới `npu_scratchpad`: validity/visibility dùng reset bất đồng
bộ, còn `rce_i=ce_i && rst_ni` điều khiển synchronous read của SRAM. Storage
không reset; wrapper chặn write/read khi reset. Đây là hợp đồng hiện tại,
không tự suy ra pulse width hoặc reset release/RDC an toàn ở công nghệ đích.
Không sửa RTL hoặc tắt warning để làm sạch log trong lượt này.

Không có warning latch, multiple-driver, combinational-loop hoặc width trong
lượt chạy cụ thể này. Kết quả chỉ là static lint cho ASIC top TECH=0 dưới
`SYNTHESIS`; không thay functional assertions, formal mapping, lint cấu hình
RAMB36E2 TECH=1, CDC/RDC toàn SoC hoặc nghiệm thu trên bo.

## Lượt mapped wrapper TECH=1 bổ sung

Đã chạy riêng fixture cùng interface với `npu_asic_top`, đổi parameter
SRAM_TECH sang 1 và thêm `glbl` với GSR/GTS=0 đúng mô hình startup tĩnh của
harness HAL hiện có. Fixture sinh ở `asic/build/lint_mapped_fixture.sv`,
không thay RTL/model gốc. Dùng `--timing` như build HAL thực để giữ delay
trong model UNISIM. Hai lỗi setup ban đầu (thiếu `glbl`, thiếu `--timing`)
được lưu riêng, không đổi thành PASS.

Lượt cuối trả mã 0, có **272 warning**, giữ nguyên trong
[rtl_mapped_lint.log](rtl_mapped_lint.log) và
[RTL_MAPPED_LINT_EXECUTION.json](RTL_MAPPED_LINT_EXECUTION.json).
Các warning MULTIDRIVEN ở array `mem`/`memp` thuộc model RAMB36E2 có nhiều
process init/dual-port; các warning width, delay, blocking assignment cũng
phải đọc theo vị trí trong model. Chưa coi mọi warning này là đã waiver.
Scope là elaboration/lint mapped wrapper với startup tĩnh; không phải
kiểm clock/reset/startup hoặc lint toàn Cheshire/DDR PHY.
