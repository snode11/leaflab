"""Build/read back a small source-only v2 kit. No images or model/checkpoint bytes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile

MODULES = ('__init__','balanced','balanced_native','balanced_run','balanced_kit',
           'model','native','training','data','geometry','assets','continuation')
SOURCE_FILES = (
    'src/leaflab/__init__.py',
    *(f'src/leaflab/recognition/{name}.py' for name in MODULES),
    'experiments/leaf_reference/data.py', 'experiments/leaf_reference/qwen_runtime.py',
    'docs/superpowers/specs/2026-10-14-leaflab-balanced-guidance-design.md',
    'docs/superpowers/plans/2026-10-14-leaflab-balanced-guidance.md',
    'docs/research/LEAFLAB_BALANCED_GUIDANCE_RUN.md',
    *(f'tests/leaflab/recognition/test_recognition_{name}.py' for name in
      ('balanced','balanced_native','balanced_run','balanced_kit')),
)


def verify_kit(path):
    path = Path(path)
    if path.stat().st_size > 8*2**20:
        raise ValueError('source kit unexpectedly large')
    with tarfile.open(path) as archive:
        members = archive.getmembers(); names = [m.name for m in members]
        if (len(names) != len(set(names)) or set(names) != set(SOURCE_FILES)|{'kit-inventory.json'}
                or any(not m.isfile() or m.size > 2**20 for m in members)):
            raise ValueError('invalid source-only kit members')
        inventory = json.load(archive.extractfile('kit-inventory.json'))
        records = inventory['files']
        if inventory.get('kind') != 'source_only' or [r['path'] for r in records] != list(SOURCE_FILES):
            raise ValueError('invalid source kit inventory')
        for row in records:
            raw = archive.extractfile(row['path']).read()
            if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
                raise ValueError('source kit checksum mismatch')
    return dict(kind='source_only', files=len(records), raw_bytes=sum(r['bytes'] for r in records),
                bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                every_member_readback='pass', native_execution=False)


def build_kit(repo, output):
    repo = Path(repo).resolve(strict=True); output = Path(output)
    payloads = []
    for name in SOURCE_FILES:
        path = repo/name
        if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_size > 2**20:
            raise ValueError('unsafe source kit file')
        payloads.append((name, path.read_bytes()))
    records = [dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) for name, raw in payloads]
    payloads.append(('kit-inventory.json', (json.dumps(dict(kind='source_only', files=records),indent=2)+'\n').encode()))
    with output.open('xb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for name, raw in payloads:
            info = tarfile.TarInfo(name); info.size = len(raw); info.mode = 0o600
            archive.addfile(info, io.BytesIO(raw))
    return verify_kit(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    receipt = build_kit(args.repo, args.output)
    with Path(str(args.output)+'.readback.json').open('x') as stream:
        json.dump(receipt, stream, indent=2); stream.write('\n')
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__': main()
