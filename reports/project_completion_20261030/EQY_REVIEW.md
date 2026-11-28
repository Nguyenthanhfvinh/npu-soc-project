# RTL–mapped-netlist proof: trạng thái và phạm vi

**Cập nhật 01/11/2026: full DUT EQY/SBY/ABC-PDR đã PASS** (`eqy_complete_cuts_20261101`,
`PASS_EQY_PDR`, 517/517 partition). Chi tiết ở mục cuối. Các đoạn bên dưới
là lịch sử các lượt UNPROVEN, được giữ nguyên. Record producer là
[eqy_equivalence.json](../../asic/reports/eqy_equivalence.json); trạng thái
lịch sử ở [EQY_RUN_STATE.json](EQY_RUN_STATE.json).
Control PASS không thay thế full DUT proof.

Recipe hiện hành dùng hai frontend Yosys native từ RTL và mapped netlist
đã pin, snapshot trước async2sync. Chọn các vector FF chung không chồng
bit ở cả hai thiết kế, giữ đủ 72 cổng top; các word cùng mảng được gom lại.
512 biên trạng thái giữ lại, 760 alias chồng lấp bị bỏ khỏi tập điểm cắt.
Chỉ bind cổng output khi thực sự trùng bit; top DUT hiện không có trường
hợp đó. Mọi partition bắt buộc vẫn phải có PDR status PASS, không skip.

Backend nghiệm thu là EQY/SBY/ABC-PDR với X propagation, không dùng kết quả
SAT debug. Chưa ép waveform reset hoặc state ban đầu về zero. Phạm vi là
functional HDL undef-aware refinement sau async2sync; không xác nhận
initial state silicon, analog reset/CDC, physical ECO hoặc DFT.

## Các thất bại được giữ nguyên

| Nhóm thử nghiệm | Kết quả |
| --- | --- |
| Amendment mọi matched point, 3/4 GiB | Hết RAM khi nhân bản logic giữa các partition; UNPROVEN |
| Match tự động, 3 GiB | Chia được 1 637 partition, peak khoảng 2,5 GB; có partition FAIL, dừng chẩn đoán; UNPROVEN |
| Chọn common FF nhưng giữ nhiều alias, 3/4 GiB | Partition hết RAM; UNPROVEN |
| Gom mảng và FF, 6 GiB | Chia được 1 128 partition, peak 4 437,6 MB; trace cho thấy hai reset alias bị coi độc lập; UNPROVEN |
| Biên không chồng bit nhưng bind mọi output | Merge cone quá lớn, hết RAM 6 GiB; UNPROVEN |
| Biên không chồng bit, chỉ bind output alias thật | Đã chia xong nhưng có partition FAIL khi decode output tách khỏi FSM; dừng UNPROVEN |

Các workdir/log riêng nằm ở `asic/build/equivalence_eqy` và `asic/reports`.
Snapshot driver/record từng recipe ở `eqy_attempt1` đến `eqy_attempt10`
trong thư mục này; các record canonical trước đó cũng giữ trong
`asic/reports/eqy_attempts`.

## Counterexample của partition không đồng nghĩa DUT sai

[EQY_COUNTEREXAMPLE_ANALYSIS.json](EQY_COUNTEREXAMPLE_ANALYSIS.json) pin
trace của `implementation.ack_previous`. Ở bước đầu, trace cho phép
`implementation.boundary.rst_ni=1` và
`implementation.core.controller.rst_ni=0`. Cả gold lẫn gate frontend JSON
xác nhận hai tên này cùng một bit trước async2sync. Assignment đó không
phải trạng thái độc lập hợp lệ của hai net thực. Vì vậy không dùng trace
này để kết luận DUT có lỗi reset; cũng không bỏ partition khỏi proof.
Matcher được sửa để các alias trùng bit không trở thành input độc lập.

## Bổ sung recipe output tổ hợp

Các output tổ hợp được amendment vào consumer để giữ liên hệ với state
đầu vào; data output đăng ký vẫn làm biên FF. Lượt 6 GiB hết RAM khi tạo
partition. Lượt `eqy_output_amend_8g_20261030` đã chạy riêng với trần
8 GiB đã chia xong ở peak 6 548,14 MB, nhưng partition đầu vượt timeout;
đã dừng UNPROVEN. Các archive bổ sung ở `eqy_attempt11` đến `eqy_attempt13`.

