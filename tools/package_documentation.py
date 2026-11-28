"""Package current documentation for upload without build outputs or tool binaries."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import hashlib
import json
import os
import posixpath
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'exports'
NAME = 'NPU_SoC_Docs_20261118'
CORE = [
    'PROJECT_STATUS_REPORT.md',
    'fpga/zedboard/README.md',
    'reports/do_an_npu/BAO_CAO_CHI_TIET.md',
    'reports/do_an_npu/PHU_LUC_SO_LIEU.md',
    'reports/do_an_npu/NGUON_VA_TRUY_VET.md',
    'reports/architecture/ARCHITECTURE_AND_FLOW.md',
    'reports/do_an_npu/NPU_IP_HAS_v1.0.md',
    'reports/benchmark_20261111/README.md',
    'doc/spec.md',
    'ip_package/npu_v1.0/INTEGRATION_GUIDE.md',
]
PRUNE = {'build', '.build', 'toolchain', 'archive', '__pycache__', 'obj_dir',
         'rtl_build', 'exports', 'before', 'prior_reference', 'prior_publication',
         'asic_before_rebuild', 'r1_baseline_20261115', '.git', '.Xil'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    OUT.mkdir(exist_ok=True)
    selected = set()
    # Keep historical snapshots separate from the current upload collection.
    for directory, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in PRUNE and not d.startswith(('archive_', 'before_'))]
        for name in files:
            if name.endswith('.md'):
                selected.add((Path(directory)/name).relative_to(ROOT).as_posix())
    for folder in ('doc', 'reports/do_an_npu', 'reports/architecture/diagrams',
                   'ip_package/npu_v1.0/doc/figures'):
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                selected.add(p.relative_to(ROOT).as_posix())
    selected.update(['reports/DOCUMENTATION_SOURCES.json', 'reports/DOCUMENTATION_CHECKS.json',
                     'reports/DOCUMENTATION_FRESHNESS.log', 'reports/DOCUMENTATION_P4_FRESHNESS.log',
                     'PROJECT_STATUS_AUDIT.json'])
    # Preserve exactly the small sources and evidence cited by the generated HAS.
    manifest = json.loads((ROOT/'reports/do_an_npu/HAS_BUILD_MANIFEST.json').read_text(encoding='utf-8'))
    for path, expected in manifest['source_sha256'].items():
        if sha((ROOT/path).read_bytes()) != expected:
            raise ValueError('HAS source changed: '+path)
        selected.add(path)
    sources = json.loads((ROOT/'reports/DOCUMENTATION_SOURCES.json').read_text(encoding='utf-8'))
    for path, expected in sources['records'].items():
        if sha((ROOT/path).read_bytes()) != expected:
            raise ValueError('Result record changed: '+path)
        selected.add(path)
    intro = '''# Tổng hợp tài liệu NPU SoC — 18/11/2026

Bản tổng hợp để upload/đọc liền mạch, lấy nguyên nội dung từ tài liệu hiện hành.
Ngày cập nhật dùng Asia/Bangkok; timestamp thực thi trong record giữ UTC.

- **R2 (VCU118 / Cheshire):** ping-pong A/B, COMPUTE chồng LOAD chunk kế. Full SoC FPGA 100 MHz đạt
  setup +0,066 ns, hold +0,011 ns và CPU gate đúng checkpoint (chưa xuất bitstream VCU118).
- **ZedBoard Zynq-7020 (`xc7z020clg484-1`, PS + PL 100 MHz):** nhánh `fpga/zedboard` tối ưu vi kiến trúc
  nâng tần số từ 33,3 MHz lên **100,0 MHz** cho cả wrapper OOC (+0,561 ns WNS) và toàn SoC PS+PL
  (+0,269 ns WNS, +0,029 ns WHS, 12 448 LUT = 23,40%, 10 439 FF = 9,81%, 3 RAMB36E1, 3 DSP48E1),
  đã xuất đầy đủ `.bit`, `.xsa`, `.elf` và vượt qua toàn bộ regression P4/SVA/MNIST (chờ log JTAG thực tế).
- **ASIC (Nangate45):** EQY/PDR 648/648 partition PASS; slow setup và fast hold còn OPEN; chưa foundry sign-off.

Các hợp đồng P0–P3 và đoạn lịch sử R1 giữ đúng phạm vi gốc; không dùng số
lịch sử thay kết quả hiện tại. Audit JSON cũ giữ hash của bản xuất bản trước R2.
Các liên kết tương đối hoạt động đầy đủ hơn khi giải nén gói ZIP cùng thư mục.

'''
    parts = [intro]
    for index, name in enumerate(CORE, 1):
        source = (ROOT/name).read_text(encoding='utf-8')
        parent = posixpath.dirname(name)
        def link(match):
            target = match.group(1)
            if '://' in target or target.startswith(('#', '/', 'mailto:')):
                return match.group(0)
            path, sep, anchor = target.partition('#')
            return ']('+posixpath.normpath(posixpath.join(parent, path))+(sep+anchor if sep else '')+')'
        source = re.sub(r'\]\(([^)]+)\)', link, source)
        parts.append(f'\n\n---\n\n# Phần {index} — {name}\n\nNguồn gốc: `{name}`.\n\n'+source)
    combined = '\n'.join(parts).encode('utf-8')
    (OUT/'DOCS_TONG_HOP.md').write_bytes(combined)
    guide = '''# Bộ tài liệu NPU SoC để upload

Cập nhật 18/11/2026, Asia/Bangkok. Giải nén trước khi mở HTML hoặc các liên kết.

## Chọn file để upload

- Nếu chỉ upload một file văn bản cho AI: `DOCS_TONG_HOP.md` (10 tài liệu chính, gồm cả ZedBoard 100 MHz).
- Nếu cần gửi toàn bộ bộ tài liệu: gửi nguyên file ZIP này.
- Báo cáo/spec tiếng Việt: `reports/do_an_npu/NPU_IP_HAS_v1.0.pdf` (53 trang),
  có bản `.docx`, `.md`, `.html` cùng thư mục và hình trong `has_assets/`.
- Đặc tả tiếng Anh: `doc/NPU_HAS_v0.2.pdf` (30 trang), có `.docx` và `spec.md`.
  Tên file giữ v0.2 để tương thích liên kết; nội dung là draft v0.5 ngày 18/11.
- Triển khai tối ưu 100 MHz trên ZedBoard Zynq-7020: `fpga/zedboard/README.md` và `fpga/zedboard/reports/`.
- Kết quả hiện tại: `PROJECT_STATUS_REPORT.md`.
- Benchmark: `reports/benchmark_20261111/README.md`.
- Nguồn/hash và kiểm tra tài liệu: `reports/DOCUMENTATION_SOURCES.json`,
  `reports/DOCUMENTATION_CHECKS.json`, `UPLOAD_MANIFEST.json`.

## Phạm vi gói

Gồm tài liệu Markdown hiện hành, Word/PDF/HTML, hình, nguồn nhỏ và record JSON
được bản HAS trích dẫn. Giữ cấu trúc đường dẫn repository để thuận tiện truy vết.
Không gồm toàn bộ môi trường mô phỏng, build FPGA/ASIC, checkpoint, bitstream `.bit` lớn, GDS hoặc
toolchain; gói này không đủ để tái chạy toàn dự án hay kiểm toàn bộ freshness.
Một số record dẫn tiếp đến log/artifact chỉ có trong repository gốc.

Các tài liệu milestone/review giữ mốc lịch sử và không thay kết quả R2/ZedBoard hiện tại.
`PROJECT_STATUS_AUDIT.json` là audit cũ trước R2, được giữ nguyên, không phải
xác nhận freshness của bản báo cáo mới. P0–P3 HAS/MAS giữ hợp đồng baseline.
'''.encode('utf-8')
    entries = {name: (ROOT/name).read_bytes() for name in sorted(selected)}
    entries['DOCS_TONG_HOP.md'] = combined
    entries['README_UPLOAD.md'] = guide
    inventory = {'bundle': NAME, 'documentation_date': '2026-11-18',
                 'timezone': 'Asia/Bangkok', 'files': {
                     name: {'bytes': len(data), 'sha256': sha(data)} for name, data in entries.items()}}
    entries['UPLOAD_MANIFEST.json'] = (json.dumps(inventory, ensure_ascii=False, indent=2)+'\n').encode('utf-8')
    target = OUT/(NAME+'.zip')
    with ZipFile(target, 'w', ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in entries.items():
            z.writestr(NAME+'/'+name, data)
    with ZipFile(target) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP integrity failed')
        for name, info in inventory['files'].items():
            if sha(z.read(NAME+'/'+name)) != info['sha256']:
                raise ValueError('ZIP hash differs: '+name)
    print(json.dumps({'zip': str(target), 'bytes': target.stat().st_size,
                      'files': len(entries), 'combined_markdown': str(OUT/'DOCS_TONG_HOP.md'),
                      'combined_bytes': len(combined), 'integrity': 'PASS'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
