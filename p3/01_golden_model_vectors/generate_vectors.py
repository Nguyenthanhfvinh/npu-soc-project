"""Generate or byte-check the standard independent V0 vector bundle."""
import argparse
from pathlib import Path
from vector_package import HERE, generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE / 'vectors')
    parser.add_argument('--check', action='store_true', help='read-only exact file/byte comparison')
    args = parser.parse_args()
    index = generate(args.out, check=args.check)
    print(f'{"CHECK PASS" if args.check else "GENERATED"}: {len(index["cases"])} GEMM cases, '
          f'{index["request_cases"]} request cases; {args.out}')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        raise SystemExit(f'FAIL: {error}')
