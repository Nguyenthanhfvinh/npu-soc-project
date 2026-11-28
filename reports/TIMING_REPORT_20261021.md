**Báo cáo timing NPU V0 — VCU118, ngày 21/10/2026**

**Kết luận: chưa đạt setup timing tại 100 MHz.** Kết quả tốt hơn là attempt02:
WNS **−0,207 ns**, TNS **−40,448 ns**, 334 endpoint vi phạm setup. Hold,
pulse width, routing và DRC đạt trong phạm vi constraint của wrapper.

Báo cáo này tổng hợp kết quả đã chạy; không chạy lại synthesis, route hoặc
regression. Đã đối chiếu SHA-256 của năm báo cáo nguồn và toàn bộ input
implementation attempt02 với record đã lưu trước khi viết bản tổng hợp.

**Cấu hình và phạm vi đo**

| Mục | Giá trị |
| --- | --- |
| Tool | Vivado 2025.1, Windows, gọi qua runner WSL |
| Thiết kế | `npu_platform_wrapper` |
| Device | `xcvu9p-flga2104-2L-e` |
| Trạng thái netlist | Routed; standalone out-of-context |
| Clock | `npu_clk`, 100 MHz, period 10,000 ns |
| Waveform | Cạnh lên 0,000 ns; cạnh xuống 5,000 ns |
| Boundary input/output delay | 1,000 ns; cùng giá trị min/max |
| Reset ngoài | `rst_ni` được khai báo false-path |
| Analysis | Slow/Fast corners, max/min delay |
| Thời điểm báo cáo attempt02 | 21/10/2026, 18:41:44 giờ Bangkok |

Các số thập phân trong bản tổng hợp dùng dấu phẩy. Báo cáo Vivado gốc dùng
dấu chấm; giá trị số không thay đổi.

**Kết quả timing sau route — attempt02 được giữ lại**

| Kiểm tra | Worst slack | Tổng slack âm | Endpoint vi phạm | Kết quả |
| --- | ---: | ---: | ---: | --- |
| Setup | −0,207 ns | −40,448 ns | 334 | **FAIL** |
| Hold | +0,043 ns | 0,000 ns | 0 | PASS |
| Pulse width | +4,458 ns | 0,000 ns | 0 | PASS |

Design Timing Summary ghi 17 719 endpoint cho kiểm tra setup/hold và 6 061
endpoint cho pulse width. Đây là số endpoint trong report, không phải số lỗi
chức năng độc lập. Vivado kết luận: `Timing constraints are not met.`

**Đường setup chậm nhất**

```text
Source:      core/csr/cfg_q_reg[7][15]/C
Destination: core/csr/a_o_reg[20]/CE
Clock:       npu_clk -> npu_clk
Path type:   Setup, Max at Slow Process Corner
```

| Thành phần | Giá trị |
| --- | ---: |
| Requirement | 10,000 ns |
| Data path delay | 10,102 ns |
| Logic delay | 6,236 ns — 61,730% |
| Routing delay | 3,866 ns — 38,270% |
| Logic levels | 33 |
| Clock path skew | −0,010 ns |
| Clock uncertainty | 0,035 ns |
| Slack cuối cùng | **−0,207 ns** |

Đường đi qua logic validation CSR và tới clock-enable của thanh ghi snapshot
địa chỉ A. Slack cuối cùng bao gồm các thành phần timing của launch/capture;
không chỉ là phép trừ period với data path delay.

**Đối chiếu hai lượt route**

| Lượt | Cách chạy | WNS | TNS | Setup endpoint lỗi | WHS |
| --- | --- | ---: | ---: | ---: | ---: |
| attempt02 | Synthesis → opt → place → phys_opt → route | **−0,207 ns** | **−40,448 ns** | **334** | +0,043 ns |
| attempt03 | Mở checkpoint attempt02 → post-route `phys_opt_design -directive Explore` → `route_design -directive Explore` | −0,249 ns | −54,959 ns | 347 | +0,043 ns |

Chọn attempt02 vì setup tốt hơn. Attempt03 không khép được timing và không
được dùng để tuyên bố đạt 100 MHz. Hai lượt giữ nguyên RTL/firmware và yêu cầu
clock/boundary; không thêm false-path hoặc multicycle để bỏ qua lỗi setup.

**Routing, coverage và DRC**

| Mục | Kết quả |
| --- | ---: |
| Routable nets | 16 500 |
| Fully routed nets | 16 500 |
| Nets có routing error | 0 |
| DRC error | 0 |
| Register/latch pins thiếu clock | 0 |
| Internal endpoints thiếu constraint max delay | 0 |
| Combinational loops / latch loops | 0 / 0 |
| Output ports thiếu output delay | 0 |

`check_timing` ghi một mục `no_input_delay`: `rst_ni` không đặt input delay
vì có false-path được khai báo. Không có input dữ liệu thiếu input delay.
DRC của flow out-of-context không bao phủ mọi kiểm tra connectivity ở top-level.

**Tài nguyên wrapper sau route**

| Loại | Số lượng |
| --- | ---: |
| LUT | 11 216 |
| FF | 6 055 |
| DSP | 23 |
| RAMB36E2 | 3 |

Số liệu lấy từ hàng top trong `report_utilization -hierarchical`. Các count
theo prefix trong JSON Tcl attempt02 có thể gồm cell nội bộ, đặc biệt ở DSP;
không dùng các count đó thay số macro vật lý trong bảng trên.

**Cảnh báo và giới hạn còn mở**

- Methodology: 32 cảnh báo asynchronous driver, 21 wide multiplier,
  755 cảnh báo cùng min/max delay tại IO. Đây là cảnh báo cần review,
  không được diễn giải thành DRC error.
- Vivado cảnh báo `HD.CLK_SRC`: clock source/buffer ngoài chưa pin theo
  placement của full SoC. Các kết quả setup/hold ở đây phụ thuộc phạm vi OOC
  và boundary delay đã nêu.
- Chưa có full-Cheshire place/route, clock/pin/DDR board, bitstream hoặc
  đo trên VCU118. Chưa có physical sign-off.

Ưu tiên tiếp theo là rút ngắn đường validation CSR, giữ đúng ABI và quy tắc
acceptance/error precedence. Sau thay đổi RTL cần chạy lại các regression
chịu ảnh hưởng và synthesis/place-route; chưa có bản sửa timing được xác nhận
trong báo cáo này.

**Báo cáo và bằng chứng gốc**

- [Vivado timing attempt02](vcu118_20261021/attempt02/timing.txt)
- [Vivado timing attempt03](vcu118_20261021/attempt03/timing.txt)
- [Route status](vcu118_20261021/attempt02/route_status.txt)
- [DRC](vcu118_20261021/attempt02/drc.txt)
- [Methodology](vcu118_20261021/attempt02/methodology.txt)
- [Routed utilization](vcu118_20261021/attempt02/routed_utilization.txt)
- [Constraints](vcu118_20261021/attempt02/constraints.xdc)
- [Structured verification record](vcu118_20261021/verification.json)
- [Routed checkpoint attempt02](vcu118_20261021/attempt02/npu_platform_routed.dcp)

Bản tổng hợp chỉ phục vụ đọc kết quả; record và artifact gốc tiếp tục là
nguồn bằng chứng. Không sửa source, manifest, audit hoặc record thực thi.
