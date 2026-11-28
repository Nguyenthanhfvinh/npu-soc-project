# Rà soát phần việc còn thiếu — 30/10/2026

Đây là kết quả **trước đợt xử lý**. Trạng thái mới nằm tại
[hồ sơ xử lý 30/10/2026](../project_completion_20261030/STATUS.md).
Các lỗi freshness và antenna dưới đây mô tả thời điểm rà soát ban đầu.

Dự án chưa hoàn tất nghiệm thu toàn SoC/FPGA hoặc ASIC. Phần NPU V0 đã có
bằng chứng chức năng RTL, HAL, firmware CVA6 và timing wrapper riêng. Phần
việc lớn còn lại nằm ở tích hợp vật lý, kiểm chứng đúng candidate FPGA,
nhánh ASIC và đồng bộ hồ sơ kiểm chứng.

Đây là rà soát mã nguồn, yêu cầu, tài liệu và record hiện có. Các lệnh
`--check` chỉ xác minh tính toàn vẹn bằng chứng; không phải lần chạy lại
simulation, synthesis, P&R hoặc kiểm thử bo. Lần rà soát có chạy lại 30 test
công cụ báo cáo/chọn candidate FPGA ở mỗi chế độ thường và Python `-O`.
Không khởi động lại công việc Vivado đang tạm dừng.

Phạm vi chính là `NPU_SoC_P0_Starter_Kit`, gồm P0–P4, platform, FPGA, ASIC,
tools và tài liệu. Các checkout Cheshire, Rocket Chip và SCALE-Sim là nguồn
phụ thuộc/tham khảo; rà soát này không thay thế audit độc lập toàn mã upstream.

## 1. Phần đã có bằng chứng và phần chưa đóng

| Hạng mục | Đã có | Còn thiếu để nghiệm thu phạm vi tương ứng |
| --- | --- | --- |
| NPU V0 | INT8 GEMM ra INT32; tile/tail; CSR, DMA, IRQ, lỗi và recovery trong mô phỏng | Không phát hiện TODO/stub chức năng rõ ràng trong phần mã riêng đã quét; tính đúng vẫn giới hạn trong corpus đã ghi |
| RTL/HAL/firmware | Generic RTL, HAL-driven RTL, CPU CVA6/Cheshire; trained MLP/CNN | Kiểm chứng lại đúng biến thể CUT=1 đang dùng trong FPGA; chạy thật trên bo |
| Wrapper NPU FPGA | OOC 100 MHz, WNS +0,885 ns, hold +0,027 ns | Kết quả này không đóng timing toàn SoC |
| Toàn SoC FPGA | Full RTL candidate đã route, DRC/hold/bus-skew có bằng chứng | Setup timing, qualification còn mở; chưa có candidate được chấp nhận để xuất bitstream |
| ASIC NPU | Có record standard-cell synthesis, gate replay, route, GDS và extracted typical-corner STA | Driver P&R đã đổi làm chuỗi physical bị STALE; DRC antenna, LVS, equivalence, multi-corner STA và các gate công nghệ/test/power |
| Hồ sơ | Báo cáo kỹ thuật, HAS Word/PDF và record kiểm chứng | Freshness P2/P3, record FPGA và audit tổng chưa đồng bộ; HAS chưa bao gồm kết quả ASIC mới |

## 2. Các việc cần làm, theo mức ưu tiên

### A. Đồng bộ bằng chứng kiểm chứng — lỗi xác nhận được trong lần rà soát

Các verifier P2-05, P3-01, P3-02 và P3-03 đều trả mã 1 ở cả hai chế độ.
Đối chiếu từng input hash đã lưu cho thấy mỗi record có một file khác hash:
`README.md` ở root. Các input được ghi còn lại khớp. Đây là bằng chứng hồ sơ
bị stale do thay đổi tài liệu; chưa phải bằng chứng phép tính NPU bị sai.

`fpga/vcu118/verify_build.py --check` lỗi `Active attempt scope changed`.
Record tổng còn phản ánh phạm vi của lần chạy đang mở, trong khi
`implementation_progress.json` đã ghi `FINISHED` sau lần người dùng dừng r2.
`tools/csr_width/publish.py --check` lỗi
`Full FPGA build status differs from its record`.

Cần chốt tài liệu, chạy quy trình refresh hợp lệ theo dependency và xuất bản
lại record FPGA/audit/manifest. Không sửa hash hoặc trạng thái PASS bằng tay
để thay thế việc xác minh. Giữ ngày thực thi cũ nếu chỉ kiểm lại bằng chứng.

Bằng chứng: [kết quả lệnh](CHECK_RESULTS.json),
[đối chiếu hash P2/P3](FINGERPRINT_DIFFS.json),
[log FPGA](fpga_vcu118_verify_build.py_opt_0.log),
[log publisher](tools_csr_width_publish.py_opt_0.log).

### B. Đóng setup timing toàn SoC ở 100 MHz

Candidate hoàn tất gần nhất `closure_queue_full` có WNS **−0,394 ns**,
TNS **−695,250 ns**, **5 294 endpoint setup lỗi** tại chu kỳ 10 ns.
Hold +0,006 ns, DRC 0, route 243 397/243 397 net và 14 constraint bus-skew
đạt không làm setup timing trở thành PASS.

