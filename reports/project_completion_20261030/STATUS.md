# Đợt xử lý dự án 30/10/2026

<!-- CURRENT_20261118 -->
**Hiện hành 18/11/2026:** [kết quả và record R2 + ZedBoard](../../PROJECT_STATUS_REPORT.md).
R2 toàn SoC VCU118 WNS +0,066 ns, hold +0,011 ns, DRC/blackbox 0, CPU gate đúng candidate PASS (chưa xuất bitstream VCU118); Wrapper OOC +1,209/+0,028 ns.
Nhánh [ZedBoard Zynq-7020 PS+PL 100 MHz](../../fpga/zedboard/README.md) đạt setup +0,269 ns, hold +0,029 ns, DRC 0, đã xuất `.bit`/`.xsa`/`.elf` (chờ log JTAG thực tế).
ASIC R2 128 800 cell; extracted TT +5,412118462/+0,001536882 ns; DRC 0; EQY/PDR
648/648 partition PASS; slow setup −5,909521040 ns, fast hold −0,038408888 ns OPEN.
Các diễn biến và số R1/tháng 10 bên dưới là lịch sử; tên lượt floorplan `r2` tháng 10 không chỉ revision ping-pong R2.

Trạng thái: **ĐÃ HOÀN TẤT CÁC LƯỢT CHẠY MỞ RỘNG TRÊN MÁY CỤC BỘ (01/11 VÀ 02/11/2026)**. Người dùng chọn hoàn tất tối đa trên máy;
chưa có bo VCU118 hoặc PDK/tool ASIC chính thức. Các điều kiện cần phần
cứng/PDK không được tính là đã nghiệm thu.

**ASIC canonical fresh V4 đã PASS baseline học thuật TT**, extracted timing,
GDS và full-chip DRC 0 marker. Ba PVT cùng RC đã đo: SS setup và FF hold còn
vi phạm; chưa có ba-corner PASS. Lượt proof gộp RAM và lượt proof theo word RAM/PE (`eqy_words_20261101`) ngày 01/11 đều đã chốt
UNPROVEN; lượt sau đó **`eqy_complete_cuts_20261101` đã PASS full DUT
EQY/SBY/ABC-PDR (`PASS_EQY_PDR`, 517/517 partition)**. FPGA CUT=1 locality
**`closure_queue_locality_explore_20261101` đạt `PASS_CONSTRAINED_TIMING`**
(WNS +0,004 ns, TNS 0, hold +0,010 ns, DRC 0, skew 14/14) tại 100 MHz. Ngày 02/11/2026,
toàn bộ CPU regression suite (223 boot, 200 mạng, 2 300 so tensor mỗi mode, thường và -O)
đã hoàn tất PASS trên đúng checkpoint này và hoàn thành attestation Vivado
`closure_queue_locality_verified_20261102`, đóng gate CPU (`requires_full_soc_validation=False`);
gate FPGA chính thức đạt **`PASS_ROUTED_TIMING_DRC`**. Retry locality CUT=0 (`closure_baseline_locality_r1_20261101`) và screening SS (`SLOW_MAPPING_20261101.json`) đều đã hoàn tất. Chưa có nghiệm
thu toàn SoC hoặc nghiệm thu trên bo.

## Tiếp tục ngày 01/11/2026

Bộ hồ sơ/PDF đã chốt trước đợt này được giữ tại
[archive trước tiếp tục](before_continuation_20261101/ARTIFACTS.json).
Publication và Word/PDF đã được tái tạo sau khi các producer mới hoàn tất.

- Đã chạy thực tế `closure_baseline_locality_20261101`: kiểm nguồn và reset
  proof PASS, normalize đủ 64 macro, giữ CUT=0/10 ns/3 RAM NPU/0 blackbox.
  Vivado dừng trước placement do `report_utilization -pblocks` chỉ nhận một
  pblock. Đã sửa hai lệnh thành report riêng CVA6/UI, giữ attempt lỗi ở
  [archive](locality_attempt1_20261101/ARTIFACTS.json).
- Full DUT proof `eqy_full_outputs_20261101` đã chốt UNPROVEN sau timeout RAM; driver được
  khởi tạo bằng tiến trình ẩn độc lập với phiên chat. Không dùng record
  UNPROVEN trước đó làm proof PASS.
- Retry `closure_baseline_locality_r1_20261101` đã hoàn tất route (WNS `-1.295 ns`, TNS `-2085.086 ns`, Hold WHS `+0.010 ns`, DRC `0`, bus-skew `14/14` PASS; setup OPEN), tiếp theo
  là screening mapping SS riêng với RTL/clock không đổi ([SLOW_MAPPING_20261101.json](SLOW_MAPPING_20261101.json)) không ghi đè baseline TT.
