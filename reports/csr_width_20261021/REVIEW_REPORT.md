# Thu hẹp validation CSR — kết quả hiện hành

Giữ ABI, MMIO decode, START/snapshot và latency. Lockstep thường/-O,
exhaustive arithmetic, SAT thành phần, kiểm tra chu kỳ CPU và routed timing
đều PASS. Các phép kiểm không thay thế full-SoC hoặc board sign-off.

Xem [timing](TIMING_REPORT.md), [gate](verification.json),
[proof](composed_verification.json) và [lockstep](lockstep_verification.json).
Đầu vào cố định cho kiểm thử tương đương nằm trong
[tools/csr_width/reference](../../tools/csr_width/reference/README.md).
Chỉ duy trì report hiện hành; không tạo bản sao report trước mỗi lần biên tập.
