"""Named deterministic stimuli; these are data, not instructions or model code."""
from golden_reference import Job, U64, sizes

BASES = (0x100000, 0x400000, 0x700000)


def matrices(m, n, k, seed):
    """LCG32: state=(1664525*state+1013904223) mod 2^32, byte=state>>24."""
    state = seed

    def value():
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xffffffff
        return (state >> 24) - 128

    return [[value() for _ in range(k)] for _ in range(m)], [[value() for _ in range(n)] for _ in range(k)]


def cases():
    rows = []

    def add(name, a, b, description, *, padding=0, bases=BASES, seed=None):
        rows.append({'id': name, 'a': a, 'b': b, 'description': description,
                     'padding': padding, 'bases': bases, 'seed': seed})

    add('scalar_positive', [[-128]], [[-128]], 'Hand checkpoint: 16384')
    add('scalar_negative', [[-128]], [[127]], 'Hand checkpoint: -16256')
    add('mixed_signed', [[1, -2, 3], [-4, 5, -6]], [[7, -8, 9], [10, 11, -12], [-13, 14, 15]],
        'Hand checkpoint: [[-52,12,78],[100,3,-186]]')
    add('zero_output', [[0] * 65 for _ in range(3)], matrices(3, 9, 65, 4)[1], 'Zero product with M/N/K tails', seed=4)
    add('chunk_cancellation', [[1] * 65], [[1] for _ in range(64)] + [[-64]],
        'Hand checkpoint: 64-64=0 across the K64 boundary')
    for name, m, n, k, seed, padding, bases in (
        ('k63', 1, 2, 63, 63, 0, BASES),
        ('k64', 8, 8, 64, 64, 0, BASES),
        ('k65_m_tail', 9, 1, 65, 65, 0, BASES),
        ('mn7', 7, 7, 9, 7, 0, BASES),
        ('mn9', 9, 9, 1, 9, 0, BASES),
        ('tail_17x19x65', 17, 19, 65, 1719, 0, BASES),
        ('dirty_1x10x65', 1, 10, 65, 110, 0xa5, BASES),
        ('dirty_17x19x65', 17, 19, 65, 1719, 0xff, BASES),
        ('fc_1x10x1352', 1, 10, 1352, 1352, 0, BASES),
        ('cnn_676x8x9', 676, 8, 9, 676, 0, BASES),
        ('page_edge', 1, 10, 65, 4095, 0, (0x100ff8, 0x400ff8, 0x700ff8)),
        ('above_4g', 1, 2, 9, 32, 0, tuple(x + (1 << 32) for x in BASES)),
        ('u64_end', 1, 1, 1, 64, 0, (BASES[0], BASES[1], U64 - 256)),
    ):
        a, b = matrices(m, n, k, seed)
        add(name, a, b, f'Deterministic {m}x{n}x{k}; padding byte={padding}', padding=padding, bases=bases, seed=seed)
    add('k4096_positive', [[-128] * 4096], [[-128] for _ in range(4096)], 'Hand checkpoint: 67108864')
    add('k4096_negative', [[-128] * 4096], [[127] for _ in range(4096)], 'Hand checkpoint: -66584576')
    return rows


def exact_regions(job):
    s = sizes(job.m, job.n, job.k)
    return tuple((base, base + length) for base, length in zip(
        (job.a_base, job.b_base, job.c_base), (s['a_bytes'], s['b_bytes'], s['c_bytes'])))


def request_cases():
    # Expected error numbers are explicit checkpoints, not obtained from the oracle.
    base = dict(m=1, n=1, k=1, a_base=BASES[0], b_base=BASES[1], c_base=BASES[2])
    full = ((0, U64),)  # Synthetic validation fixture, NOT a platform memory map.
    rows = []

    def add(name, changes, error, *, regions=full, bits=64, count=0):
        job = Job(**(base | changes))
        rows.append({'id': name, 'job': job, 'regions': regions, 'address_bits': bits,
                     'expected_error': error, 'expected_actions': count})

    for dim in ('m', 'n', 'k'):
        add('zero_' + dim, {dim: 0}, 1)
    for dim, value in (('m', 1025), ('n', 257), ('k', 4097)):
        add('over_' + dim, {dim: value}, 1)
    add('action_cap_exact', dict(m=128, n=256, k=2688, b_base=0x2000000, c_base=0x4000000), 0, count=65536)
    add('action_cap_exceeded', dict(m=128, n=256, k=2689, b_base=0x2000000, c_base=0x4000000), 1)
    for field in ('a_base', 'b_base', 'c_base'):
        add('unaligned_' + field, {field: base[field] + 1}, 2)
    add('a_span_overflow', {'a_base': U64 - 8}, 3)
    add('c_span_overflow', {'c_base': U64 - 8}, 3)
    add('ab_overlap', {'b_base': BASES[0]}, 4)
    add('ac_overlap', {'c_base': BASES[0] + 8}, 4)
    add('truncated_allowed_span', {}, 9, regions=((BASES[0], BASES[0] + 504),
                                                (BASES[1], BASES[1] + 512), (BASES[2], BASES[2] + 256)))
    add('high_bits_on_32bit_dma', {'a_base': BASES[0] + (1 << 32)}, 9, regions=((0, 1 << 32),), bits=32)
    add('dimension_precedes_alignment', {'m': 0, 'a_base': BASES[0] + 1}, 1)
    add('a_alignment_precedes_b_overflow', {'a_base': BASES[0] + 1, 'b_base': U64 - 8}, 2)
    add('adjacent_valid_spans', {'b_base': BASES[0] + 512, 'c_base': BASES[0] + 1024}, 0, count=5)
    add('last_uint64_byte_valid', {'c_base': U64 - 256}, 0, count=5)
    return rows
