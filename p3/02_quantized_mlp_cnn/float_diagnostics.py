"""Optional synthetic dequantized-network diagnostics; never an integer PASS oracle."""
import argparse
import json
import math
from pathlib import Path
from artifact_io import integrity, load_case
from tensor_io import HERE


def _scale(p, key):
    item = p['scales'][key]
    return item['num'] / item['den']


def _dense(rows, w, bias, weight_scale, bias_scale):
    k, n = w['shape']
    return [[sum(row[q] * (w['data'][q * n + j] * weight_scale) for q in range(k))
             + bias['data'][j] * bias_scale for j in range(n)] for row in rows]


def evaluate_float(model, p, inp):
    sx, sw, sy, wf = [_scale(p, key) for key in ('input', 'weight_hidden', 'hidden_output', 'weight_final')]
    if model == 'mlp':
        count = inp['shape'][0]
        rows = [[float(x) * sx for x in inp['data'][r * 784:(r + 1) * 784]] for r in range(count)]
        first = _dense(rows, p['weights1'], p['bias1'], sw, sx * sw)
        act = [[max(0.0, x) for x in row] for row in first]
        return _dense(act, p['weights2'], p['bias2'], wf, sy * wf)
    if model != 'cnn':
        raise ValueError('unknown diagnostic model')
    image = [float(x) * sx for x in inp['data']]
    weight = p['conv_weights']['data']
    conv = [max(0.0, sum(image[(y + r) * 28 + x + c] * weight[n * 9 + r * 3 + c] * sw
                        for r in range(3) for c in range(3)) + p['conv_bias']['data'][n] * sx * sw)
            for y in range(26) for x in range(26) for n in range(8)]
    pool = [max(conv[((2 * y + dy) * 26 + 2 * x + dx) * 8 + n] for dy in range(2) for dx in range(2))
            for y in range(13) for x in range(13) for n in range(8)]
    return _dense([pool], p['fc_weights'], p['fc_bias'], wf, sy * wf)


def run(root):
    index = integrity(root)
    results = []
    for name in index['cases']:
        model, p, inp, expected = load_case(root, name)
        reference = evaluate_float(model, p, inp)
        key = 'fc2.logits' if model == 'mlp' else 'fc.logits'
        quantized = [v * _scale(p, 'logits') for v in expected[key]['data']]
        floats = [v for row in reference for v in row]
        errors = [abs(a - b) for a, b in zip(quantized, floats)]
        if any(not math.isfinite(x) for x in errors):
            raise ValueError('nonfinite diagnostic result')
        argmax = [max(range(len(row)), key=row.__getitem__) for row in reference]
        results.append({'id': name, 'max_abs_logit_error': max(errors), 'mean_abs_logit_error': sum(errors) / len(errors),
                        'argmax_matches': sum(a == b for a, b in zip(argmax, expected['argmax']['data'])),
                        'samples': len(argmax), 'float_argmax': argmax, 'integer_argmax': expected['argmax']['data']})
    return {'diagnostic_only': True, 'source': 'dequantized synthetic integer inputs/weights/bias; not a trained float model',
            'classification_accuracy_claim': False, 'affects_integer_pass': False, 'cases': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', type=Path, default=HERE / 'artifacts')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = run(args.artifacts)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print('DIAGNOSTIC ONLY: no agreement/error threshold participates in integer PASS')
