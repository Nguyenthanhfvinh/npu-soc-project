# Nhánh ASIC cho IP NPU V0

<!-- CURRENT_20261118 -->
**Hiện hành 18/11/2026:** [kết quả và record R2 + ZedBoard](../PROJECT_STATUS_REPORT.md).
R2 toàn SoC VCU118 WNS +0,066 ns, hold +0,011 ns, DRC/blackbox 0, CPU gate đúng candidate PASS (chưa bitstream VCU118); Wrapper OOC +1,209/+0,028 ns.
Nhánh [ZedBoard Zynq-7020 PS+PL 100 MHz](../fpga/zedboard/README.md) đạt setup +0,269 ns, hold +0,029 ns, DRC 0, đã xuất `.bit`/`.xsa`/`.elf` (chờ log JTAG thực tế).
ASIC R2 128 800 cell; extracted TT +5,412118462/+0,001536882 ns; DRC 0; EQY/PDR
648/648 partition PASS; slow setup −5,909521040 ns, fast hold −0,038408888 ns OPEN (chưa foundry sign-off).
Các diễn biến và số R1/tháng 10 bên dưới là lịch sử; tên lượt floorplan `r2` tháng 10 không chỉ revision ping-pong R2.

Nhánh này triển khai riêng block NPU trên thư viện **Nangate45 typical** để
đánh giá khả thi ASIC. Các stage có record thực thi, log và hash riêng trong
`reports/`. Kết quả mới nhất ở [bảng trạng thái](reports/STATUS.md).

**Cập nhật 30/10/2026:** fresh rebuild V4 đã route lại, legalize đủ 26 diode,
extracted TT đạt chu kỳ 10 ns, xuất GDS và full-chip flat DRC **PASS / 0 marker**.
Setup TT +5,620430502 ns, hold +0,002034872 ns; xem
[bảng trạng thái](reports/STATUS.md) và [lịch sử sửa antenna](reports/ANTENNA_FINDINGS.md).
STA ba Liberty thực trên cùng RC đã đo: SS setup −5,418829094 ns và FF hold
−0,036755239 ns, nên chưa đạt ba corner. Các đoạn mô tả marker và thử repair
bên dưới là lịch sử trước sửa. Phạm vi vẫn là baseline học thuật, chưa sign-off.

Ngày 29/10/2026, người dùng chọn tiếp tục baseline Nangate45 vì chưa có PDK
hoặc bộ công cụ từ trường/lab. Đây là nhánh đánh giá ASIC chạy song song với
các gate FPGA còn mở; phạm vi số học/ABI của NPU V0 được giữ nguyên.

## Phạm vi và lựa chọn ban đầu

- Top: `rtl/npu_asic_top.sv`, giữ ABI 1.0, AXI 48-bit address/64-bit data,
  MMIO và giao thức fence/commit của profile hiện hành.
- Wrapper gọi `npu_platform_wrapper` với `SRAM_TECH=0`. Scratchpad A/B/C
  được tổng hợp thành flip-flop/mux của standard-cell library, tổng dung
  lượng logic R2 2 304 byte (A/B mỗi SRAM hai bank 512 B, C 256 B). Đây chưa phải backend SRAM compiler.
- Clock mục tiêu 10 ns; input/output budget 1 ns; uncertainty 0,1 ns;
  output load 0,005 pF. Đây là giả định khám phá ban đầu.
- Timing mode là functional steady-state, `rst_ni=1`. Reset release,
  recovery/removal và test mode phải có gate riêng trước sign-off.
- Nangate45 là nền tảng học thuật cho đánh giá; chưa chọn foundry/PDK
  chế tạo. Kết quả không được ghi thành chip 45 nm đã chế tạo hoặc sẵn sàng tapeout.
- Boundary fence/idle/commit phải do endpoint đáng tin cậy cung cấp.
  Testbench dùng commit fence RTL hiện có; không giả lập ACK bằng hằng 1.

Các nguồn P0–P4 và record FPGA được giữ nguyên. Corpus được gọi từ nhánh
ASIC; log/build mới nằm trong `asic/`. Suite HAL gốc còn ghi UNISIM trong
trường `scope` của kết quả con; record cha `rtl.json` xác định chính xác
wrapper TECH=0 và danh sách nguồn thực sự được biên dịch. DUT ASIC không
biên dịch mô hình RAMB36E2.

## Chạy lại trong WSL/Linux

Môi trường đã thực thi: WSL Ubuntu 26.04.1, Python 3.14, Yosys 0.52,
Verilator 5.032; OpenROAD và KLayout được giải nén riêng trong workspace.
Bootstrap KLayout native hiện chọn package Ubuntu `resolute` tương ứng
môi trường này. Nếu đổi bản Linux, phải chọn runtime phù hợp và chạy lại
các kiểm tra tool; không giả định binary tương thích mọi distribution.

