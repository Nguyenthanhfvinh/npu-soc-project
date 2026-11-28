# Review constraints và CDC của candidate đã hoàn tất

Phạm vi: checkpoint `closure_queue_postphys_20261030`, các report được tạo
ngày 30/10/2026 và source/XDC đã được execution record của candidate pin.
Đây là review tĩnh; không phải waiver, CDC sign-off hoặc kiểm thử bo.

## Timing coverage

Report timing ghi `no_clock=0`, `unconstrained_internal_endpoints=0`,
`multiple_clock=0`, `loops=0`. Ba cảnh báo I/O còn lại có tên cụ thể:

| Cảnh báo | Port | Source/constraint hiện có | Kết luận |
| --- | --- | --- | --- |
| no_input_delay | `sys_reset` | Top đảo reset active-high, kết hợp VIO/clock-lock rồi đi vào `rstgen`; reset cũng đi đến DRAM wrapper. XDC gán chân và I/O standard | Là tín hiệu reset bất đồng bộ, cần review assertion/deassertion và recovery/removal của từng domain. Không tự gán input delay đồng bộ để xóa cảnh báo |
| no_output_delay | `c0_ddr4_reset_n` | Tín hiệu reset DDR xuất từ MIG; XDC/IP không cung cấp output delay mà check_timing yêu cầu | Cần đối chiếu protocol reset/power-up của MIG, memory và bo thực. Chưa có căn cứ để waive hoặc đặt delay |
| partial_input_delay | `uart_rx_i` | `cheshire.xdc` dùng max delay 70 ns và false path hold cho UART, từ giả định tốc độ tối đa 5 Mb/s; không dùng cặp input delay min/max | Đây là constraint bất đồng bộ đã chủ động chọn. Cần review synchronizer và tốc độ/link thực; cảnh báo không tự chứng minh lỗi chức năng và chưa phải sign-off |

Không thay đổi ba constraint này trong các lượt physical ngày 30/10.
SoC vẫn 10 ns; MIG UI trong report thực là 3,333 ns. Comment cũ trong XDC
ghi 333 MHz và biến MIG_TCK=3 ns là bound max-delay CDC, không được dùng
thay cho chu kỳ clock thực khi đọc STA.

## CDC

Report `report_cdc` sau post-route có các nhóm sau:

| Crossing | Kết quả phân loại tool | Phạm vi kết luận |
| --- | --- | --- |
| SoC → MIG UI | 757 endpoint safe | Bằng chứng cấu trúc nhận diện bởi tool của checkpoint này |
| MIG UI → SoC | 566 endpoint safe | Như trên; chưa kiểm toàn bộ reset/retirement vật lý |
| JTAG → SoC | 794 endpoint: 88 safe, 706 unknown | Chưa được nghiệm thu; clock group bất đồng bộ không chứng minh handshake/data stability |
| SoC → JTAG | 191 endpoint: 18 safe, 173 unknown | Chưa được nghiệm thu; cần review debug protocol và reset CDC |
| SoC → sys_clk | 1 endpoint unsafe, existing false path | Cần xác định endpoint/logic cone bằng detailed CDC report và review reset/VIO/MIG contract; không coi false path là bằng chứng an toàn |

Mười Gray-pointer bus của năm channel MIG được kiểm launch/capture clock,
độ rộng và `ASYNC_REG` bởi `qualify_dma_cdc.tcl`; có bound bus-skew 3 ns.
Report thực của candidate có tổng 14 constraint bus-skew PASS. Các số này
không đóng các nhóm JTAG/unsafe ở trên.

DDR fault recovery tiếp tục giữ `FAULT_HOLD`: attachment chưa có producer
được qualification cho `ddr_fence_ack_i`/`ddr_commit_i`. Không buộc ACK lên 1,
không giải phóng ownership chỉ vì hết timeout hoặc simulation PASS.

## Bằng chứng và điều kiện đóng tiếp

- [Execution và toàn bộ source/artifact hash](../../fpga/vcu118/reports/closure_queue_postphys_20261030_execution.json)
- [Timing và tên port cảnh báo](../../fpga/vcu118/reports/closure_queue_postphys_20261030_timing.txt)
- [CDC summary](../../fpga/vcu118/reports/closure_queue_postphys_20261030_cdc.txt)
- [Bus-skew thực](../../fpga/vcu118/reports/closure_queue_postphys_20261030_bus_skew.txt)
- [BSP và reset/isolation contract](../../fpga/vcu118/bsp/README.md)
- [Đầu vào để qualification ngoài máy](EXTERNAL_QUALIFICATION.md)

Candidate tiếp theo cần report riêng; kết quả trên không được chuyển thành
waiver hoặc acceptance cho checkpoint khác. Nghiệm thu cần detailed CDC/RDC
và constraints review theo đúng cấu hình, cộng kiểm thử reset/clock/JTAG/DDR
trên bo khi có phần cứng.