Recipe tiếp theo chỉ amendment output control có decode nhỏ
từ FF tham chiếu thực: giới hạn 8 bit động và 64 cell tổ hợp, không
kéo transaction/data cone hoặc primary-input cone vào mọi partition.
Các output không được amendment vẫn giữ nghĩa vụ chứng minh; không skip
data hay DDR. Preview ở [EQY_STATE_DECODE_PREVIEW.json](EQY_STATE_DECODE_PREVIEW.json)
chỉ xác nhận tập chọn, chưa phải DUT proof. Lượt full DUT dùng recipe
này đã tạo đủ 386 partition; `action_count_o` timeout sau 300 giây.
Lượt bị ngắt được giữ tại `eqy_attempt14_state_decode`, gồm record RUNNING
gốc và record UNPROVEN ghi rõ interruption, không phải producer PASS.

## Control hiện hành

47 test ASIC mỗi mode thường và `-O` PASS, gồm 23 test EQY:
[log thường](asic_current_controls_0.log), [log -O](asic_current_controls_1.log).
Control bổ sung tái hiện decode ở gold được tối ưu thành bit FF ở gate;
vector state chồng bit với port không được chọn làm cut độc lập. Matcher
giữ định nghĩa decode từ FF tham chiếu kể cả khi vector bị loại khỏi cut.
Case đúng PASS và case đảo next-state vẫn FAIL có VCD.
Bao gồm chọn biên không chồng bit, cổng output alias, state recoding đúng,
reset lồng nhau đúng; đột biến next-state, reset, word RAM và đảo output
phải bị từ chối. Các case có input/state yêu cầu VCD thật. Riêng mismatch
output hằng không có input, ABC đã assert miter ở frame 0 và ghi `trace.aiw`;
Yosys 0.52 witness converter không xuất được empty-input VCD, EQY từ chối
bằng lỗi thay vì PASS. Diagnostic và lỗi gốc giữ ở `eqy_controls/constant_mismatch`.
Control này kiểm native counterexample và fail-closed; không biến lỗi tool
thành DUT proof PASS. Các control không tự chứng minh DUT tương đương.

Nếu full DUT còn FAIL, đọc partition JSON và trace, đối chiếu assignment
với nguồn thật trước khi kết luận counterexample hoặc điều chỉnh biên.
Không thêm giả định chưa chứng minh, bỏ output hoặc đổi timeout thành PASS.

## Tiền xử lý arithmetic trước PDR

Thử nghiệm trên đúng AIG của `action_count_o` thêm `dc2; dch` trước PDR đã
kết thúc bằng `Property proved` trong vài giây; xem
[record thử nghiệm](EQY_PREPROCESS_EXPERIMENT.json). Đây chưa phải DUT PASS.
Hai lệnh đơn giản hóa logic giữ nguyên các property/constraint của miter;
không thêm assumption, không giảm tập output hoặc partition.

47 test/mode với recipe tiền xử lý đều PASS, bao gồm negative controls có
counterexample thật. Driver production đã thêm recipe đó; lượt `eqy_preprocessed_20261030` đã chứng minh được arithmetic nhưng
có counterexample do thiếu quan hệ recovery/isolation trong consumer.
Lượt này giữ UNPROVEN ở `eqy_attempt15_preprocessed_narrow`.
[Execution](REMAINING_LOCAL_V2_EXECUTION.json), [trạng thái](EQY_RUN_STATE.json).

## Giữ định nghĩa recovery phụ thuộc input

Trace `boundary.aw_have` cho `recovery_ack_o=1` khi `isolation_ack_o=0`;
RTL controller định nghĩa recovery_ack bằng isolation_ack AND recover.
[Phân tích và hash VCD](EQY_RECOVERY_COUNTEREXAMPLE_ANALYSIS.json) xác nhận
assignment này không thể xảy ra ở thiết kế thật. Không sửa RTL dựa trên
counterexample bất khả thi, không bỏ partition hoặc thêm assumption.

Recipe hiện hành giữ định nghĩa mọi output tổ hợp trong consumer, kể cả
recovery phụ thuộc CSR/primary input. Output đăng ký và các biên FF chung
không chồng bit vẫn giữ nghĩa vụ riêng. Đây là recipe 36 output đã chia
được với trần 8 GiB trước đó, kết hợp tiền xử lý ABC vừa kiểm chứng.

