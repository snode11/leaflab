"""Admit the optional measured-branch instrument without duplicating old assets."""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid


_spec = importlib.util.spec_from_file_location('_presenter_extension_base', Path(__file__).with_name('stage_presenter_live.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

MAX_UI = 16 * 1024**2
RECEIPTS = {
    'flowers-74.json': dict(sha256='ddc5ed559d8f9af70de736df81f1d1ca56cdb5e7750559901bd0305d64f0906c', input='9bbb15fcc064710d9f4ea3544a9c9ee32b42ef3f70f21dcb4c10c297b19b3eac'),
    'flowers-4-recovered.json': dict(sha256='b2f261a218582b805f6d420230ea1ece16c62c0db772671b47a8edefc99ffd51', input='ba2b88d5a1152c1612a9c702f898b97ca0b9b6853c0c9e05d899e5a560ec5906'),
}


def independent_copy(source, target, raw):
    """Use APFS copy-on-write when possible, never a shared file inode."""
    cloned = False
    if sys.platform == 'darwin':
        clonefile = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True).clonefile
        clonefile.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        clonefile.restype = ctypes.c_int
        cloned = clonefile(os.fsencode(source), os.fsencode(target), 0) == 0
    if not cloned:
        # clonefile never replaces an existing target; xb also refuses one.
        with Path(target).open('xb') as stream:
            stream.write(raw)
    if Path(target).stat().st_nlink != 1 or Path(target).read_bytes() != raw:
        raise RuntimeError('An independent frozen asset copy failed its readback')
    return cloned


def prepare_extension(base_root, source_root, receipt_root, *, doc_root=None):
    payloads, original = base.prepare(base_root, source_root, doc_root=doc_root, max_ui_bytes=MAX_UI)
    manifest = base.strict_json(payloads['PRESENTER_ASSETS.json'])
    rows = {row['path']: row for row in manifest['files']}
    receipt_rows = []
    for name, pin in RECEIPTS.items():
        raw = base.read_regular(receipt_root, name)
        if base.digest(raw) != pin['sha256']:
            raise ValueError('A pinned branch receipt changed: ' + name)
        value = base.strict_json(raw)
        if (value.get('status') != 'completed' or value.get('id') != value.get('result', {}).get('request_id')
                or value.get('result', {}).get('input', {}).get('sha256') != pin['input']):
            raise ValueError('A pinned branch receipt has the wrong completed binding: ' + name)
        key = 'demo/data/ten-view/' + name
        payloads[key] = raw
        row = dict(path=key, bytes=len(raw), sha256=pin['sha256'], mime='application/json; charset=utf-8')
        rows[key] = row
        receipt_rows.append(row)
    total = sum(row['bytes'] for row in rows.values())
    if total > MAX_UI:
        raise ValueError('The extension exceeded its explicit16MiB UI allowance')
    manifest = dict(schema='leaflab_presenter_static_v1', files=[rows[name] for name in sorted(rows)], total_bytes=total)
    payloads['PRESENTER_ASSETS.json'] = base.encoded(manifest)
    receipt = dict(original, schema='leaflab_presenter_extension_staging_v1',
                   ui_files=len(rows), ui_bytes=total, ui_allowance=MAX_UI,
                   bound_receipts=receipt_rows, inference_or_training=False,
                   source_bundle=str(Path(base_root)),
                   scope='Verified additive UI and exact prior CPU receipts; no models or new scientific results.')
    return payloads, receipt


def stage_extension(base_root, source_root, receipt_root, destination, *, doc_root=None):
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('Refusing to replace an existing presenter bundle')
    if not destination.is_absolute():
        raise ValueError('An explicit absolute destination is required')
    payloads, receipt = prepare_extension(base_root, source_root, receipt_root, doc_root=doc_root)
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    cloned_files, cloned_bytes, written_files, written_bytes = 0, 0, 0, 0
    for name, raw in payloads.items():
        target = destination / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        receipt_name = name.removeprefix('demo/data/ten-view/')
        candidate = Path(receipt_root) / receipt_name if receipt_name in RECEIPTS else Path(base_root) / name
        candidate_root = Path(receipt_root) if receipt_name in RECEIPTS else Path(base_root)
        candidate_name = receipt_name if receipt_name in RECEIPTS else name
        if candidate.exists() and base.read_regular(candidate_root, candidate_name) == raw:
            # Native storage requires st_nlink==1, including in the original
            # bundle. APFS clones share disk extents, never the file identity.
            if independent_copy(candidate, target, raw):
                cloned_files += 1
                cloned_bytes += len(raw)
            else:
                written_files += 1
                written_bytes += len(raw)
        else:
            with target.open('xb') as stream:
                stream.write(raw)
            target.chmod(0o600)
            written_files += 1
            written_bytes += len(raw)
        if base.read_regular(destination, name) != raw:
            raise RuntimeError('Extension readback failed: ' + name)
    receipt.update(cloned_files=cloned_files, cloned_bytes=cloned_bytes,
                   written_files=written_files, written_bytes=written_bytes,
                   payload_files=len(payloads),
                   static_manifest_sha256=base.digest(payloads['PRESENTER_ASSETS.json']))
    target = destination / 'EXTENSION_STAGING_RECEIPT.json'
    with target.open('xb') as stream:
        stream.write(base.encoded(receipt))
    target.chmod(0o600)
    return receipt


def repair_owned_hardlinks(destination, original_root, receipt_root):
    """Once-only byte-identical repair of the known initial QA bundle's links."""
    destination, original_root, receipt_root = map(Path, (destination, original_root, receipt_root))
    marker = destination / 'HARDLINK_REPAIR.json'
    if marker.exists():
        raise FileExistsError('Inspect the existing completed repair marker; do not repeat')
    manifest = base.strict_json((destination / 'PRESENTER_ASSETS.json').read_bytes())
    retained = base.strict_json((destination / 'retained/MANIFEST.json').read_bytes())
    names = [r['path'] for r in manifest['files']] + ['retained/' + r['path'] for r in retained['files']]
    names += ['retained/MANIFEST.json', 'STAGING_RECEIPT.json', 'PRESENTER_ASSETS.json']
    repaired = []
    for name in names:
        target = destination / base.checked_name(name)
        status = target.lstat()
        if status.st_nlink == 1:
            continue
        receipt_name = name.removeprefix('demo/data/ten-view/')
        source = receipt_root / receipt_name if receipt_name in RECEIPTS else original_root / name
        original = source.lstat()
        if target.is_symlink() or source.is_symlink() or (status.st_dev, status.st_ino) != (original.st_dev, original.st_ino):
            raise ValueError('The owned QA link does not match its exact frozen source')
        raw = base.read_regular(destination, name)
        if raw != base.read_regular(source.parent, source.name):
            raise ValueError('The owned QA link changed before repair')
        temporary = target.parent / ('.independent-' + uuid.uuid4().hex)
        try:
            cloned = independent_copy(source, temporary, raw)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        if target.stat().st_nlink != 1 or source.stat().st_nlink != 1 or target.read_bytes() != raw:
            raise RuntimeError('The owned QA link repair did not preserve both independent files')
        repaired.append(dict(path=name, bytes=len(raw), sha256=base.digest(raw), cloned=cloned))
    record = dict(schema='leaflab_owned_link_repair_v1', repaired=repaired,
                  files=len(repaired), bytes=sum(row['bytes'] for row in repaired),
                  original_bytes_preserved=True, native_safety_checks_unchanged=True)
    with marker.open('xb') as stream:
        stream.write(base.encoded(record))
    marker.chmod(0o600)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-root', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--receipt-root', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--doc-root', type=Path)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    payloads, receipt = prepare_extension(args.base_root, args.source_root, args.receipt_root, doc_root=args.doc_root)
    if not args.check_only:
        guard = Path(__file__).resolve().parents[1] / 'storage_guard.py'
        subprocess.run([sys.executable, str(guard), '--preflight', '--incoming-bytes', str(sum(map(len, payloads.values())) + 64 * 1024**2)], check=True)
        receipt = stage_extension(args.base_root, args.source_root, args.receipt_root, args.destination, doc_root=args.doc_root)
    print(json.dumps(receipt, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
