# P3-03 — SystemC/TLM Virtual Platform V0 R0

VP C++17/SystemC thật: host initiator → CSR target → SC_THREAD sequencer/compute → DMA initiator → RAM target, kèm `sc_signal<bool>` IRQ. Giữ ABI 1.0/25 CSR và packing V0. Không gọi Python FSM/DMA để tạo kết quả DUT; oracle P3-01 chỉ cung cấp fixture/expected.

Phạm vi gate là **loosely timed (LT), transaction/burst-level, host functional**. Mỗi request DMA là một burst tối đa 128 B, không vượt 4 KiB. AW/W/R/B từng beat, SRAM/PE cycle accuracy, CVA6 ISS, reset/isolation vật lý và FPGA còn OPEN. Không coi VP-01…09 trong plan P2 là đã đóng toàn bộ.

- [Contract và kiến trúc](P3_03_SYSTEMC_TLM_CONTRACT.md), [verification mapping](VERIFICATION.md), [báo cáo triển khai](P3_03_IMPLEMENTATION_REPORT.md).
- [C++ platform](include/platform.hpp), [engines](src/platform.cpp), [host driver](src/script_host.cpp).
- [Python client/scoreboard](vp_client.py), [network host](network_driver.py), [test suite](tests/test_platform.py).
- [Verifier](run_verification.py), [evidence directory](reports/), [diagram](diagrams/P3_03_VP.mmd).

Chạy trong WSL/Linux, Python 3.10+, CMake 3.18+, GCC/G++, SystemC development headers/library. Ubuntu dependency: `build-essential cmake libsystemc-dev python3`; không cần numpy hoặc JSON library C++. Build tự tìm CMake `SystemCLanguage`, hoặc fallback header/library cho distro chỉ có `libsystemc.so`.

Từ root project trên WSL:

```bash
python3 p3/03_systemc_tlm_vp/run_verification.py --run
python3 p3/03_systemc_tlm_vp/run_verification.py --check
python3 -O p3/03_systemc_tlm_vp/run_verification.py --check
```

Nếu chạy ngay trên bản Windows mounted trong WSL:

```bash
cd /mnt/d/Study/doan2/npu/NPU_SoC_P0_Starter_Kit
python3 p3/03_systemc_tlm_vp/run_verification.py --run
```

Build directory nằm trong Linux temp, không ghi executable Windows. Runner biên dịch Release (`NDEBUG`) và Debug+UBSan, chạy 24 test ở Release normal/-O và Debug+UBSan normal/-O; hai mode Release còn chạy 5 whole networks/10 GEMM/56 tensor comparisons. Số subcase và lần chạy C++ không phải số unittest mới. `--check` kiểm source/spec/artifact/log/manifest và structured results, không chạy native tests. Missing compiler/SystemC/baseline là FAIL, không skip.

Entry baseline hiện kiểm đệ quy chuỗi mutable P3-02/P3-01/P2-05 PASS native WSL; source, log và manifest phải mới. [Snapshot WSL cũ](../../reports/verification_snapshots/wsl_p302_20261018T091127Z/CAPTURE.json) giữ nguyên lịch sử. Windows BLOCKED trước cleanup được bảo toàn trong `reports/technical_cleanup_20261018/before/` tại root. Release và Debug+UBSan đều chạy 24 test ở cả normal/-O; Release chạy thêm năm mạng synthetic mỗi chế độ. Workload MNIST đã huấn luyện và accuracy được xác minh riêng tại [P3-04](../04_trained_workloads/README.md).

Kết quả authoritative tại `reports/verification.json`; PASS chỉ có giá trị khi ba lệnh trên hoàn tất và fingerprint khớp. Chi phí mô hình 10 ns/clock là giả định testbench, không phải clock Cheshire đã chốt. CPU postprocessing chạy C11 host thật, chưa phải firmware CVA6 hay trained accuracy.
