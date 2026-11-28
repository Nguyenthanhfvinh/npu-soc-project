"""Artifact integrity and data readers only; never imports golden or CPU code."""
from pathlib import Path, PurePosixPath
from model_schema import validate, validate_input
from tensor_io import HERE, FORMAT, binary, digest, from_binary, strict_json


def safe_file(root, name):
    if type(name) is not str or '\\' in name or ':' in name:
        raise ValueError('unsafe artifact path')
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(p in ('..', '.') for p in path.parts):
        raise ValueError('unsafe artifact path')
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()) or not target.is_file():
        raise ValueError('missing/unsafe artifact file')
    return target


def integrity(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir() or any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('artifact root missing or contains symlinks')
    index = strict_json((root / 'index.json').read_bytes())
    if index['format'] != FORMAT or index['provenance'] != 'synthetic':
        raise ValueError('artifact version/provenance mismatch')
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    expected = set(index['files']) | {'index.json', 'SHA256SUMS.txt'}
    if actual != expected:
        raise ValueError('artifact file set mismatch')
    for name, record in index['files'].items():
        value = safe_file(root, name).read_bytes()
        if record != {'bytes': len(value), 'sha256': digest(value)}:
            raise ValueError('artifact payload digest mismatch: ' + name)
    covered = {}
    for line in (root / 'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
        checksum, name = line.split(maxsplit=1)
        if name in covered:
            raise ValueError('duplicate artifact manifest entry')
        covered[name] = checksum
    if set(covered) != actual - {'SHA256SUMS.txt'}:
        raise ValueError('artifact manifest coverage mismatch')
    if any(digest(safe_file(root, name).read_bytes()) != checksum for name, checksum in covered.items()):
        raise ValueError('artifact manifest digest mismatch')
    return index


def load_case(root, name):
    root = Path(root)
    index = integrity(root)
    if name not in index['cases']:
        raise ValueError('unknown case')
    spec = strict_json(safe_file(root, f'cases/{name}/case.json').read_bytes())
    model = spec['model']
    parameters = strict_json(safe_file(root, f'models/{model}.json').read_bytes())
    validate(model, parameters)
    for key, item in parameters.items():
        if isinstance(item, dict) and set(item) == {'shape', 'dtype', 'data'}:
            if binary(item) != safe_file(root, f'models/{model}/{key}.bin').read_bytes():
                raise ValueError('model JSON/binary mismatch')
    input_tensor = from_binary(spec['input']['shape'], 'i8', safe_file(root, f'cases/{name}/input.bin').read_bytes())
    validate_input(model, input_tensor)
    descriptors = strict_json(safe_file(root, f'cases/{name}/expected.json').read_bytes())
    expected = {key: from_binary(meta['shape'], meta['dtype'],
                safe_file(root, f'cases/{name}/expected/{key}.bin').read_bytes()) for key, meta in descriptors.items()}
    return model, parameters, input_tensor, expected