Từ root `NPU_SoC_P0_Starter_Kit`:

```bash
python3 -B asic/bootstrap_nangate.py
python3 -B asic/tools/bootstrap_openroad.py
python3 -B asic/tools/bootstrap_runtime.py
python3 -B asic/tools/check_openroad.py
python3 -B asic/verify_rtl.py
python3 -B asic/synthesize.py
python3 -B asic/verify_gate.py
python3 -B asic/physical.py --route || python3 -B asic/continue_route.py || python3 -B asic/finish_reports.py
python3 -B asic/tools/bootstrap_rcx.py
python3 -B asic/postroute_timing.py
python3 -B asic/audit_constants.py
python3 -B asic/tools/bootstrap_python_layout.py
python3 -B asic/streamout.py
python3 -B asic/tools/bootstrap_layout.py
python3 -B asic/tools/bootstrap_checks.py
python3 -B asic/check_drc.py
python3 -B asic/summarize.py --write
```

Bootstrap tải file từ nguồn upstream chính thức vào thư mục này. Runtime
Ubuntu được đối chiếu SHA-256 của package index và giải nén cục bộ; không
cài package toàn hệ thống. Toolchain OpenROAD được pin ở
`v2.0-17598-ga008522d8`, phù hợp các command đã thực thi trong nhánh này.
Nangate45 được pin theo revision ORFS trong `platform/nangate45/provenance.json`.

OpenROAD đã pin có thể từ chối một net database `zero_` loại GROUND hoàn toàn
không kết nối. `continue_route.py` chỉ nhận đúng lỗi DRT-0305 có record nguồn
khớp, kiểm net không có pin/port/special wire, bỏ net rỗng rồi tiếp tục từ
checkpoint CTS; không xóa net nguồn hay net tín hiệu đang kết nối. Lượt ban
đầu và hash checkpoint được giữ làm nguồn của lượt tiếp tục. Lần triển khai
đầu tiên dùng `finish_route.py`; helper `continue_route.py` hỗ trợ lưu các
lượt tái lập tiếp theo vào archive có tên theo hash.

OpenSTA trong binary đã pin dùng `report_checks -group_count`, trong khi driver
P&R đầu tiên dùng tên tùy chọn không được hỗ trợ. Route đã thực sự hoàn tất và
ghi ODB/DEF trước lỗi in báo cáo. `seal_physical.py` phục hồi báo cáo của lượt
đầu; `finish_reports.py` là helper tái lập với archive theo hash. Chúng chỉ
nhận đúng lỗi STA-0563 sau dòng `Complete detail routing` và số vi phạm cuối
bằng 0; giữ nguyên return code lỗi của execution gốc, chạy lệnh phân tích mới
và không chạy lại routing. Record cuối phân biệt ký sinh ước lượng ở bước này
với SPEF được trích trong `postroute_timing.py`.

GDS được stream bằng Python wheel KLayout chính thức, có hash riêng. DRC dùng
KLayout batch của bản Ubuntu tương ứng, runtime vẫn nằm trong workspace.
`check_drc.py` trả mã khác 0 nếu có marker; phải đọc báo cáo, không bỏ qua lỗi.

Runset FreePDK45 gốc dùng chế độ `deep`; lần chạy trên GDS NPU đã chạm timeout
2 giờ ở bước ghép vùng phân cấp và được lưu tại
`reports/archive_drc_deep_timeout_20261029/`. Timeout không đồng nghĩa với có
vi phạm. Lượt tiếp theo dùng file `FreePDK45_flat.lydrc`, chỉ đổi `deep` thành
`flat` để đánh giá toàn bộ hình học phẳng của top, giữ nguyên các rule và
không dùng tile. Negative control của deck flat cũng đã bắt được dây vi phạm
mẫu. Lượt full-chip flat hoàn tất trong 11 phút 02 giây với 3 marker antenna:
2 marker METAL5 trên `clk_i`, 1 marker METAL6 trên `rvalid_i`. Xem
[`reports/ANTENNA_FINDINGS.md`](reports/ANTENNA_FINDINGS.md), record
[`reports/drc.json`](reports/drc.json) và report
[`reports/npu_asic_drc_flat.lyrdb`](reports/npu_asic_drc_flat.lyrdb).

Đã thử `repair_antennas` trên database tách biệt. Technology LEF không có
antenna ratio/area cho net và layer; OpenROAD báo 0 vi phạm, rồi từ chối diode
`ANTENNA_X1/A` vì `ANTENNADIFFAREA=0`. GDS cell thật có vùng
`nplus & active - nwell` 0.0081 µm², nhưng LEF thiếu giá trị này và các metadata
khác cần để kiểm tra antenna đầy đủ. Vì thế chưa dùng metadata tự suy ra để ép
checker qua. Đây là gate mở ở ranh giới IP; cần review với top integration,
pad/ESD và library đích, rồi chạy lại route, streamout và full-chip DRC.

