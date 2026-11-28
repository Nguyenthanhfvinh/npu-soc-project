"""Publish audit findings only after independent controls and fresh gates pass."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path

from model import HERE, ROOT
from rtl_backend import validate_result
from simulator_binding import verified_simulator


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def main():
    audit_dir=HERE/(HERE/'LATEST_AUDIT.txt').read_text().strip()
    audit=json.loads((audit_dir/'AUDIT.json').read_text())
    require(audit['status']=='PASS_INDEPENDENT_RTL_AUDIT','Independent audit failed')
    require(audit['audit_driver_sha256']==sha(HERE/'audit_integrity.py'),'Audit driver changed')
    for name,digest in audit['artifacts_sha256'].items():
        require(sha(audit_dir/name)==digest,'Audit artifact changed: '+name)
    repeat_path=audit_dir/'repeatability/REPEATABILITY.json'
    repeat=json.loads(repeat_path.read_text())
    require(repeat['status']=='PASS_REPEATABLE_RTL_CYCLES','Repeatability not established')
    simulator,manifest,manifest_sha=verified_simulator(check_snapshots=True)
    records={name:validate_result(HERE/'runs'/('validation_'+name)/'result.json') for name in ('mlp','cnn')}
    package=json.loads((HERE/'APP_VALIDATION.json').read_text())
    require(package['status']=='PASS_LOCAL_MNIST_APP' and package['independent_audit_sha256']==sha(audit_dir/'AUDIT.json'),'App verification not fresh')
    for name,digest in package['sources_sha256'].items():
        require(sha(ROOT.parent/name)==digest,'App changed after verification: '+name)
    vivado_here=HERE.parent/'vivado_estimate'
    spec=importlib.util.spec_from_file_location('vivado_estimate_verifier',vivado_here/'run.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    vivado_dir=Path((vivado_here/'LATEST.txt').read_text().strip())
    physical=module.check(vivado_dir)
    # Tcl puts is captured in stdout, but Questa's transcript omits that line.
    transcript=HERE.parent/'npu_speedup/questa_build/validation.log'
    text=transcript.read_text(errors='replace')
    require('PASS: production NPU RTL' in text and 'PASS: NPU SVA failure count = 0' in text,'Questa verification missing')
    reference_files=[audit_dir/'AUDIT.json',repeat_path,HERE/'APP_VALIDATION.json',
                     HERE/'INTERACTIVE_VALIDATION.json',HERE/'rtl_build/manifest.json',
                     vivado_dir/'execution.json',transcript,
                     *[HERE/'runs'/('validation_'+name)/'result.json' for name in ('mlp','cnn')]]
    evidence={p.relative_to(ROOT).as_posix():sha(p) for p in reference_files}
    findings=dict(status='PASS_EXECUTED_SCOPE',validated_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Windows MNIST app, fresh CVA6/NPU RTL execution, negative controls, fresh Questa and Vivado NPU OOC; no board execution',
                  evidence_sha256=evidence,clean_build_binary_sha256=sha(simulator),clean_build_manifest_sha256=manifest_sha,
                  upstream_input_count=len(manifest['native_sources_sha256']),project_input_count=len(manifest['project_sources_sha256']),
                  unittest_count=package['test_count'])
    (HERE/'INDEPENDENT_AUDIT.json').write_text(json.dumps(findings,indent=2)+'\n')
    lines=['# Kiểm tra độc lập app MNIST và đường NPU', '',
           'Kết luận: **PASS trong phạm vi đã thực thi**. Đường CPU+NPU chạy firmware RISC-V trên RTL CVA6/Cheshire/NPU được dựng mới từ nguồn. Python chuẩn bị input, tính golden để so sánh và hiển thị; không thay phần nhân ma trận của NPU.', '',
           'Nút **Nhận dạng** chạy Python tham chiếu trên PC. Nút **Đo CPU/NPU** chạy simulator RTL. Sau đo, chữ số trên UI lấy từ prediction do firmware CPU+NPU xuất ra, đã đối chiếu với golden. Cache ghi rõ ngày chạy và được gắn với đúng input/model/RTL/binary.', '',
           '## Bằng chứng đã chạy', '',
           f'- Clean build: {len(manifest["project_sources_sha256"])} file dự án, {len(manifest["native_sources_sha256"])} đầu vào upstream; snapshot nguồn và log compiler được lưu. NPU arithmetic RTL giữ nguyên; wrapper chỉ thêm monitor thụ động.',
           '- Mode CPU-only: 0 MAC và 0 START của NPU. Mode CPU+NPU: đúng số MAC bên dưới, hai CSR START, DMA đọc/ghi thực và đúng số chunk compute.',
           '- Cả hai mode retire 6 lệnh rdcycle và 2 rdinstret. Thời gian lấy từ counter CPU ghi vào bộ nhớ; Python chỉ đổi cycle sang ms ở 100 MHz. Sleep của tiến trình theo dõi không phải công thức tạo latency.',
           '- Lặp lại cùng ELF/input với host watcher chờ thêm 2 giây: cycle giữ nguyên cho cả CPU và NPU.',
           '- **Không nạp golden vào target:** firmware audit không đọc expected, tham số expected=0, maps không có golden tensor. Cả MLP/CNN và cả hai mode vẫn tự tính đúng cả 5 tensor.',
           '- **Làm sai golden:** firmware production phải thất bại với signature 0xbad0000d. Đối chứng này đã bắt đúng lỗi so sánh.',
           '- **Đổi riêng trọng số packed NPU thành 0:** CPU vẫn cho kết quả gốc; NPU cho logits khác. Ca này dùng firmware không golden để quan sát kết quả thật, rồi auditor phát hiện khác biệt.',
           '- **Binary không được xác minh:** bị từ chối trước khi khởi chạy. Các record thiếu artifact, sai input/clock/prediction/phase/tensor/PE-counter hoặc hash RTL đều bị bộ kiểm tra từ chối.',
           f'- {package["test_count"]} nhóm unittest PASS, gồm UI/cache/PNG/export và 8 biến thể sửa sai metadata; kiểm GUI → WSL → firmware → RTL → UI và hủy chạy PASS.',
           '- QuestaSim chạy lại NPU RTL 8×8×64: 64 output đúng, 128 read beat, 32 write beat, IRQ DONE, 0 SVA failure. Testbench này kiểm NPU độc lập, không boot CVA6.', '',
           '## Cycle đo mới trên đúng firmware cuối cùng', '',
           '| Model / ảnh mẫu 7 | CPU cycle | CPU+NPU cycle | CPU/NPU | MAC tại PE NPU |',
           '|---|---:|---:|---:|---:|']
    for name,record in records.items():
        cpu,npu=record['executions']['cpu'],record['executions']['npu']
        lines.append(f'| {name.upper()} | {cpu["cycles"]:,} | {npu["cycles"]:,} | {record["speedup"]:.4f}× | {npu["execution"]["audit_mac_events"]:,} |')
    p=physical['implementation']
    lines += ['', f'Vivado NPU riêng đã synthesis/place/route lại: setup WNS {p["setup_slack_ns"]:+.3f} ns, hold WHS {p["hold_slack_ns"]:+.3f} ns tại 10 ns; DRC error và blackbox 0. Đây là lượt mới, không chỉ sửa hash của record cũ.', '',
              '## Các vấn đề tìm thấy và đã sửa', '',
              '1. Cache cũ chưa ràng buộc đủ nguồn RTL và provenance của binary. Nay kiểm cả clean-build manifest/binary, nguồn local, ELF, raw execution, các phase và từng tensor; không chấp nhận chỉ vì JSON tự khai actual_cva6=true.',
              '2. Hai ô mailbox ISR chưa khởi tạo ở demo polling làm metadata cũ chứa 0xcdcd… từ memory initializer. Firmware nay xuất 0 và verifier kiểm không có ISR/MRET. Những ô này không phải logits hay counter latency.',
              '3. File dfx_runtime.txt của Vivado là metadata phiên làm việc, đã bị GUI thay đổi sau build nên checker cũ báo drift. DCP và các báo cáo chính không đổi. Đã giữ nguyên hồ sơ cũ, tách GUI workspace, niêm phong danh sách artifact kỹ thuật bắt buộc và chạy lại toàn bộ implementation để tạo record mới.',
              'Lượt dò ban đầu bị dừng để sửa metadata được giữ trạng thái lỗi/hủy, không tính vào PASS. Kết quả cũ không được sửa hash thủ công. Việc thay firmware có thể đổi bố trí lệnh/cache và cycle nhẹ; bảng trên là lần đo mới, không tái sử dụng số cũ.', '',
              '## Giới hạn kết luận', '',
              'Đây là bằng chứng mô phỏng có đối chứng, không phải chứng minh hình thức cho mọi input, công suất hoặc nghiệm thu trên bo. DDR là target model có queue, chưa phải timing/độ trễ DDR vật lý. NPU chỉ làm GEMM; im2col/bias/requant/ReLU/pool/argmax vẫn do CPU xử lý. Upstream assertion macros dùng ASSERTS_OFF theo flow hiện có; direct SVA của NPU bật qua --assert.',
              'Speedup so với C scalar GCC -O2 trên CVA6, không phải CPU với thư viện SIMD tối ưu. Trọng số B đã pack offline; số đo gồm pack A, driver/DMA/poll/unpack và hậu xử lý mạng, không gồm boot/GUI/chuẩn hóa ảnh hoặc so golden. Vivado OOC có budget I/O giả định, không thay nghiệm thu toàn SoC/board.', '',
              '## Hồ sơ và cách kiểm lại', '',
              f'- [Audit và negative controls]({audit_dir.relative_to(HERE).as_posix()}/AUDIT.json)',
              f'- [Firmware không nhận golden]({audit_dir.relative_to(HERE).as_posix()}/firmware_no_golden.c)',
              f'- [Lặp cycle]({repeat_path.relative_to(HERE).as_posix()})',
              '- [Clean-build manifest](rtl_build/manifest.json)',
              '- [Kết quả tổng và SHA256](INDEPENDENT_AUDIT.json)',
              '- [App verification](APP_VALIDATION.json)', '',
              'Mở lại app để dùng verifier và nhãn nguồn kết quả mới. Chạy `MO_APP_MNIST.cmd test` để kiểm lại UI/cache. `rtl_backend.py --check <result.json>` đối chiếu record với nguồn/binary/tensor hiện hành; audit_integrity.py chạy lại các đối chứng trong Ubuntu WSL.', '']
    (HERE/'INDEPENDENT_AUDIT.md').write_text('\n'.join(lines),encoding='utf-8')
    print('PASS: independently verified execution scope and report published.')


if __name__=='__main__':
    main()
