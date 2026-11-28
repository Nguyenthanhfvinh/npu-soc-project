# Ước tính NPU bằng Vivado

Flow này chạy synthesis → opt → place → phys_opt → route cho
`npu_platform_wrapper` trên **VCU118 / xcvu9p-flga2104-2L-e**, clock **100 MHz**.
Bao gồm core NPU, CSR, DMA, isolation wrapper và ba scratchpad RAMB36E2.

Mỗi lượt tạo thư mục `build_YYYYMMDD_HHMMSS` riêng. Khi route và kiểm tra đạt,
`LATEST.txt` trỏ tới lượt mới nhất đã được chấp nhận. Trong đó có:

- `ESTIMATE.md`: bảng LUT, FF, DSP, BRAM, timing và giới hạn phép đo.
- `routed_utilization.txt`, `routed_hierarchy.txt`: tài nguyên sau route.
- `timing.txt`, `setup_paths.txt`, `hold_paths.txt`: setup/hold và đường tới hạn.
- `drc.txt`, `route_status.txt`, `methodology.txt`: kiểm tra vật lý và constraints.
- `power_vectorless.txt`: ước tính công suất với hoạt động mặc định.
- `npu_synth.dcp`, `npu_placed.dcp`, `npu_routed.dcp`: checkpoint để mở trong GUI.
- `project/npu_estimate.xpr`: project nguồn với RTL và constraints.
- `execution.json`: lệnh thực thi, thời gian, số liệu và SHA256 nguồn/kết quả.

Chạy từ workspace `D:\Study\doan2\npu`:

```powershell
# Chạy lại synthesis và implementation mới
.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd
# Mở checkpoint routed cùng bảng tài nguyên/timing trong Vivado GUI
.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd gui
# Kiểm số liệu và hash, không chạy lại synthesis
.\NPU_SoC_P0_Starter_Kit\demos\vivado_estimate\run.cmd check
```

Vivado mặc định ở `C:\Xilinx\2025.1\Vivado\bin\vivado.bat`, Python dùng bản
có trong PATH. Khi mở GUI, chọn Device để xem placement/routing, Netlist để
xem hierarchy/schematic, hoặc Reports để xem Utilization và Timing.

Đây là triển khai **NPU riêng ở chế độ out-of-context**. I/O budget giả định
1 ns, không gán pin board. Chưa bao gồm CVA6, AXI fabric toàn SoC, DDR4 MIG
và clock generator. Không xuất/nạp bitstream. Số LUT dùng hàng `CLB LUTs`
trong report_utilization, không dùng tổng số primitive có tên bắt đầu bằng LUT.

64 PE không đồng nghĩa với 64 DSP: Vivado tự chọn LUT/DSP cho phép toán.
Xem `routed_hierarchy.txt` để biết khối nào dùng DSP hoặc LUT.

Lượt 03/11/2026 đã route đủ 15.225/15.225 net, setup WNS +0,885 ns,
hold WHS +0,027 ns, pulse-width slack +4,458 ns, DRC error và blackbox đều 0.
Không có register thiếu clock hoặc internal endpoint thiếu constraint.
Vivado vẫn giữ các warning về HD.CLK_SRC trong chế độ OOC, IO min/max budget
giống nhau và cơ hội pipeline DSP. Đây không phải nghiệm thu timing tại ranh
giới SoC thực; các cảnh báo nằm nguyên trong log/methodology report.

Report công suất sử dụng ước tính vectorless; device static power thuộc cả
chip FPGA. Không diễn giải total power của report thành công suất riêng NPU
hoặc lượng công suất tăng thêm khi bật NPU. Muốn ước tính theo workload cần
activity phù hợp và muốn xác nhận thực tế cần đo trên bo.

Để đánh giá phần tăng thêm trong thiết kế đã tích hợp, báo cáo toàn SoC
[ngày 02/11/2026](../../fpga/vcu118/reports/closure_queue_locality_verified_20261102_utilization.txt)
ghi toàn SoC 164.246 LUT / 114.367 FF, trong đó hierarchy attachment NPU
12.523 LUT / 5.946 FF / 7 DSP / 3 RAMB36. Đây là kết quả đã có từ lượt
toàn SoC, khác với lượt NPU riêng mới chạy. Không phải phép trừ giữa hai
build CPU-only và CPU+NPU độc lập.

Phép đo tăng tốc firmware đã chạy nằm tại
[demo CPU và NPU](../npu_speedup/README.md). Không suy tốc độ CPU+NPU từ
timing của riêng NPU; performance end-to-end còn chịu chi phí CPU/packing/DDR.
