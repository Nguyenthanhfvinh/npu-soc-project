"""Bind UI measurements to the clean-built RTL binary and compilation sources."""
import hashlib
import json
from pathlib import Path

from build_verified_simulator import project_inputs

HERE=Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_simulator(check_snapshots=False):
    build=HERE/'rtl_build'
    manifest_path=build/'manifest.json'
    if not manifest_path.is_file():
        raise ValueError('Thiếu clean RTL build; chạy build_verified_simulator.py trong Ubuntu WSL.')
    manifest=json.loads(manifest_path.read_text())
    if manifest['status']!='PASS_CLEAN_RTL_BUILD' or manifest['project_sources_sha256']!=project_inputs():
        raise ValueError('RTL/driver build đã đổi; cần dựng lại simulator trước khi đo.')
    binary=build/'npu_cheshire'
    if sha(binary)!=manifest['binary_sha256']:
        raise ValueError('Simulator binary không khớp clean build.')
    for name,digest in manifest['generated_sources_sha256'].items():
        if Path(name).name!=name or sha(build/name)!=digest:
            raise ValueError('Nguồn monitor/harness đã đổi: '+name)
    if sha(build/'build.log')!=manifest['build_log_sha256']:
        raise ValueError('Build log đã đổi.')
    if check_snapshots:
        for original,relative in manifest['source_snapshots'].items():
            path=(HERE/relative).resolve()
            if not path.is_relative_to((build/'source_snapshots').resolve()) or sha(path)!=manifest['native_sources_sha256'][original]:
                raise ValueError('Upstream compilation snapshot mismatch: '+original)
    return binary,manifest,sha(manifest_path)