49 test ASIC/mode thường và `-O` PASS trên đúng source hiện hành, gồm 25
control EQY. Hai ca bổ sung kiểm quan hệ decode phụ thuộc input đúng và
đột biến next-state sai; case sai phải có counterexample VCD thật.
[Log thường](asic_full_outputs_controls_0.log), [log -O](asic_full_outputs_controls_1.log).
Full DUT `eqy_full_outputs_20261030` đã bị ngắt tín hiệu ngoài ở bước `partition` và được chốt trạng thái `UNPROVEN` tại `eqy_attempt16_full_outputs`; chưa có LEC PASS.
[Execution](REMAINING_LOCAL_V3_EXECUTION.json), [trạng thái](EQY_RUN_STATE.json).

## Tiếp tục ngày 01/11: biên theo word RAM và PE

Lượt `eqy_full_outputs_20261101` đã tạo đủ 386 partition ở RAM đỉnh
6 552,91 MB. Arithmetic và các boundary trước đây bị trace bất khả thi
đều được chứng minh. Partition gộp RAM A timeout 300 giây; không có kết
luận DUT sai từ timeout. Đã dừng lượt này để chuyển recipe, driver chốt
UNPROVEN/mã 1 và giữ source/record trong
[archive](eqy_attempt17_grouped_20261101/ARTIFACTS.json).

Source mới không group các word cùng một RAM thành một nghĩa vụ khổng lồ.
Selector ưu tiên vector FF tối đa 64 bit trước alias bus rộng, vẫn kiểm
không chồng bit ở cả gold/gate và giữ mọi cổng top. DUT thực có 575 cut,
64 cut accumulator PE riêng, không còn cut rộng hơn 64 bit; vẫn 72 cổng.
[Preview](EQY_WORD_SELECTION_20261101.json) chỉ xác nhận tập chọn.

51 test ASIC/mode thường và -O PASS trên source mới, gồm positive/negative
controls của RAM, next-state, reset và output. Hai test mới xác nhận chọn
hai lane 64 bit thay alias 128 bit, đồng thời giữ biên rộng nếu không có
alias nhỏ hơn. [Log thường](asic_words_controls_20261101_0.log),
[log -O](asic_words_controls_20261101_1.log).

Full DUT tên `eqy_words_20261101` đã chạy thực tế sau khi FPGA retry và screening SS kết thúc;
đã hoàn tất `read_gold`, `read_gate` và `combine`, nhưng dừng ở bước `partition` do chạm trần RAM 8 GiB (`std::bad_alloc`, `returncode=-6`) và được ghi nhận trạng thái `UNPROVEN` tại [eqy_equivalence.json](../../asic/reports/eqy_equivalence.json), [eqy_words_20261101_state.json](eqy_words_20261101_state.json) và [trạng thái chuỗi](WORD_PROOF_SEQUENCE_20261101.json). Chỉ PASS khi đủ mọi
partition thực sự PASS và input/artifact còn đúng hash.


## Kết quả cuối 01/11: `eqy_complete_cuts_20261101` PASS

Lượt word `eqy_words_20261101` hết RAM ở `partition` được giữ UNPROVEN.
Recipe cuối sửa `asic/eqy_boundaries.py` để mọi output tổ hợp được buffer qua
`iopadmap` và `rename -hide` trước `insbuf -chain`, giữ cổng output tách
khỏi tên net state nội bộ khi chọn cut; có thêm unit test tương ứng. 52 test ASIC/control
PASS ở cả mode thường và `-O`.

Lệnh: `python3 -B asic/prove_eqy.py --name eqy_complete_cuts_20261101
--memory-limit-mb 8192 --timeout 10800 --partition-timeout 300`.
Chạy từ 08:22:20 đến 08:48:34 UTC (khoảng 26 phút), `returncode=0`.

| Mục | Giá trị |
| --- | ---: |
| Trạng thái | `PASS_EQY_PDR` |
| Partition PASS / tổng | 517 / 517 |
| Vector state chung không chồng bit | 469 |
| Cổng top giữ nghĩa vụ | 72 |
| Output tổ hợp amendment | 36 |
| Output alias binding | 0 |
| Alias state chồng lấp bị bỏ khỏi tập cut | 818 |

Không partition nào bị skip, timeout hay đổi thành PASS. Phạm vi giữ nguyên:
functional HDL undef-aware refinement giữa RTL và netlist Nangate45 đã pin,
sau async2sync, một clock số; không ép trạng thái ban đầu/reset, không xác
nhận analog reset/CDC, physical ECO, DFT hay silicon
(`physical_signoff=false`, `initial_state_equivalence_proven=false`).
[Record](../../asic/reports/eqy_equivalence.json),
[log](../../asic/reports/eqy_complete_cuts_20261101.log).
