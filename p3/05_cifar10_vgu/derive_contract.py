"""Derive GEMM shapes, schedule, buffer, traffic and numeric bounds for graph.json.

Standard library only. The numbers quoted in SPEC.md are generated here so that the
specification and the proposed graph cannot drift apart silently.

    python p3/05_cifar10_vgu/derive_contract.py            # print the tables
    python p3/05_cifar10_vgu/derive_contract.py --write    # refresh reports/derived.json
    python p3/05_cifar10_vgu/derive_contract.py --check    # fail if derived.json is stale
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GRAPH = HERE / 'graph.json'
DERIVED = HERE / 'reports' / 'derived.json'

W_MAX = 127                 # VGU-Q-03: weights in [-127, 127]
BIAS_MAX = 2 ** 30          # VGU-Q-06
INT32_LIMIT = 2 ** 31
M0_MAX = 2 ** 31 - 1        # VGU-Q-07
PRODUCT_LIMIT = 2 ** 62     # VGU-Q-09


def require(ok, what):
    if not ok:
        raise ValueError(f'graph.json inconsistent at {what}')


def ceil_div(a, b):
    return -(-a // b)


def gemm_row(hw, name, m, n, k, a_max, post):
    t = ceil_div(m, hw['array']) * ceil_div(n, hw['array'])
    q = ceil_div(k, hw['k_tile'])
    a_bytes = t * q * 512
    c_raw = t * 256
    c_vgu = t * 64
    acc_bound = k * a_max * W_MAX
    row = {
        'layer': name, 'M': m, 'N': n, 'K': k, 'post': post,
        'tiles': t, 'k_chunks': q, 'last_chunk_valid_k': k - (q - 1) * hw['k_tile'],
        'm_tail_rows': (-m) % hw['array'], 'n_tail_cols': (-n) % hw['array'],
        'actions': t * (3 * q + 2),
        'a_bytes': a_bytes, 'b_bytes': a_bytes,
        'c_bytes_raw': c_raw, 'c_bytes_vgu': c_vgu if post == 'vgu_relu' else None,
        'macs': m * n * k,
        'acc_abs_bound': acc_bound,
        'acc_plus_bias_bound': acc_bound + BIAS_MAX,
        'product_bound': (acc_bound + BIAS_MAX) * M0_MAX,
    }
    checks = {
        'm_ok': 0 < m <= hw['max_m'], 'n_ok': 0 < n <= hw['max_n'], 'k_ok': 0 < k <= hw['max_k'],
        'actions_ok': row['actions'] <= hw['max_actions'],
        'sum_fits_int32': row['acc_plus_bias_bound'] < INT32_LIMIT,
        'product_fits': row['product_bound'] < PRODUCT_LIMIT,
    }
    window = int(hw['dma_window'][1], 16) + 1 - int(hw['dma_window'][0], 16)
    usable = int(hw['jtag_mailbox'], 16) - int(hw['dma_window'][0], 16)
    checks['buffers_fit_window'] = 2 * a_bytes + c_raw <= min(window, usable)
    row['checks'] = checks
    return row


def derive(graph):
    hw = graph['hardware']
    h, w, c = graph['input']['shape'][1:]
    rows, tensors, params = [], [], 0
    tensors.append({'boundary': 'input', 'shape': [h, w, c], 'dtype': 'i8', 'bytes': h * w * c})
    first = True
    for layer in graph['layers']:
        if layer['op'] == 'conv2d':
            require(layer['in_hw'] == h and layer['cin'] == c, layer['id'])
            k = layer['kernel'] * layer['kernel'] * c
            oh = (h + 2 * layer['pad'] - layer['kernel']) // layer['stride'] + 1
            # Conv1 sees signed input [-128, 127]; later layers see ReLU output [0, 127].
            a_max = 128 if first else 127
            rows.append(gemm_row(hw, layer['id'], oh * oh, layer['cout'], k, a_max, layer['post']))
            params += k * layer['cout'] + layer['cout']
            h = w = oh
            c = layer['cout']
            tensors.append({'boundary': layer['id'] + '.acc', 'shape': [h, w, c], 'dtype': 'i32', 'bytes': 4 * h * w * c})
            tensors.append({'boundary': layer['id'] + '.out', 'shape': [h, w, c], 'dtype': 'i8', 'bytes': h * w * c})
        elif layer['op'] == 'maxpool2d':
            require(layer['in_hw'] == h and layer['c'] == c and h % 2 == 0, layer['id'])
            h = w = h // 2
            tensors.append({'boundary': layer['id'] + '.out', 'shape': [h, w, c], 'dtype': 'i8', 'bytes': h * w * c})
        elif layer['op'] == 'fc':
            require(layer['in_features'] == h * w * c, layer['id'])
            k, n = layer['in_features'], layer['out_features']
            rows.append(gemm_row(hw, layer['id'], 1, n, k, 127, layer['post']))
            params += k * n + n
            tensors.append({'boundary': 'flatten', 'shape': [k], 'dtype': 'i8', 'bytes': k})
            tensors.append({'boundary': layer['id'] + '.acc', 'shape': [n], 'dtype': 'i32', 'bytes': 4 * n})
            tensors.append({'boundary': 'logits', 'shape': [n], 'dtype': 'i32', 'bytes': 4 * n})
            tensors.append({'boundary': 'argmax', 'shape': [1], 'dtype': 'u8', 'bytes': 1})
        first = False
    ab = sum(r['a_bytes'] + r['b_bytes'] for r in rows)
    c_raw = sum(r['c_bytes_raw'] for r in rows)
    c_vgu = sum(r['c_bytes_vgu'] if r['c_bytes_vgu'] is not None else r['c_bytes_raw'] for r in rows)
    totals = {
        'macs': sum(r['macs'] for r in rows), 'actions': sum(r['actions'] for r in rows),
        'gemm_jobs': len(rows), 'parameters': params,
        'ab_read_bytes': ab, 'c_write_bytes_raw_path': c_raw, 'c_write_bytes_vgu_path': c_vgu,
        'dma_payload_raw_path': ab + c_raw, 'dma_payload_vgu_path': ab + c_vgu,
        'all_checks_pass': all(all(r['checks'].values()) for r in rows),
    }
    return {'graph': graph['name'], 'gemm': rows, 'tensors': tensors, 'totals': totals}


def table(d):
    out = ['| Layer | M x N x K | Tiles | Q (last valid K) | Actions | A = B bytes | C raw / VGU bytes | MACs | max abs acc |',
           '|---|---|---:|---|---:|---:|---|---:|---:|']
    for r in d['gemm']:
        vgu = '-' if r['c_bytes_vgu'] is None else str(r['c_bytes_vgu'])
        out.append(f"| {r['layer']} | {r['M']} x {r['N']} x {r['K']} | {r['tiles']} | {r['k_chunks']} ({r['last_chunk_valid_k']}) "
                   f"| {r['actions']} | {r['a_bytes']} | {r['c_bytes_raw']} / {vgu} | {r['macs']} | {r['acc_abs_bound']} |")
    out.append('')
    out.extend(f'{k}: {v}' for k, v in d['totals'].items())
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    d = derive(json.loads(GRAPH.read_text(encoding='utf-8')))
    text = json.dumps(d, indent=2) + '\n'
    if args.write:
        DERIVED.parent.mkdir(exist_ok=True)
        DERIVED.write_text(text, encoding='utf-8', newline='\n')
    print(table(d))
    if not d['totals']['all_checks_pass']:
        print('FAIL: a hardware or numeric bound check failed', file=sys.stderr)
        return 1
    if args.check:
        if not DERIVED.exists() or DERIVED.read_text(encoding='utf-8') != text:
            print('FAIL: reports/derived.json is stale; rerun with --write', file=sys.stderr)
            return 1
        print('CHECK PASS: derived.json matches graph.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
