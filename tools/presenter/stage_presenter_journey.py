"""Add a versioned, small UI release to an already running presenter.

Old UI members, retained assets, workspace/jobs, native process and allowance
are never replaced. The only shared mutation is an atomic manifest extension,
after every new member exists. A partial/uncertain release is never retried.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

_spec = importlib.util.spec_from_file_location('_journey_static_base', Path(__file__).with_name('stage_presenter_live.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
MAX_ADDITIONAL = 1024**2
MAX_UI = 16 * 1024**2


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare_journey(root, source, release):
    root, source = Path(root), Path(source)
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,40}', release):
        raise ValueError('An explicit safe release name is required')
    for directory in (root, source):
        if not directory.is_absolute() or directory.is_symlink() or directory.resolve(strict=True) != directory:
            raise ValueError('A canonical regular release root is required')
    demo = root / 'demo'
    if demo.is_symlink() or not demo.is_dir() or demo.resolve(strict=True) != demo:
        raise ValueError('The existing demo destination must be a canonical directory')
    before = base.read_regular(root, 'PRESENTER_ASSETS.json')
    manifest = base.strict_json(before)
    rows = manifest.get('files')
    if manifest.get('schema') != 'leaflab_presenter_static_v1' or not isinstance(rows, list):
        raise ValueError('The original static manifest is unavailable')
    names = [row['path'] for row in rows]
    if len(set(names)) != len(names) or 'demo/index.html' not in names:
        raise ValueError('The original static manifest is ambiguous')
    payloads = {}
    for name in ['app.js', 'presenter-view.mjs', 'ten-view.mjs', 'journey.mjs', 'journey.css']:
        raw = base.read_regular(source, name)
        if name == 'app.js':
            text = raw.decode('utf-8')
            for dependency in ['presenter-session.mjs', 'native-client.js', 'crop-geometry.mjs', 'ten-view-data.mjs']:
                original = "'./" + dependency + "'"
                if text.count(original) != 1:
                    raise ValueError('Unexpected source import contract: ' + dependency)
                text = text.replace(original, "'../" + dependency + "'")
            raw = text.encode('utf-8')
        payloads['demo/' + release + '/' + name] = raw
    html = base.read_regular(source, 'index.html').decode('utf-8')
    for old, new in [('href="journey.css"', f'href="{release}/journey.css"'),
                     ('src="app.js"', f'src="{release}/app.js"')]:
        if html.count(old) != 1:
            raise ValueError('Unexpected source entry contract')
        html = html.replace(old, new)
    payloads['demo/' + release + '.html'] = html.encode('utf-8')
    additional = sum(map(len, payloads.values()))
    if additional > MAX_ADDITIONAL:
        raise ValueError('The UI-only release exceeds its one-MiB allowance')
    if any(name in names for name in payloads):
        raise FileExistsError('Inspect the existing release; never overwrite it')
    extended = list(rows)
    for name, raw in payloads.items():
        suffix = Path(name).suffix
        mime = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
                '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8'}[suffix]
        extended.append(dict(path=name, bytes=len(raw), sha256=digest(raw), mime=mime))
    total = sum(row['bytes'] for row in extended)
    if total > MAX_UI:
        raise ValueError('The combined UI exceeds its existing16MiB allowance')
    updated = base.encoded(dict(schema='leaflab_presenter_static_v1', files=extended, total_bytes=total))
    record = dict(schema='leaflab_presenter_journey_release_v1', state='prepared', release=release,
                  entry='/presenter/' + release + '.html', new_files=len(payloads), new_bytes=additional,
                  previous_manifest_sha256=digest(before), manifest_sha256=digest(updated),
                  original_manifest=manifest, new_members=extended[len(rows):],
                  process_restarted=False, native_commands=0, models_or_results_changed=False)
    return payloads, updated, record


def publish_journey(root, source, release):
    root = Path(root)
    payloads, updated, record = prepare_journey(root, source, release)
    marker = root / ('JOURNEY_RELEASE_' + release + '.json')
    directory = root / 'demo' / release
    if marker.exists() or marker.is_symlink() or directory.exists() or directory.is_symlink():
        raise FileExistsError('Inspect the existing release/intent before any recovery')
    for name in payloads:
        path = root / name
        if path.exists() or path.is_symlink():
            raise FileExistsError('An existing release target must not be replaced')
    before = base.read_regular(root, 'PRESENTER_ASSETS.json')
    if digest(before) != record['previous_manifest_sha256']:
        raise ValueError('The static manifest changed during preparation')
    # Durable intent precedes the first UI payload. It is not a success marker.
    with marker.open('xb') as stream:
        stream.write(base.encoded(record))
    marker.chmod(0o600)
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name, raw in payloads.items():
        target = root / name
        with target.open('xb') as stream:
            stream.write(raw)
        target.chmod(0o600)
        if base.read_regular(root, name) != raw:
            raise ValueError('A new UI member failed byte readback')
    if base.read_regular(root, 'PRESENTER_ASSETS.json') != before:
        raise ValueError('A concurrent manifest change prevents activation')
    temporary = root / ('.journey-manifest-' + uuid.uuid4().hex)
    with temporary.open('xb') as stream:
        stream.write(updated)
    temporary.chmod(0o600)
    os.replace(temporary, root / 'PRESENTER_ASSETS.json')
    if base.read_regular(root, 'PRESENTER_ASSETS.json') != updated:
        raise ValueError('The extended static manifest failed readback')
    record['state'] = 'published'
    record['original_manifest_bytes'] = before.decode('utf-8')
    temporary = root / ('.journey-receipt-' + uuid.uuid4().hex)
    with temporary.open('xb') as stream:
        stream.write(base.encoded(record))
    temporary.chmod(0o600)
    os.replace(temporary, marker)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--release', required=True)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    _, _, record = prepare_journey(args.root, args.source, args.release)
    if not args.check_only:
        subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'storage_guard.py'),
                        '--preflight', '--incoming-bytes', str(2 * record['new_bytes'] + 16 * 1024**2)], check=True)
        record = publish_journey(args.root, args.source, args.release)
    print(json.dumps({key: record[key] for key in ['state', 'entry', 'new_files', 'new_bytes',
                     'previous_manifest_sha256', 'manifest_sha256', 'process_restarted', 'native_commands']}, indent=2))


if __name__ == '__main__':
    main()
