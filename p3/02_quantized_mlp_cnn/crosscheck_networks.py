"""Execute synthetic networks through actual P2 engines and independent host C11."""
import argparse
from pathlib import Path
import sys

from artifact_io import integrity, load_case
from cpu_path import CPUPath
from live_network import evaluate, compare, source_paths
from tensor_io import HERE, binary, digest, json_bytes


def run(root, *, stalls=True):
    index = integrity(root)
    results = []
    with CPUPath() as cpu:
        for name, stalled in [(name, False) for name in index['cases']] + ([('mlp_b1', True), ('cnn_b1', True)] if stalls else []):
            print(f'NETWORK {name}; stalled={stalled}', flush=True)
            model, parameters, inp, expected = load_case(root, name)
            before = dict(cpu.calls)
            actual, ledger = evaluate(model, parameters, inp, cpu, stalled=stalled)
            count = compare(actual, expected)
            results.append({'id': name, 'stalled': stalled, 'status': 'PASS', 'intermediate_count': count,
                            'tensor_sha256': {key: digest(binary(t)) for key, t in actual.items()},
                            'argmax': actual['argmax']['data'], 'gemm_ledger': ledger,
                            'cpu_calls': {key: value - before.get(key, 0) for key, value in cpu.calls.items()
                                          if value > before.get(key, 0)}, 'cpu_input_from_actual_previous_layer': True})
        build = cpu.build
    return {'status': 'PASS', 'scope': 'synthetic functional bit-exact; host C11 and actual Python P2 models',
            'python': sys.version, 'optimization': sys.flags.optimize, 'compiler': build,
            'installed_sources': source_paths(), 'physical_signoff': False, 'trained_accuracy_claim': False,
            'runs': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', type=Path, default=HERE / 'artifacts')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--no-stalls', action='store_true')
    args = parser.parse_args()
    result = {'status': 'RUNNING', 'optimization': sys.flags.optimize}
    try:
        result = run(args.artifacts, stalls=not args.no_stalls)
    except Exception as error:
        result.update(status='FAIL', error=str(error))
        raise
    finally:
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_bytes(json_bytes(result))
    print(f'PASS: {len(result["runs"])} complete network runs, every intermediate matched')


if __name__ == '__main__':
    main()