- Lượt proof gộp RAM đã tạo đủ 386 partition; boundary cũ đã PASS nhưng
  partition RAM A timeout 300 giây. Đã dừng và chốt UNPROVEN đúng mã 1,
  archive tại `eqy_attempt17_grouped_20261101`. Recipe mới chia riêng word
  RAM/PE, 51 test ASIC/mode PASS; lượt full DUT mới `eqy_words_20261101` đã chạy thực tế, vượt qua `read_gold`, `read_gate`, `combine` nhưng dừng ở bước `partition` do chạm trần RAM 8 GiB (`std::bad_alloc`, `returncode=-6`) và chốt `UNPROVEN` tại [eqy_words_20261101_state.json](eqy_words_20261101_state.json).
- Phương án locality từ CUT=1 đã niêm phong: lượt đầu
  `closure_queue_locality_20261101` dừng trước placement vì `opt_design` xóa
  property `CUT_OUP_POP_INP_GNT` (giữ là lượt lỗi); sau khi kiểm thêm
  `FILE_NAME` của overlay CUT=1, `closure_queue_locality_r1_20261101` route
  xong WNS −0,016 ns/TNS −0,029 ns/2 endpoint; post-route Explore
  `closure_queue_locality_explore_20261101` đạt **WNS +0,004 ns, TNS 0,
  0 endpoint, hold +0,010 ns, DRC/blackbox 0, skew 14/14 PASS**.
  Ngày 02/11/2026, toàn bộ CPU regression suite đã hoàn tất PASS trên đúng
  checkpoint và hoàn thành attestation `closure_queue_locality_verified_20261102`
  (`PASS_ROUTED_TIMING_DRC`); không xuất bitstream. Xem
  [TIMING_RESUME_RESULTS.md](../../fpga/vcu118/reports/TIMING_RESUME_RESULTS.md).
- Full DUT `eqy_complete_cuts_20261101`: 517/517 partition PDR PASS, 469
  vector state, 72 cổng top, 36 output amendment, 52 test ASIC/mode PASS;
  phạm vi functional sau async2sync, không phải sign-off vật lý. Xem
  [EQY_REVIEW.md](EQY_REVIEW.md).
- [Chuỗi ban đầu](LOCAL_SEQUENCE_20261101.json),
  [retry và screening SS](RETRY_SEQUENCE_20261101.json),
  [trạng thái proof gộp RAM](eqy_full_outputs_20261101_state.json),
  [chuỗi proof theo word](WORD_PROOF_SEQUENCE_20261101.json).

## Kết quả đã chốt trước đợt tiếp tục

Baseline diode trước rebuild giữ ở `asic_before_rebuild/ARTIFACTS.json`.
Lượt tối ưu đồng thời TT/SS/FF chèn 50 422 hold buffer nhưng vẫn cảnh báo
hold và route chưa hoàn tất; dừng trước timeout, giữ source/checkpoint/record
ở `asic_rebuild_attempt3/ARTIFACTS.json`. Fresh V4 dùng TT, margin 0,0 ns,
budget 20%; giữ guard GROUND rỗng và legalize/check đủ 26 diode.

- Đã chạy lại P2-05/P3-01/P3-02/P3-03 thay cho cập nhật hash thủ công.
  Delivery metadata đã đồng bộ và VP đã chạy lại PASS sau thay đổi manifest.
- Đã xuất bản audit tổng: 20 freshness và 2 gate integrity FPGA PASS,
  giữ riêng trạng thái timing/board chưa nghiệm thu và đồng bộ toàn bộ record.
- Đã tiếp nhận thử nghiệm 26 diode ANTENNA_X1 từ route thực, kiểm ancestry,
  giữ bản trước sửa tại `asic/reports/archive_pre_antenna_diode_20261029`.
  Đã chạy lại extracted timing và GDS streamout; full-chip DRC PASS, 0 marker.
  `asic/summarize.py --write` đã xác nhận baseline học thuật PASS.
- CPU CUT=1 `closure_queue_full` đã **PASS cả thường và `-O`**: mỗi mode
  223 boot, 200 mạng, 2 300 so tensor, skip 0, cùng corpus baseline. Chỉ gắn
  với checkpoint này, không chuyển sang candidate khác. Timing vẫn OPEN.
- EQY/SBY/ABC-PDR: recipe loại alias trùng bit và chỉ ghép decode control nhỏ
  đã có 25 control/mode PASS. Lượt trước chia xong ở peak 6,55 GB nhưng PDR
  timeout; giữ UNPROVEN. Recipe giữ đủ định nghĩa output tổ hợp, gồm recovery phụ thuộc input,
  và tiền xử lý ABC `dc2; dch` trên full DUT bị ngắt ở bước `partition` và giữ `UNPROVEN`; 49 test ASIC/mode PASS, **chưa có LEC PASS**.
  Xem [EQY_REVIEW.md](EQY_REVIEW.md) và [EQY_RUN_STATE.json](EQY_RUN_STATE.json).
