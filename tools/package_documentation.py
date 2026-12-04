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
    intro = '''# NPU SoC documentation compilation — 18 November 2026

A compilation for uploading/reading in one piece, taking the content verbatim from the current documents.
Update dates use Asia/Bangkok; execution timestamps in records stay in UTC.

- **R2 (VCU118 / Cheshire):** ping-pong A/B, COMPUTE overlapping the LOAD of the next chunk. Full SoC FPGA 100 MHz achieved
  setup +0.066 ns, hold +0.011 ns and the CPU gate for the exact checkpoint (VCU118 bitstream not yet exported).
- **ZedBoard Zynq-7020 (`xc7z020clg484-1`, PS + PL 100 MHz):** the `fpga/zedboard` branch optimized the microarchitecture,
  raising the frequency from 33.3 MHz to **100.0 MHz** for both the wrapper OOC (+0.561 ns WNS) and the full PS+PL SoC
  (+0.269 ns WNS, +0.029 ns WHS, 12,448 LUT = 23.40%, 10,439 FF = 9.81%, 3 RAMB36E1, 3 DSP48E1),
  exported the complete `.bit`, `.xsa`, `.elf` and passed the full P4/SVA/MNIST regression (awaiting actual JTAG logs).
- **ASIC (Nangate45):** EQY/PDR 648/648 partitions PASS; slow setup and fast hold remain OPEN; no foundry sign-off yet.

The P0–P3 contracts and the R1 history sections keep their original scope; historical
figures are not used in place of current results. The old audit JSON keeps the hashes of the publication before R2.
Relative links work more completely when the ZIP package is extracted into one directory.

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
        parts.append(f'\n\n---\n\n# Part {index} — {name}\n\nSource: `{name}`.\n\n'+source)
    combined = '\n'.join(parts).encode('utf-8')
    (OUT/'DOCS_TONG_HOP.md').write_bytes(combined)
    guide = '''# NPU SoC documentation set for upload

Updated 18 November 2026, Asia/Bangkok. Extract before opening the HTML or following links.

## Choosing files to upload

- To upload a single text file to an AI: `DOCS_TONG_HOP.md` (10 main documents, including ZedBoard 100 MHz).
- To send the whole documentation set: send this ZIP file as is.
- Vietnamese report/spec: `reports/do_an_npu/NPU_IP_HAS_v1.0.pdf` (53 pages),
  with `.docx`, `.md` and `.html` versions in the same directory and figures in `has_assets/`.
- English specification: `doc/NPU_HAS_v0.2.pdf` (30 pages), with `.docx` and `spec.md`.
  The file name keeps v0.2 for link compatibility; the content is draft v0.5 of 18 November.
- Optimized 100 MHz implementation on ZedBoard Zynq-7020: `fpga/zedboard/README.md` and `fpga/zedboard/reports/`.
- Current results: `PROJECT_STATUS_REPORT.md`.
- Benchmark: `reports/benchmark_20261111/README.md`.
- Sources/hashes and documentation checks: `reports/DOCUMENTATION_SOURCES.json`,
  `reports/DOCUMENTATION_CHECKS.json`, `UPLOAD_MANIFEST.json`.

## Package scope

Includes the current Markdown documents, Word/PDF/HTML, figures, small sources and the JSON records
cited by the HAS. The repository path structure is kept for easy tracing.
Does not include the full simulation environment, FPGA/ASIC builds, checkpoints, large `.bit` bitstreams, GDS or
toolchains; this package is not enough to rerun the whole project or check all freshness.
Some records point further to logs/artifacts that only exist in the original repository.

The milestone/review documents keep their historical dates and do not replace the current R2/ZedBoard results.
`PROJECT_STATUS_AUDIT.json` is the old audit from before R2, kept unchanged; it does not
confirm the freshness of the new report. The P0–P3 HAS/MAS keep the baseline contract.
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