Đã chuẩn bị helper read-only `fpga/vcu118/inspect_candidate_cdc.py`, dùng
`report_cdc -details -all_checks_per_endpoint`; chưa coi việc thêm helper
là đã chạy inspection. Theo [AMD UG906 2025.1](https://docs.amd.com/r/2025.1-English/ug906-vivado-design-analysis/Running-Report-Clock-Domain-Crossings),
Tcl mặc định chỉ xuất summary, cần `-details` để truy endpoint cụ thể.

## Kết quả inspection thực 30/10/2026

Đã chạy helper trên đúng checkpoint `closure_queue_postphys_20261030`:
[execution](../../fpga/vcu118/reports/cdc_postphys_20261030_execution.json),
[detailed CDC](../../fpga/vcu118/reports/cdc_postphys_20261030_details.txt),
[crossing SoC → sys_clk](../../fpga/vcu118/reports/cdc_postphys_20261030_soc_to_sys.txt).
Inspection trả mã 0, giữ source/checkpoint/hash; không sửa thiết kế hay waiver.

Crossing này có CDC-9 Info (asynchronous reset synchronized with ASYNC_REG)
và CDC-10 Critical (combinational logic before synchronizer), depth 6.
Cả hai cùng tới
`i_dram_wrapper/i_dram/inst/u_ddr4_infrastructure/rst_input_async_reg[0]/PRE`,
được tool phân loại **User Ignored / False Path**. Report che source bằng
`<hidden>`; chưa suy ra startpoint hoặc chứng minh toàn reset cone an toàn.
Kết quả này xác định endpoint MIG reset, không đóng RDC, release/reset
protocol, nhóm JTAG unknown hay qualification trên bo.

Đã chạy tiếp inspection cone chỉ đọc:
[execution](../../fpga/vcu118/reports/reset_cone_postphys_20261030_execution.json),
[cấu trúc fan-in](../../fpga/vcu118/reports/reset_cone_postphys_20261030_structure.txt).
Hai startpoint thực là port `sys_reset` và clock pin của thanh ghi
`i_vio/.../Probe_out_reg[0]` thuộc `clk_100_clkwiz`. Cone gồm LUT2
`i_dram_wrapper/i_dram_i_1` với INIT `4'hE` (OR hai đầu vào), buffer đầu
vào board, thanh ghi VIO và FDPE tầng đầu MIG. Do đó cảnh báo combinational
logic xuất phát từ tổ hợp hai nguồn reset trước PRE. Đây là bằng chứng
cấu trúc trên đúng checkpoint, chưa chứng minh pulse width, reset release,
metastability, hành vi bo hoặc quyền tạo waiver cho IP MIG.

## Kết quả inspection trên checkpoint đạt timing `closure_queue_locality_verified_20261102`

Đã chạy helper chỉ đọc trên đúng checkpoint đã đóng timing và CPU validation
`closure_queue_locality_verified_20261102` (Setup WNS `+0.004 ns`, Hold WHS `+0.010 ns`,
DRC `0`, bus-skew `14/14` PASS):
- [Execution record](../../fpga/vcu118/reports/cdc_verified_20261102_execution.json) (`PASS_INSPECTION_NOT_CDC_SIGNOFF`)
- [Detailed CDC report](../../fpga/vcu118/reports/cdc_verified_20261102_details.txt)
- [Check timing verbose](../../fpga/vcu118/reports/cdc_verified_20261102_check_timing.txt)
- [Crossing SoC → sys_clk](../../fpga/vcu118/reports/cdc_verified_20261102_soc_to_sys.txt)
- [Exceptions summary](../../fpga/vcu118/reports/cdc_verified_20261102_exceptions.txt)

| Hạng mục kiểm tra | `cdc_postphys_20261030` | `cdc_verified_20261102` | Ghi chú |
| --- | ---: | ---: | --- |
| Internal timing checks (9 mục) | 0 | **0** | `no_clock=0`, `unconstrained_internal_endpoints=0`, `loops=0`, `latch_loops=0` |
| Cảnh báo I/O delay | 3 | **3** | `sys_reset` (no_input_delay), `c0_ddr4_reset_n` (no_output_delay), `uart_rx_i` (partial_input_delay) |
| CDC-1 (Critical, 1-bit unknown) | 804 | **804** | Miền `clk_jtag` ↔ `clk_100_clkwiz` (`Asynch Clock Groups`) |
| CDC-3 (Info, 1-bit ASYNC_REG) | 252 | **252** | Đồng bộ chuẩn `ASYNC_REG` |
| CDC-4 (Critical, Multi-bit unknown) | 5 | **5** | Miền JTAG DMI CDC (`Asynch Clock Groups`) |
| CDC-9 (Info, Async reset ASYNC_REG) | 4 | **4** | Reset bất đồng bộ có `ASYNC_REG` |
| CDC-10 (Critical, Comb before sync) | 1 | **1** | `rst_input_async_reg[0]/PRE` (OR giữa `sys_reset` và `VIO`) |
| CDC-15 (Warning, CE-controlled CDC) | 1 322 | **1 297** | Giảm 25 cấu trúc nhờ tối ưu placement/phys_opt; bảo vệ bởi `Max Delay Datapath Only` (1 482 setup endpoints) |

Kết quả xác nhận checkpoint đạt timing `closure_queue_locality_verified_20261102`
giữ nguyên tính toàn vẹn ràng buộc clock nội bộ và giảm nhẹ số lượng cấu trúc
CDC-15 mà không phát sinh bất kỳ nhóm lỗi CDC hay exception mới nào.