Kiểm tra chỉ đọc bằng chứng đã có:

```bash
python3 -B asic/verify_rtl.py --check
python3 -B asic/synthesize.py --check
python3 -B asic/verify_gate.py --check
python3 -B asic/physical.py --check
python3 -B asic/postroute_timing.py --check
python3 -B asic/streamout.py --check
python3 -B asic/check_drc.py --check
```

`--check` xác nhận trạng thái và hash, không tạo lượt simulation/P&R mới.
Record stage PASS nghĩa là bước đó thực thi xong và đạt kiểm tra của stage.
Đối với physical, phải đọc thêm `timing_met` và phạm vi ký sinh/corner;
`physical_signoff` vẫn false.

## Bằng chứng của từng stage

| Record | Phạm vi |
| --- | --- |
| `reports/rtl.json` | Wrapper ASIC TECH=0; 20 vector, 7 reject, 2 recovery, 200 mạng/400 GEMM mỗi mode thường và `-O`; assertion ở RTL được bật |
| `reports/synthesis.json` | Standard-cell netlist của toàn block; kiểm không còn generic cell hoặc primitive FPGA; cell area theo Liberty |
| `reports/gate.json` | Netlist đã map, functional cell model từ Liberty; 20 vector, 7 reject, 2 recovery mỗi mode; zero-delay, không phải LEC hoặc SDF |
| `reports/physical.json` | Floorplan/PDN/placement/CTS/routing theo stage thực chạy; timing với giả định được ghi; chưa sign-off |
| `reports/postroute_timing.json` | OpenRCX SPEF từ routed ODB; timing corner typical với propagated clock; chưa multi-corner/reset sign-off |
| `reports/streamout.json` | GDS từ routed DEF và GDS standard cell thật, kiểm không thiếu cell và đọc lại top đúng; không phải LVS |
| `reports/drc.json` | Số marker thực tế từ deck DRC FreePDK45 đã pin; flat full-chip có 3 antenna marker, nên gate DRC còn mở |
| `reports/constant_endpoints.json` | Đối chiếu endpoint STA không có timing với các tie cell và buffer/inverter trong netlist vật lý; không giả định tín hiệu chưa biết là hằng |

## Các gate để tiến tới ASIC IP hoàn chỉnh

1. Chọn PDK/foundry và library/corner chính thức. Giữ Nangate45 làm baseline
   so sánh, không dùng số liệu của nó thay thế công nghệ đích.
2. Chọn backend memory. Nếu dùng SRAM, phải có Verilog, Liberty, LEF/GDS,
   nguồn và license tương ứng; kiểm một-edge synchronous read, CE hold,
   write mask và quy tắc collision. Không dùng fakeram để kết luận khả năng chế tạo.
3. Bổ sung lint, CDC/RDC, reset recovery/removal và kiểm constraints coverage.
   Khi sửa reset/pipeline phải chạy lại functional corpus và kiểm tương đương.
4. Chứng minh tương đương RTL–netlist với phạm vi đầy đủ hoặc ghi rõ partition/
   assumption; directed gate replay hiện tại chưa thay thế được bước này.
5. Thiết kế scan/test clock/reset và memory test; chạy ATPG, báo cáo coverage,
   untestable faults và overhead. Regression phần mềm không thay cho DFT.
6. Đóng timing đa mode/đa corner sau extracted RC; kiểm slew/capacitance,
   antenna, nguồn IR/EM, DRC/LVS và GDS với deck/tool được chấp nhận.
7. Đánh giá power với activity từ workload và giả định PVT rõ ràng. Power
   mặc định của tool chỉ là ước lượng, không phải đo silicon hoặc workload PPA.

Chip SoC hoàn chỉnh còn cần pad/ESD, clock/nguồn, boot/test interface, SRAM CPU
và controller/PHY bộ nhớ phù hợp công nghệ; DDR4 MIG của FPGA không phải PHY ASIC.

## Nguồn công cụ

- [OpenROAD Flow](https://openroad-flow-scripts.readthedocs.io/en/latest/mainREADME.html)
- [Nangate45 platform](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/7bf5a814e47c54ec6c64692b464d398184d99891/flow/platforms/nangate45)
- [OpenROAD release đã dùng](https://github.com/Precision-Innovations/OpenROAD/releases/tag/2024-12-14)
- [DFT trong OpenROAD](https://openroad.readthedocs.io/en/latest/main/src/dft/README.html)

Giấy phép Nangate được giữ tại `platform/nangate45/LICENSE`; package runtime
giữ copyright/license trong cây `toolchain/runtime/root/usr/share/doc/`.