Lượt `closure_queue_spread_ui_r2` dừng theo yêu cầu người dùng: returncode
255, giữ checkpoint placed/physopt, không có routed acceptance cuối. Không
được dùng số timing trung gian hoặc kết quả của wrapper NPU để thay thế.

Cần hoàn thành một candidate với setup/hold/DRC/skew và coverage đạt trên
đúng checkpoint. Việc chạy lại Vivado không nằm trong lần kiểm tra này.

Nguồn: [bảng timing hiện hành](../../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md),
[ghi chú tiến độ](../../fpga/vcu118/reports/WORK_IN_PROGRESS.md),
[acceptance full](../../fpga/vcu118/reports/closure_queue_full_acceptance.json).

### C. Chạy bộ chức năng CPU trên đúng candidate CUT=1

`closure_queue_full_execution.json` giữ
`requires_full_soc_validation=true`. Chưa có kết quả CPU/attestation riêng
cho candidate này hoặc candidate tiếp tục được chọn. Bộ CPU baseline đã
PASS không tự động chứng minh biến thể queue CUT=1.

Sau khi candidate đạt gate vật lý, cần chạy `verify_queue_soc.py` với đúng
implementation stage: 223 boot/mode, gồm 200 trained network/mode, thường
và `-O`; đối chiếu SHA source overlay/checkpoint và calibration ELF rồi mới
tạo attestation. Gate chọn bitstream đã có mã để chặn khi thiếu bằng chứng.

Nguồn: [runner CPU candidate](../../fpga/vcu118/verify_queue_soc.py),
[gate xuất bitstream](../../fpga/vcu118/run_bitstream.py),
[attestation](../../fpga/vcu118/attest_queue_soc.py).

### D. Hoàn thiện reset/CDC và isolation DDR4 MIG vật lý

Attachment FPGA nối `ddr_fence_ack_i=0` và `ddr_commit_i=0`.
Do thiếu producer xác nhận commit/retirement/reset trong MIG, physical
isolation chưa được nghiệm thu; FAULT_HOLD giữ ownership/buffer. Đây là
giới hạn được ghi rõ, không thể khắc phục bằng cách buộc ACK lên 1.

Cần hợp đồng reset/retirement/response guard tại endpoint DDR thật và kiểm
không có late write/response sau recovery. BSP hiện không hỗ trợ target
reset extension +0x14 trên MIG build này.

Full candidate đã có `no_clock=0` và internal unconstrained endpoint=0;
không dùng các số 2/63 trong báo cáo tổng cũ làm trạng thái hiện tại.
Coverage vẫn ghi `no_input_delay=1`, `no_output_delay=1`,
`partial_input_delay=1`; cần review constraints I/O và CDC/JTAG/reset board.
Các exception/waiver phải có căn cứ của đúng thiết kế.

Nguồn: [attachment RTL](../../fpga/vcu118/rtl/npu_cheshire_fpga_attach.sv),
[BSP contract](../../fpga/vcu118/bsp/README.md),
[full candidate check](fpga_vcu118_run_full_queue_build.py_opt_0.log).

### E. Bring-up và kiểm thử VCU118

Chưa có execution record xác nhận boot hoặc inference trên bo. Cần một
candidate đã nghiệm thu, bitstream hợp lệ, kiểm clock lock/MIG calibration,
quy trình JTAG/debug loader, ELF cùng fixture, CSR/DMA/PLIC smoke test,
đối chiếu GEMM và MLP/CNN trên bo, cùng thử lỗi/reset phù hợp.

Mô phỏng boot hiện tại dùng direct entry và bỏ qua một số thành phần boot
ROM/LLC tùy chọn. Cần xác nhận đường boot/BSP thực dùng trên bo. Không chỉ
nạp riêng ELF rồi coi là đã tái lập workload vốn cần fixture nạp trước.

Nguồn: [BSP](../../fpga/vcu118/bsp/README.md),
[CPU simulation scope](../../p4/soc_boot/README.md).

### F. Đo hiệu năng hệ thống và baseline so sánh

Chưa có latency/bandwidth DDR/công suất thực trên bo hoặc baseline CPU-only
cùng workload để kết luận speedup. Cycle firmware mô phỏng gồm cả CPU và
phần kiểm so sánh golden. 6,4 GMAC/s là trần lý thuyết của 64 PE ở 100 MHz.

Nếu mục tiêu nghiệm thu gồm tăng tốc/hiệu quả năng lượng, cần benchmark
thống nhất phạm vi, dữ liệu, packing và CPU operators; báo cáo latency,
traffic, tài nguyên và phương pháp đo power tương ứng.

### G. Nhánh ASIC còn gate kỹ thuật riêng

