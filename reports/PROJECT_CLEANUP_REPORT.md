# Kết quả dọn project — 16/11/2026

Đã xóa **10,239 file**, tương đương **4.76 GiB** dung lượng logic; dọn 525 thư mục rỗng.
Project còn khoảng **13.13 GiB**. Đây là tổng kích thước file, không phải phép đo block đĩa vật lý.

| Nhóm đã dọn | GiB |
| --- | ---: |
| Root tool scratch | 0.005 |
| Vivado temporary scratch | 0.000 |
| Superseded antenna repair trial output | 0.124 |
| Superseded R1/failed ASIC proof workspace; historical reports retained | 3.290 |
| Regenerable compilation intermediate; simulator binary retained | 1.097 |
| Python bytecode cache | 0.003 |
| Vivado run-directory duplicate; sealed checkpoints retained | 0.240 |

Giữ nguyên mã nguồn, tài liệu, model/trained artifacts, toolchain, simulator thực thi, checkpoint FPGA được record tham chiếu, proof R2 648 partition và gói upload trong `exports/`.

Đã đối chiếu 17,165 file được bảo vệ: không mất file hoặc thay đổi size/mtime. Hash record tài liệu, manifest P4/IP và HAS đều PASS; 22 tài liệu hiện hành không có liên kết nội bộ hỏng.

Kiểm tra native sau dọn: lineage ba candidate FPGA R2 và CPU gate PASS; ASIC baseline PASS_EDUCATIONAL_BASELINE, EQY/PDR 648/648 PASS. Slow-corner setup và fast-corner hold vẫn OPEN như trước; chưa board/foundry sign-off.

Workspace bulk của proof R1 và thử nghiệm ASIC cũ đã được xóa; log/record lịch sử được giữ nguyên. Muốn tái tạo các workspace đó cần chạy lại driver tương ứng. Cache và file biên dịch trung gian sẽ được sinh lại khi build. Không sửa hash record thực thi để bỏ qua file bị mất.

Chi tiết: [kế hoạch và danh sách file](PROJECT_CLEANUP_PLAN.json), [kết quả kiểm tra](PROJECT_CLEANUP_RESULT.json), [log ASIC](PROJECT_CLEANUP_ASIC_CHECK.log).
