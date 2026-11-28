"""Cross-check the installed P1-02 R1 arithmetic using a 32-case independent set.
Run after placing P1-03 beside p1/02_pe_array_dataflow/ in the user's project.
"""
import importlib.util
from pathlib import Path
import random
import sys
from scratchpad_dma_reference import pack_operands, compute_packed_gemm, unpack_outputs

p102_file = Path(__file__).resolve().parent.parent / '02_pe_array_dataflow' / 'systolic_reference.py'
if not p102_file.is_file():
    raise SystemExit(f"P1-02 R1 sibling model not found: {p102_file}")
spec = importlib.util.spec_from_file_location('p102_v0_r1', p102_file)
p102 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p102)

rng = random.Random(1032026)
shapes = [(1, 10, 1352), (17, 19, 21), (1, 1, 4096)]
for _ in range(29):
    shapes.append((rng.randint(1, 19), rng.randint(1, 19), rng.randint(1, 28)))
for number, (m,n,k) in enumerate(shapes, 1):
    a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(m)]
    b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
    pa, pb = pack_operands(a,b)
    output = unpack_outputs(compute_packed_gemm(pa,pb,m,n,k),m,n,k)
    ref = p102.matmul_ref(a,b)
    systolic, _cycles = p102.ideal_systolic_gemm(a,b,chunk=64,dim=8)
    if output != ref or output != systolic:
        raise SystemExit(f"FAIL case {number} {m}x{n}x{k}")
print(f"PASS: {len(shapes)} independent shapes agree with P1-02 R1 matmul_ref and ideal_systolic_gemm")
