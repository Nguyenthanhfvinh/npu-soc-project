# Kiểm tra độc lập app MNIST và đường NPU

Kết luận: **PASS trong phạm vi đã thực thi**. Đường CPU+NPU chạy firmware RISC-V trên RTL CVA6/Cheshire/NPU được dựng mới từ nguồn. Python chuẩn bị input, tính golden để so sánh và hiển thị; không thay phần nhân ma trận của NPU.

Nút **Nhận dạng** chạy Python tham chiếu trên PC. Nút **Đo CPU/NPU** chạy simulator RTL. Sau đo, chữ số trên UI lấy từ prediction do firmware CPU+NPU xuất ra, đã đối chiếu với golden. Cache ghi rõ ngày chạy và được gắn với đúng input/model/RTL/binary.

## Bằng chứng đã chạy

- Clean build: 27 file dự án, 644 đầu vào upstream; snapshot nguồn và log compiler được lưu. NPU arithmetic RTL giữ nguyên; wrapper chỉ thêm monitor thụ động.
- Mode CPU-only: 0 MAC và 0 START của NPU. Mode CPU+NPU: đúng số MAC bên dưới, hai CSR START, DMA đọc/ghi thực và đúng số chunk compute.
- Cả hai mode retire 6 lệnh rdcycle và 2 rdinstret. Thời gian lấy từ counter CPU ghi vào bộ nhớ; Python chỉ đổi cycle sang ms ở 100 MHz. Sleep của tiến trình theo dõi không phải công thức tạo latency.
- Lặp lại cùng ELF/input với host watcher chờ thêm 2 giây: cycle giữ nguyên cho cả CPU và NPU.
- **Không nạp golden vào target:** firmware audit không đọc expected, tham số expected=0, maps không có golden tensor. Cả MLP/CNN và cả hai mode vẫn tự tính đúng cả 5 tensor.
- **Làm sai golden:** firmware production phải thất bại với signature 0xbad0000d. Đối chứng này đã bắt đúng lỗi so sánh.
- **Đổi riêng trọng số packed NPU thành 0:** CPU vẫn cho kết quả gốc; NPU cho logits khác. Ca này dùng firmware không golden để quan sát kết quả thật, rồi auditor phát hiện khác biệt.
- **Binary không được xác minh:** bị từ chối trước khi khởi chạy. Các record thiếu artifact, sai input/clock/prediction/phase/tensor/PE-counter hoặc hash RTL đều bị bộ kiểm tra từ chối.
- 10 nhóm unittest PASS, gồm UI/cache/PNG/export và 8 biến thể sửa sai metadata; kiểm GUI → WSL → firmware → RTL → UI và hủy chạy PASS.
- QuestaSim chạy lại NPU RTL 8×8×64: 64 output đúng, 128 read beat, 32 write beat, IRQ DONE, 0 SVA failure. Testbench này kiểm NPU độc lập, không boot CVA6.

## Cycle đo mới trên đúng firmware cuối cùng

| Model / ảnh mẫu 7 | CPU cycle | CPU+NPU cycle | CPU/NPU | MAC tại PE NPU |
|---|---:|---:|---:|---:|
| MLP | 1,051,196 | 491,751 | 2.1377× | 79,400 |
| CNN | 2,810,709 | 2,482,052 | 1.1324× | 62,192 |

Vivado NPU riêng đã synthesis/place/route lại: setup WNS +0.885 ns, hold WHS +0.027 ns tại 10 ns; DRC error và blackbox 0. Đây là lượt mới, không chỉ sửa hash của record cũ.

## Các vấn đề tìm thấy và đã sửa

1. Cache cũ chưa ràng buộc đủ nguồn RTL và provenance của binary. Nay kiểm cả clean-build manifest/binary, nguồn local, ELF, raw execution, các phase và từng tensor; không chấp nhận chỉ vì JSON tự khai actual_cva6=true.
2. Hai ô mailbox ISR chưa khởi tạo ở demo polling làm metadata cũ chứa 0xcdcd… từ memory initializer. Firmware nay xuất 0 và verifier kiểm không có ISR/MRET. Những ô này không phải logits hay counter latency.
3. File dfx_runtime.txt của Vivado là metadata phiên làm việc, đã bị GUI thay đổi sau build nên checker cũ báo drift. DCP và các báo cáo chính không đổi. Đã giữ nguyên hồ sơ cũ, tách GUI workspace, niêm phong danh sách artifact kỹ thuật bắt buộc và chạy lại toàn bộ implementation để tạo record mới.
Lượt dò ban đầu bị dừng để sửa metadata được giữ trạng thái lỗi/hủy, không tính vào PASS. Kết quả cũ không được sửa hash thủ công. Việc thay firmware có thể đổi bố trí lệnh/cache và cycle nhẹ; bảng trên là lần đo mới, không tái sử dụng số cũ.

## Giới hạn kết luận

Đây là bằng chứng mô phỏng có đối chứng, không phải chứng minh hình thức cho mọi input, công suất hoặc nghiệm thu trên bo. DDR là target model có queue, chưa phải timing/độ trễ DDR vật lý. NPU chỉ làm GEMM; im2col/bias/requant/ReLU/pool/argmax vẫn do CPU xử lý. Upstream assertion macros dùng ASSERTS_OFF theo flow hiện có; direct SVA của NPU bật qua --assert.
Speedup so với C scalar GCC -O2 trên CVA6, không phải CPU với thư viện SIMD tối ưu. Trọng số B đã pack offline; số đo gồm pack A, driver/DMA/poll/unpack và hậu xử lý mạng, không gồm boot/GUI/chuẩn hóa ảnh hoặc so golden. Vivado OOC có budget I/O giả định, không thay nghiệm thu toàn SoC/board.

## Hồ sơ và cách kiểm lại

- [Audit và negative controls](audit_20261103_232343/AUDIT.json)
- [Firmware không nhận golden](audit_20261103_232343/firmware_no_golden.c)
- [Lặp cycle](audit_20261103_232343/repeatability/REPEATABILITY.json)
- [Clean-build manifest](rtl_build/manifest.json)
- [Kết quả tổng và SHA256](INDEPENDENT_AUDIT.json)
- [App verification](APP_VALIDATION.json)

Mở lại app để dùng verifier và nhãn nguồn kết quả mới. Chạy `MO_APP_MNIST.cmd test` để kiểm lại UI/cache. `rtl_backend.py --check <result.json>` đối chiếu record với nguồn/binary/tensor hiện hành; audit_integrity.py chạy lại các đối chứng trong Ubuntu WSL.
