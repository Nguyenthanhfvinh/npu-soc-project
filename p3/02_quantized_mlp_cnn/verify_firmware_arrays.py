"""Host C11 representation check for generated arrays; not a RISC-V driver test."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from artifact_io import integrity
from tensor_io import digest


def compile_arrays(root):
    root = Path(root).resolve()
    index = integrity(root)
    compiler = shutil.which('gcc')
    if compiler is None:
        raise RuntimeError('GCC required; cannot SKIP firmware array gate')
    with tempfile.TemporaryDirectory(prefix='npu_p302_arrays_') as temp:
        executable = Path(temp) / 'arrays.exe'
        flags = ['-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic']
        command = [compiler, *flags, '-I', str(root), str(root / 'firmware_smoke.c'), '-o', str(executable)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError('generated C arrays compile failed:\n' + result.stdout + result.stderr)
        output = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
        if output.returncode or output.stdout.strip() != f'{index["firmware_fnv32"]:08x}':
            raise ValueError('host C arrays differ from expected binary byte order/checksum')
    return {'status': 'PASS', 'compiler': compiler, 'flags': flags,
            'compiler_version': subprocess.check_output([compiler, '--version'], text=True).splitlines()[0],
            'header_sha256': digest((root / 'firmware_vectors.h').read_bytes()),
            'checksum_fnv32': index['firmware_fnv32'], 'riscv_execution': False}