**Lỗi freshness mới xác nhận:** `asic/summarize.py` trả mã 1 và đánh dấu
`physical`, `streamout`, `postroute_timing`, `drc` là **STALE**. Trong 624
input được lưu trong record physical, một input đã đổi hash:
`asic/physical.py`. RTL, synthesis và gate replay vẫn PASS trong verifier.
Không thể coi bảng STATUS cũ với physical/streamout/timing PASS là xác nhận
freshness hiện tại. Cần review thay đổi driver và làm mới bằng chứng bằng
quy trình hợp lệ; không mặc định thay đổi này chỉ là tài liệu.

Bằng chứng: [log kiểm tra ASIC](ASIC_summary.log),
[hash driver trước/sau](ASIC_FINGERPRINT_DIFF.json).

ASIC đang là baseline học thuật Nangate45 typical, scratchpad bằng standard
cell; chưa phải chip sẵn sàng chế tạo. Extracted timing đã ghi setup WNS
+5,60929763 ns, hold +0,002397638 ns với clock 10 ns, functional steady-state.

DRC full-chip flat còn **3 marker antenna**: 2 METAL5 trên `clk_i`, 1 METAL6
trên `rvalid_i`. Router báo 0 violation không thay thế DRC GDS. Thử repair
chưa tạo được kết quả được chấp nhận vì dữ liệu antenna của library thiếu.

Các gate còn thiếu: PDK/foundry và backend memory chính thức; RTL–netlist
equivalence; DFT/ATPG/memory test; lint/reset/CDC/RDC và constraints review;
extracted multi-corner STA; sign-off DRC/LVS/antenna/IR/EM; workload activity
power. LVS chưa chạy, file setup được tham chiếu không có ở revision upstream.
Zero-delay gate replay hiện chỉ gồm vector/reject/recovery, chưa phải full
trained-network gate replay hoặc proof tương đương.

Nguồn: [ASIC status](../../asic/reports/STATUS.md),
[antenna findings](../../asic/reports/ANTENNA_FINDINGS.md),
[ASIC scope/gates](../../asic/README.md).

### H. Hoàn thiện tài liệu nộp/duyệt

HAS hiện chưa khai người biên soạn, người duyệt, đơn vị sở hữu và chưa có
phê duyệt phát hành. Word/PDF ngày 28/10 chưa tích hợp kết quả ASIC 29/10.
Traceability và một số README còn câu cũ về CPU boot/PLIC/mapped SRAM chưa
được kiểm, dù đã có record ở các tầng sau; cần phân biệt scope lịch sử và
trạng thái tổng hiện hành khi trình bày nghiệm thu.

Nguồn: [bộ hồ sơ](../do_an_npu/README.md),
[HAS](../do_an_npu/NPU_IP_HAS_v1.0.md),
[traceability P2](../../p2/05_soc_integration_verification/REQUIREMENTS_TRACEABILITY.md).

## 3. Những việc không phải phần bắt buộc còn thiếu của core V0

- Bias/requant/ReLU/pooling trên CPU là phân chia đã chốt trong V0.
- Linux/ONNX, attention/softmax, nhiều kiểu số học, double buffering và
  overlap là hướng mở rộng, không phải tính năng core V0 đang làm dở.
- Accuracy MLP 99/100 và CNN 97/100 chỉ áp dụng subset 100 ảnh/model.
  Đánh giá đủ 10 000 ảnh cần có nếu muốn công bố accuracy toàn MNIST;
  không phải điều kiện thay thế kiểm chứng GEMM bit-exact.
- Các thư mục P5/P6/P7 chưa tách riêng không có nghĩa chưa triển khai toàn bộ:
  tích hợp SoC và inference đã có trong `p4/soc_boot` và platform; phần FPGA
  vật lý mới là gate còn mở rõ ràng.

## 4. Kết quả kiểm tra lần rà soát

Chi tiết lệnh, return code, thời lượng và log nằm trong
[CHECK_RESULTS.json](CHECK_RESULTS.json). Các check NPU/CPU PASS là xác minh
record còn khớp input/artifact, không phải mô phỏng mới. `--check` của full
FPGA build có thể trả 0 cho integrity trong khi timing vẫn OPEN; summary
ASIC cũng phân biệt tính toàn vẹn record với DRC sạch và tapeout readiness.

Đã thực hiện **33 invocation: 20 trả mã 0, 13 trả mã khác 0**. Số này gồm
các lệnh `--check`, hai lượt chạy 30 test công cụ FPGA và một lượt summary
ASIC; không phải số test chức năng NPU. Các nhóm mã khác 0 là bốn verifier
P2/P3 bị stale, publisher tổng, verifier FPGA (mỗi nhóm thường/`-O`) và
summary ASIC. Chi tiết nguyên nhân nằm tại mục A và G.

Manifest HAS kiểm tra khớp cả 60 source hash và 4 artifact hash. Điều này
xác nhận bộ tài liệu ngày 28/10 còn nguyên theo manifest, không chứng minh
nội dung đã cập nhật các kết quả ASIC hoặc nghiệm thu mới.

Thứ tự xử lý hợp lý: chốt và đồng bộ hồ sơ kiểm chứng; đóng timing SoC và
CPU gate của đúng candidate; qualify reset/CDC/MIG; bring-up bo và đo hệ
thống. ASIC là nhánh riêng cần đóng các gate ở mục G theo đích công nghệ.
