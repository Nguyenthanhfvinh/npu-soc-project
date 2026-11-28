# P3-03 — SystemC/TLM VP V0 R0 implementation report

Ngày: 18/10/2026. Phạm vi bàn giao: VP C++17/SystemC LT thực, CSR/DMA TLM sockets, functional GEMM, addressed memory và host network integration. Không thay source/ABI/artifacts của các package P1/P2/P3-01/02.

## Đã triển khai

- CMake tìm SystemC distro hoặc imported target, warnings-as-errors, Release và Debug+UBSan builds trên WSL.
- 25 CSR ABI 1.0, byte-enable/error response mapping, whole-span checked uint64 allowlist, action cap và pre-edge MMIO/retirement.
- On-demand tile/chunk/stage loops; accepted ownership; actual read/compute/collect/write data qua TLM RAM. No Python DUT FSM/DMA hoặc expected-C injection.
- Functional raw INT32 math, clear một lần/tile, tail masks và output zero padding; serialized collector, explicit nominal/elapsed ledgers.
- Read/write faults, partial C, retained offer và soft-reset drain, conservative FAULT_HOLD không có release giả.
- Host MLP/CNN dùng SystemC raw output và actual C11 CPU postprocessing; đối chiếu tất cả intermediates với artifacts P3-02.
- Reproducible verifier, structured traces, coverage bins, build/log/source hashes, no-skip matrix và manifest.

Test development đã bắt lỗi evaluation-order tại timestamp completion trùng clock: result giờ retire trên cạnh timestamp lớn hơn, nên read/START pre-edge và W1C set-dominant không lệ thuộc thứ tự SC_THREAD. Các test race được giữ làm regression. Đây là sửa model VP mới, không phải sửa hay thay đổi ABI baseline.

## Cách đọc kết quả

Record authoritative là `reports/verification.json`, được verifier tạo từ execution thật. Coverage yêu cầu: **24 directed tests mỗi mode Release normal/-O**, **24 Debug+UBSan mỗi normal/-O**, **20 GEMM vector + 21 request checkpoint nằm trong các method**, và **5 networks / 10 GEMM / 56 so tensor mỗi mode Release**. Không cộng các nhóm chồng nhau thành số yêu cầu độc lập.

Kết quả actual được lưu tại [reports](reports/). Lệnh read-only `python3 p3/03_systemc_tlm_vp/run_verification.py --check` xác minh record còn PASS và fresh. Source/spec/vector/log thay đổi làm check thất bại. Timestamp của command là thời gian thực thi, không phải bằng chứng tài liệu đã được tạo ở cùng thời điểm.

Entry baseline recursively checks current mutable native WSL P3-02/P3-01/P2-05 PASS. Historical frozen WSL and Windows blocked records remain unchanged in snapshots; they are no longer the sole current baseline binding.

## Phần còn mở

LT transaction latency không mô phỏng AW/W độc lập, per-beat stalls/LAST, AXI IDs, CDC hay hostile physical outstanding. Functional compute không mô phỏng PE/skew/SRAM primitive. `Integrity.quiesced` là test-target stimulus, không isolation proof; FAULT_HOLD chỉ release qua supervisor MMIO và hai qualified fabric/reset/suppression samples; stimulus pins không chứng minh fabric vật lý. Không có CVA6/Cheshire boot, cache/IRQ controller, firmware BSP chạy thật hoặc FPGA. Trained MNIST host parity/accuracy được xác minh riêng tại P3-04.

P3-03 chỉ đóng gate **host functional SystemC/TLM LT** nếu record PASS; không đóng toàn bộ VP-01…09/P3 hoặc full P2 sign-off. Bước sau cần chốt platform/ISS và physical interface inputs để xây VP SoC/firmware; RTL/SVA đi theo các nghĩa vụ P2-05 đã giữ mở.


## Technical cleanup — 2026-10-18

Current verifier binds the refreshed active native WSL chain; Release and Debug+UBSan both run normal/-O. A separate supervisor MMIO/signal protocol replaces a recovery boolean, with two-edge qualification and hardware authority assumptions. Trained MNIST parity/accuracy is a separate P3-04 record; actual beat-level RTL evidence is a separate P4 record.
