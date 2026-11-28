# Phạm vi nghiệm thu sau khi hoàn tất trên máy

Người dùng xác nhận ngày 30/10/2026 chưa có bo VCU118 hoặc PDK/tool ASIC
chính thức. Các record mô phỏng, implementation và baseline học thuật phải
giữ đúng phạm vi này.

| Mục | Điều kiện và đầu vào để nghiệm thu tiếp |
| --- | --- |
| VCU118 thực tế | Bo có nguồn/clock/JTAG phù hợp; bitstream đã qua gate; ELF cùng fixture; kiểm clock lock, MIG calibration, CSR/DMA/IRQ và suy luận trên bo |
| DDR isolation/recovery vật lý | Hợp đồng reset/retirement/commit và response suppression tại MIG/DDR endpoint; chứng minh không còn late write/response trước khi giải phóng buffer |
| Hiệu năng hệ thống | Workload/packing/CPU operators thống nhất, CPU-only baseline cùng phạm vi, timer/counter và quy trình đo bandwidth/latency/power; tách simulation khỏi phép đo bo |
| Công nghệ ASIC đích | PDK/library/corner được phép dùng, technology/cell LEF và GDS, RC extraction rules và constraints theo môi trường tích hợp |
| Sign-off | DRC/LVS/antenna decks, schematic/CDL/SPICE và pad/ESD contract tương thích; multi-corner/reset/test-mode STA, IR/EM theo nguồn/công suất đã xác định |
| DFT và memory test | Quyết định test architecture, scan/test cell và protocol, ATPG/memory-test flow phù hợp công nghệ đích |
| SRAM nếu chọn macro | Verilog, Liberty, LEF/GDS và license; xác nhận synchronous read, CE hold, byte mask và collision semantics. Baseline hiện tại dùng standard-cell memory |

Nền tảng ORFS được pin ở revision
`7bf5a814e47c54ec6c64692b464d398184d99891` cung cấp một standard-cell Liberty
`NangateOpenCellLibrary_typical.lib` trong
[thư mục library của revision đó](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/7bf5a814e47c54ec6c64692b464d398184d99891/flow/platforms/nangate45/lib).
Các file `fakeram45_*` cùng thư mục là reference model. SRAM chế tạo cần bộ
model/library đã qualification; multi-corner sign-off cần Liberty/RC corner
có provenance và qualification tương ứng.

Đợt 30/10 bổ sung ba Liberty TT/SS/FF thực từ bộ test Nangate45 của
OpenROAD, pin từng Git blob và SHA-256 trong
`asic/toolchain/nangate45_corners/provenance.json`. Bộ model kiểm cell/pin,
logic/sequential declarations và nhiệt độ/điện áp; TT tương thích chính xác
với characterization chuẩn sau khi bỏ đúng TAPCELL vật lý không dùng.
Ba điểm là TT 1,10 V/25 °C, SS 0,95 V/125 °C, FF 1,25 V/0 °C.
`asic/check_pvt.py` đo lại cùng routed netlist trên ba Liberty và cùng SPEF.
Model PASS không thay thế STA PASS; kết quả timing lấy từ `asic/reports/pvt.json`
khi lượt thực thi hoàn tất. Cùng RC và steady-state functional mode chưa
đủ cho multi-RC/multi-mode hoặc foundry qualification.

Mọi chứng minh equivalence phải đọc cùng giả định và mô hình undef/reset.
Kết quả mapping không thay thế initial/reset synchronization hoặc
equivalence của physical ECO/scan.
DRC FreePDK45 học thuật sạch cũng không thay thế foundry sign-off.

Các mục này là điều kiện nghiệm thu tiếp theo. PASS được xác định bằng
execution record, kiểm tra artifact/source và review đúng phạm vi.
