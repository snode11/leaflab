"""Verify the packaged payload without installing anything or loading models."""
import hashlib
import json
from pathlib import Path


def verify(root):
    manifest = json.loads((root/'MANIFEST.json').read_text())
    expected = {r['path']: r for r in manifest['files']}
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()
              and p.name != '.DS_Store' and '__pycache__' not in p.parts and p.name != 'MANIFEST.json'}
    if actual != set(expected):
        raise ValueError(f'File set differs: missing={set(expected)-actual}, extra={actual-set(expected)}')
    total = 0
    for name, row in expected.items():
        path = (root/name).resolve()
        if not path.is_relative_to(root.resolve()) or path.is_symlink():
            raise ValueError('Unsafe payload path')
        data = path.read_bytes()
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError(f'Byte mismatch: {name}')
        total += len(data)
    return len(expected), total


if __name__ == '__main__':
    count, total = verify(Path(__file__).resolve().parent)
    print(f'PASS: {count} payload files, {total} bytes; every size and SHA-256 matches.')
