# P3-03 — Verification scope and acceptance

24 directed unittest methods có subcase; test 06 chạy 21 request checkpoint, test 07 chạy 20 GEMM vector, test 24 chạy 4 budget/output checkpoint. Không cộng subcase thành test mới. DUT là executable C++/SystemC, không mock để trả expected. `tests/test_platform.py` là mapping executable.

| Test suffix | Obligation | Evidence / explicit limit |
|---|---|---|
| 01…05 | VP-01 local CSR | 25 reset values; cả 16 write strobes; RO/reserved/decode; malformed TLM; nonzero/high CSR base; annotated delay; 160 bus requests so trực tiếp P2-01 CSRController |
| 06 | VP-01 START validation | 21 P3-01 request fixtures, cap 65 536 đạt bằng shape hợp lệ; READY=0 để không thực thi huge job |
| 07…08 | VP-02 functional / VP-03 LT | All 20 independent packed golden C; dirty tails, K boundaries/max, high/end uint64, page edge; whole tuples/wire payload, burst list, A/B unchanged; latency/CE stalls |
| 09…13 | VP-01/06 local behavior | Snapshot ownership, START BUSY, last write response, IRQ signal/mask, W1C set-dominant, pre-edge read/START, ACK/restart; không CVA6/BSP |
| 14…15 | VP-03 errors | Generic/address response on A/B and write; no compute from failed prefix, partial C at later tile invalid, no ghost DONE |
| 16…19 | VP-05 reset subset | Retained offered work, one issued read/write burst drain, CE-held compute, collector/reset, no next stage/store |
| 20 | VP-05 untrusted completion | Extension stimulus không quiesced giữ owner; W1C/reset/START không re-arm; physical isolation/recovery release chưa có |
| 21…22 | VP-03 target contract | Independent target geometry/permissions/unmapped payload checks; không phải AXI monitor |
| 23 | VP-01/05 same-edge reset | Reset dominates final completion, no DONE/IRQ/counter leak |
| 24 | VP-08 LT ledgers | Four pinned P2 cycle sums và actual output; START-to-terminal/control overhead báo riêng |

Release normal/-O chạy cùng 24 method và zero skips; Debug+UBSan chạy lại 24 method, `halt_on_error=1`, kiểm safety C++ cả khi Release bỏ standard assert. Tất cả production checks dùng explicit require, không dựa vào `assert`. Build flags, library binding (`ldd`), binary hash, command/log/result hash và timestamp UTC được lưu. UBSan áp dụng code VP được build, không tuyên bố instrument SystemC distro library.

Network gate mỗi mode: MLP batch 1, MLP batch 13, CNN batch 1, thêm MLP/CNN có latency/CE stalls = 5 run, 10 actual SystemC GEMM job, 56 tensor comparisons. CPU path dùng actual independent P3-02 C11; expected đọc từ frozen artifacts sau khi chạy actual graph. Mọi dtype/shape/value và padding phải khớp; final logits INT32/argmax theo contract. Không chạy firmware CVA6.

Worker JSON giữ trace từng C++ execution, test ID, actual input/output image hash, stage descriptors/tokens, memory transaction timings/responses, MMIO responses và observed IRQ checkpoints. Coverage bins derive từ trace: năm stage kind; IDLE/BUSY/DONE/ERROR/QUIESCE; read/write; OK/generic/address response; page-edge one beat; >4 GiB/end uint64; CE hold; retained offer/owner; masked pending/unmasked IRQ. Đây là coverage của LT model; không phải AXI cross coverage hoặc SVA.

`run_verification.py --run` kiểm frozen P3-02 WSL snapshot, byte binding với source/spec/vector đang dùng và build/run matrix trước khi ghi PASS. Không chạy lại các suite trước rồi giả là test mới. `--check` yêu cầu exact test IDs/count, complete network hashes, matching source/doc/vector/log/build evidence, manifest coverage và no-skip. Không có fallback khi thiếu SystemC/compiler/baseline. PASS chỉ ở mức P3-03 LT; mọi gate RTL/SoC/FPGA giữ OPEN.
