"""Reproduce fixed synthetic network parameters, tensors and C arrays from golden."""
import argparse
from pathlib import Path
import re
from golden_network import evaluate
from network_fixtures import PROFILE, inputs, params
from model_schema import validate
from tensor_io import HERE, FORMAT, binary, digest, json_bytes


def _fnv(data, state=2166136261):
    for b in data:
        state = ((state ^ b) * 16777619) & 0xffffffff
    return state


def build():
    files = {'profile.json': json_bytes(PROFILE)}
    all_arrays = []
    parameters = params()
    for model, p in parameters.items():
        validate(model, p)
        files[f'models/{model}.json'] = json_bytes(p)
        for name, item in p.items():
            if isinstance(item, dict) and 'data' in item:
                files[f'models/{model}/{name}.bin'] = binary(item)
                all_arrays.append((f'{model}_{name}', item))
    stats = {}
    cases = inputs()
    for name, case in cases.items():
        inp = case['input']
        expected = evaluate(case['model'], parameters[case['model']], inp)
        files[f'cases/{name}/case.json'] = json_bytes({'format': FORMAT, 'id': name, 'model': case['model'],
            'input': {'shape': inp['shape'], 'dtype': 'i8'}, 'input_seed': case['seed'],
            'input_generation': 'LCG32 high byte, then pixel >> 1 once before export'})
        files[f'cases/{name}/input.bin'] = binary(inp)
        all_arrays.append((f'{name}_input', inp))
        descriptors = {}
        for key, t in expected.items():
            files[f'cases/{name}/expected/{key}.bin'] = binary(t)
            descriptors[key] = {'shape': t['shape'], 'dtype': t['dtype']}
            all_arrays.append((f'{name}_expected_{key}', t))
        files[f'cases/{name}/expected.json'] = json_bytes(descriptors)
        prefix = 'fc1' if case['model'] == 'mlp' else 'conv'
        quant, activation = expected[prefix + '.quant']['data'], expected[prefix + '.relu']['data']
        stats[name] = {'values': len(quant), 'quant_at_endpoint': sum(x in (-128, 127) for x in quant),
                       'relu_zero': activation.count(0), 'relu_nonzero': sum(x != 0 for x in activation),
                       'relu_distinct': len(set(activation))}
        if not (0 < stats[name]['relu_nonzero'] < len(activation) and stats[name]['relu_distinct'] >= 4 and
                stats[name]['quant_at_endpoint'] * 4 < len(quant)):
            raise ValueError('fixed artifact fails predeclared nondegeneracy criterion: ' + name)
    header = ['#ifndef NPU_P302_FIRMWARE_VECTORS_H', '#define NPU_P302_FIRMWARE_VECTORS_H', '#include <stdint.h>',
              '/* Synthetic data and expected tensors; not trained weights or a device driver. */']
    smoke = ['#include "firmware_vectors.h"', '#include <inttypes.h>', '#include <stdio.h>',
             'static uint32_t feed(uint32_t h, uint8_t b) { return (h ^ b) * UINT32_C(16777619); }',
             'int main(void) { uint32_t h = UINT32_C(2166136261);']
    checksum = 2166136261
    for name, t in all_arrays:
        symbol = 'p302_' + re.sub('[^a-zA-Z0-9_]', '_', name)
        ctype = 'int8_t' if t['dtype'] == 'i8' else 'int32_t'
        header.append(f'static const {ctype} {symbol}[{len(t["data"])}] = {{')
        header.extend('    ' + ', '.join(str(v) for v in t['data'][start:start + 16]) + ','
                      for start in range(0, len(t['data']), 16))
        header.append('};')
        if t['dtype'] == 'i8':
            smoke.append(f'for (size_t i=0;i<{len(t["data"])};++i) h=feed(h,(uint8_t){symbol}[i]);')
        else:
            smoke.append(f'for (size_t i=0;i<{len(t["data"])};++i) for (unsigned b=0;b<4;++b) '
                         f'h=feed(h,(uint8_t)((uint32_t){symbol}[i]>>(8*b)));')
        checksum = _fnv(binary(t), checksum)
    header.append('#endif')
    smoke += [f'if (h != UINT32_C({checksum})) return 1;', 'printf("%08" PRIx32 "\\n",h); return 0; }']
    files['firmware_vectors.h'] = ('\n'.join(header) + '\n').encode('ascii')
    files['firmware_smoke.c'] = ('\n'.join(smoke) + '\n').encode('ascii')
    files['index.json'] = json_bytes({'format': FORMAT, 'provenance': 'synthetic', 'cases': list(cases),
        'models': list(parameters), 'distribution': stats, 'firmware_fnv32': checksum,
        'files': {name: {'bytes': len(data), 'sha256': digest(data)} for name, data in sorted(files.items())}})
    files['SHA256SUMS.txt'] = ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(files.items())).encode('ascii')
    return files


def generate(root, check=False):
    root = Path(root)
    expected = build()
    if root.is_symlink() or any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('artifact symlinks forbidden')
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    if check:
        if actual != set(expected) or any((root / name).read_bytes() != data for name, data in expected.items()):
            raise ValueError('artifact bytes/file set stale or corrupted')
    else:
        if actual - set(expected):
            raise ValueError('unmanaged output files; use a new/empty directory')
        for name, data in expected.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE / 'artifacts')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    count = generate(args.out, args.check)
    print(f'{"CHECK PASS" if args.check else "GENERATED"}: {count} files; 3 synthetic network cases')


if __name__ == '__main__':
    main()
