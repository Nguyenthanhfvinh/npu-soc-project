"""Bit-width checked controller-to-stage payload, no ready/valid simulator."""
from dataclasses import dataclass
from csr_reference import p104, uint

KINDS = {'READ_A': 0, 'READ_B': 1, 'COMPUTE': 2, 'COLLECT': 3, 'WRITE_C': 4}


@dataclass(frozen=True)
class StageCommand:
    kind: int
    job_id: int
    tile: int
    chunk: int
    addr: int
    byte_count: int
    m_valid: int
    n_valid: int
    k_valid: int
    clear_acc: bool
    last_k: bool


def describe(action, cfg, job_id):
    """Translate one P1 action; refuse corrupted addresses/sizes/indices."""
    if not isinstance(action, p104.Action) or not isinstance(cfg, p104.JobConfig) or not uint(job_id, 32) or p104.validate_job(cfg):
        raise ValueError('invalid action, config or job ID')
    nt = (cfg.n + 7) // 8
    tiles = ((cfg.m + 7) // 8) * nt
    chunks = (cfg.k + 63) // 64
    if type(action.tile) is not int or not 0 <= action.tile < tiles or action.kind not in KINDS:
        raise ValueError('invalid tile or stage')
    has_chunk = action.kind in ('READ_A', 'READ_B', 'COMPUTE')
    if type(action.chunk) is not int or (has_chunk and not 0 <= action.chunk < chunks) or (not has_chunk and action.chunk != -1):
        raise ValueError('invalid chunk')
    if action.kind in ('READ_A', 'READ_B'):
        base = cfg.a_base if action.kind == 'READ_A' else cfg.b_base
        expected = (base + (action.tile * chunks + action.chunk) * 512, 512)
    elif action.kind == 'WRITE_C':
        expected = (cfg.c_base + action.tile * 256, 256)
    else:
        expected = (-1, 256 if action.kind == 'COLLECT' else 0)
    if type(action.addr) is not int or type(action.size) is not int or (action.addr, action.size) != expected:
        raise ValueError('corrupted address or size')
    return StageCommand(KINDS[action.kind], job_id, action.tile, action.chunk if has_chunk else 0,
                        max(0, action.addr), action.size,
                        min(8, cfg.m - (action.tile // nt) * 8),
                        min(8, cfg.n - (action.tile % nt) * 8),
                        min(64, cfg.k - action.chunk * 64) if has_chunk else 0,
                        action.kind == 'READ_A' and action.chunk == 0,
                        has_chunk and action.chunk == chunks - 1)
