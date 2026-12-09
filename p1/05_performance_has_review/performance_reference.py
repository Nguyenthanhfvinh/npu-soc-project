"""P1-05 V0 analytical cycle/data-movement budget (not RTL or DDR measurements).

Pure standard-library Python 3. Assumes P1-02 R1 D=8 drained K chunks;
P1-03 R1 A/B=512B per chunk, C=256B per output tile;
P1-04 R1 single in-flight job and serial stages.

The lower bounds are conditional on a single accepted AXI data beat per clock,
zero response/setup stalls, one 8-byte collector segment per clock, and no
inter-stage overlap. Do not mistake them for a reachable real-hardware bound
without checking these idealized conditions.
"""
from dataclasses import asdict, dataclass
import argparse
import csv
import json
from pathlib import Path

D = 8
K_TILE = 64
AXI_BEAT_BYTES = 8
A_CHUNK_BYTES = 512
B_CHUNK_BYTES = 512
C_TILE_BYTES = 256
MAX_BURST_BEATS = 16
MAX_M, MAX_N, MAX_K = 1024, 256, 4096
MAX_ACTIONS = 65536


@dataclass(frozen=True)
class Budget:
    name: str
    m: int
    n: int
    k: int
    tiles: int
    k_chunks: int
    action_count: int
    macs: int
    logical_tensor_bytes: int
    packed_a_bytes: int
    packed_b_bytes: int
    packed_c_bytes: int
    dma_bytes: int
    dma_beats: int
    bursts_at_page_aligned_bases: int
    compute_valid_k_cycles: int
    compute_fixed_k_cycles: int
    collect_cycles: int
    total_valid_k_cycles: int
    total_fixed_k_cycles: int
    effective_pe_util_compute: float
    effective_pe_util_total: float
    packed_vs_logical_ratio: float
    accepted_by_p104_limits: bool


def budget(m: int, n: int, k: int, name: str = "") -> Budget:
    if any(type(v) is not int or v <= 0 for v in (m, n, k)):
        raise ValueError("M/N/K must be positive built-in integers")
    if k > MAX_K:
        raise ValueError("K exceeds P1-02/P1-03 V0 numerical contract")
    q = (k + K_TILE - 1) // K_TILE
    t = ((m + D - 1) // D) * ((n + D - 1) // D)
    actions = t * (3*q+2)
    a = t*q*A_CHUNK_BYTES
    b = t*q*B_CHUNK_BYTES
    c = t*C_TILE_BYTES
    dma_bytes = a+b+c
    beats = dma_bytes // AXI_BEAT_BYTES
    # All tile transfers 512 or 256 bytes, 16 beats max, base 4KiB-aligned;
    # each 512B transfer => 4 bursts, each 256B => 2 bursts.
    bursts = t*(q*8+2)
    macs = m*n*k
    # Drained output-stationary wavefront overhead = 2*(8-1) cycles per chunk.
    valid_cycles = t*(k+q*(2*D-2))
    # Alternate hardware policy: process all 64 padded slots in final chunk.
    fixed_cycles = t*q*(K_TILE+2*D-2)
    collect = t*(C_TILE_BYTES // AXI_BEAT_BYTES)
    total_valid = valid_cycles+beats+collect
    total_fixed = fixed_cycles+beats+collect
    logical_bytes = m*k+k*n+4*m*n
    accepted = (m <= MAX_M and n <= MAX_N and actions <= MAX_ACTIONS)
    return Budget(
        name=name or f"M{m}_N{n}_K{k}", m=m, n=n, k=k,
        tiles=t, k_chunks=q, action_count=actions, macs=macs,
        logical_tensor_bytes=logical_bytes, packed_a_bytes=a,
        packed_b_bytes=b, packed_c_bytes=c, dma_bytes=dma_bytes,
        dma_beats=beats, bursts_at_page_aligned_bases=bursts,
        compute_valid_k_cycles=valid_cycles,
        compute_fixed_k_cycles=fixed_cycles, collect_cycles=collect,
        total_valid_k_cycles=total_valid, total_fixed_k_cycles=total_fixed,
        effective_pe_util_compute=macs/(D*D*valid_cycles),
        effective_pe_util_total=macs/(D*D*total_valid),
        packed_vs_logical_ratio=dma_bytes/logical_bytes,
        accepted_by_p104_limits=accepted,
    )


def estimate_at_mhz(b: Budget, f_mhz: float) -> dict:
    if isinstance(f_mhz, bool) or not isinstance(f_mhz, (int, float)) or not (0 < f_mhz < 1e6):
        raise ValueError("f_mhz must be positive and finite")
    return {"clock_mhz_assumed": f_mhz,
            "ideal_valid_k_us": b.total_valid_k_cycles/f_mhz,
            "ideal_fixed_k_us": b.total_fixed_k_cycles/f_mhz,
            "ideal_valid_k_gmac_per_s": b.macs*f_mhz/(b.total_valid_k_cycles*1000)}


WORKLOADS = [
    ("FC_1x10_K1352", 1, 10, 1352),
    ("Conv_676x8_K9", 676, 8, 9),
    ("MLP_FC1_1x128_K784", 1, 128, 784),
    ("MLP_FC2_1x10_K128", 1, 10, 128),
    ("GEMM_32x16_K128", 32, 16, 128),
    ("GEMM_64x64_K64", 64, 64, 64),
    ("K_TAIL_8x8_K1", 8, 8, 1),
]


def write_report(destination: Path, f_mhz=100.0):
    if not isinstance(destination, Path):
        raise ValueError("destination must be a Path")
    entries=[]
    for name, m,n,k in WORKLOADS:
        item=budget(m,n,k,name)
        entries.append({**asdict(item),**estimate_at_mhz(item, f_mhz)})
    # Validate every row and clock before creating or changing report files.
    destination.mkdir(parents=True, exist_ok=True)
    with (destination/"P1_05_BUDGET.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(entries[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(entries)
    (destination/"P1_05_BUDGET.json").write_bytes((json.dumps(entries,indent=2)+"\n").encode("utf-8"))
    return entries


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=Path(__file__).parent/'reports')
    parser.add_argument('--clock-mhz',type=float,default=100.0)
    args=parser.parse_args()
    rows=write_report(args.out,args.clock_mhz)
    for r in rows:
        print(f"{r['name']:22} T={r['tiles']:4} Q={r['k_chunks']:2} "
              f"Cmin={r['total_valid_k_cycles']:>7} Cfixed={r['total_fixed_k_cycles']:>7} "
              f"DDR_B={r['dma_bytes']:>7} accepted={r['accepted_by_p104_limits']}")