- `closure_queue_postphys_20261030` đã route xong: WNS -0,378 ns,
  TNS -438,138 ns, 4 403 endpoint lỗi; hold +0,001 ns, DRC/blackbox 0,
  bus-skew 14/14 PASS. Setup OPEN tại 100 MHz.
- `closure_queue_resume_explore_20261030` đã route xong: WNS -0,455 ns,
  TNS -506,510 ns, 4 040 endpoint lỗi; hold +0,001 ns, DRC/blackbox 0,
  bus-skew 14/14 PASS. Execution r2 bị ngắt vẫn giữ trạng thái lỗi.
- Driver locality CUT=0 từ baseline gốc đã sẵn sàng: gom CVA6 và UI spill
  theo vị trí MIG RAM thực. Source readiness và 47 test FPGA/mode PASS;
  **chưa placement/route**. Giữ mục tiêu 100 MHz.
- Lượt fresh TT V4 đã route xong, router violation 0; extracted TT setup
  +5,620430502 ns, hold +0,002034872 ns và TNS 0 tại 10 ns. Đã chèn 2 235
  hold buffer, legalize đủ 26 diode, xuất GDS; full-chip DRC đã PASS 0 marker.
  Freshness baseline PASS. Ba PVT cùng RC đã đo xong: TT PASS; SS setup
  −5,418829094 ns, FF hold −0,036755239 ns nên `TIMING_OPEN_THREE_PVT_SAME_RC`. Model/provenance TT/SS/FF đã kiểm;
  các vi phạm SS trong diagnostic CTS không được đổi thành extracted PASS.
  [ASIC_REBUILD_STATE.json](ASIC_REBUILD_STATE.json),
  [ASIC_REBUILD_V4_EXECUTION.json](ASIC_REBUILD_V4_EXECUTION.json).
- Đã chạy inspection CDC và reset cone trên postphys: cảnh báo CDC-10 tới
  PRE tầng đầu reset MIG; nguồn là OR giữa sys_reset và VIO. Có record/hash,
  không tạo waiver hoặc CDC/RDC PASS. Xem CONSTRAINTS_REVIEW.md.
- Lint TECH=0 và mapped TECH=1 đều hoàn tất mã 0 với warning giữ nguyên;
  xem [RTL_LINT_REVIEW.md](RTL_LINT_REVIEW.md). Toàn bộ 49 control ASIC/mode
  thường và -O PASS sau thay đổi matcher/configuration.
- Đã tái kiểm source/output/log của hai inspection và hai lint record thường/-O:
  735 file khớp, không bỏ producer. Đây chỉ là integrity; [lệnh kiểm](check_auxiliary.py).
- Audit ASIC đã tránh quét các cây toolchain/build bị loại và chỉ cache hash
  trong một lệnh với kiểm inode/size/mtime/ctime. Inventory được đối chiếu
  thuật toán cũ cho cả bốn stage; 7 test thường/`-O` PASS. Lượt audit toàn
  artifact mới PASS trong 71,39 s; lượt collector trước đó mất 601,59 s.
  Đây là thời gian công cụ kiểm chứng, không phải hiệu năng NPU.
- Publisher tổng đã bổ sung tham chiếu ASIC và CPU CUT=1 theo đúng
  checkpoint. 15 test publisher thường/`-O` PASS, gồm từ chối summary stale,
  claim tapeout và dùng kết quả CPU của sibling. Đã xuất bản lại sau khi
  chốt các producer để niêm phong toàn bộ bằng chứng.

Record thực thi nằm trong [REFERENCE_EXECUTION.json](REFERENCE_EXECUTION.json)
và [ASIC_EXECUTION.json](ASIC_EXECUTION.json). Ngày của kết quả lấy từ record;
thời điểm cập nhật tài liệu không thay thế ngày chạy.

Review tĩnh đã xác định đúng ba port I/O cảnh báo và các nhóm CDC còn mở
(JTAG unknown và một crossing unsafe), kèm constraint/source và điều kiện
đóng tiếp tại [CONSTRAINTS_REVIEW.md](CONSTRAINTS_REVIEW.md). Không thêm
false path hoặc delay tùy ý để xóa cảnh báo.

Phần còn cần ngoài môi trường hiện tại: boot/đo trên VCU118, qualification
reset/retirement DDR vật lý, PDK/library/corner chính thức và các gate
foundry sign-off; đầu vào cần bàn giao được ghi trong
[EXTERNAL_QUALIFICATION.md](EXTERNAL_QUALIFICATION.md). Báo cáo rà soát trước xử lý ở
[REVIEW.md](../project_review_20261030/REVIEW.md).
