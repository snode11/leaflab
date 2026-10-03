"""Main-only bounded engineering parity smoke; never a scientific quality study."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import resource
import shutil
import signal
import sqlite3
import time

ITEMS = (
    ('00087487f7c3912d0c43a098c5575444', '3ed8ea90fa4af2f7b651beb30eefe84b789bac9684c77503b672de759f70bca7'),
    ('011478acb853b0b7e14b0a43fe7b3e11', '1ca9924d63c84ebbb0198b1b80c3c4c53d0e4d79c8d17d484a700074f66de318'),
)


def parity_recipe(session_factory, images, attempt):
    results = []
    for role in ('vlm', 'initialization', 'specialist'):
        with session_factory(role) as session:
            for item, data in images:
                call = lambda action, function: attempt(role, item, action, function)
                if role == 'specialist':
                    before = call('classifier_before', lambda: session._native['classifier'](data))
                original = call('original', lambda: session.encode_image(data))
                call('reflected', lambda: session.encode_image(data, reflected=True))
                if role == 'vlm':
                    accepted = call('accepted_original', lambda: session._native['accepted_encode_image'](data))
                    if original != accepted: raise ValueError('OpenCLIP original feature parity failed.')
                if role == 'specialist':
                    after = call('classifier_after', lambda: session._native['classifier'](data))
                    if before != after: raise ValueError('Unchanged classifier parity failed.')
                results.append(dict(role=role, item_id=item, passed=True))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not all(p.is_absolute() and p.resolve() == p for p in (args.root, args.workspace, args.out)):
        raise ValueError('Explicit real absolute paths required.')
    if args.out.exists(): raise ValueError('Refusing to overwrite an existing acceptance receipt.')
    # Read-only live-job inspection; never create schema or touch saved records here.
    connection = sqlite3.connect(f'file:{args.workspace / "leaflab.sqlite3"}?mode=ro', uri=True)
    try:
        tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for name in ('jobs', 'evidence_runs', 'robust_runs', 'assistant_jobs', 'curation_jobs'):
            if name in tables:
                if connection.execute(f"SELECT 1 FROM {name} WHERE status IN ('queued','running') LIMIT 1").fetchone():
                    raise ValueError('A required job is active; no competing smoke admitted.')
    finally:
        connection.close()
    if shutil.disk_usage(args.workspace).free < 15 * 2**30 + 256 * 2**20:
        raise ValueError('Insufficient free space for the admitted bound.')
    receipt = dict(schema_version=1, kind='engineering_parity_not_quality', started_at=time.time(),
                   complete=False, image_forward_limit=18, image_forwards=0, text_encodings=0,
                   images=[dict(item_id=i, image_sha256=s) for i, s in ITEMS], attempts=[], native={},
                   code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as stream: json.dump(receipt, stream, sort_keys=True)
    start = time.monotonic()
    def save():
        receipt['elapsed_seconds'] = time.monotonic() - start
        receipt['peak_process_rss_bytes_macos'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        with args.out.open('w') as stream: json.dump(receipt, stream, sort_keys=True, allow_nan=False)
    def expired(*_): raise TimeoutError('Bounded smoke deadline reached.')
    signal.signal(signal.SIGALRM, expired); signal.alarm(7200)
    try:
        from leaflab.curation.features import FeatureSession
        from leaflab.evidence.collection import EvidenceCollection
        collection = EvidenceCollection(args.root)
        images = []
        for item, sha in ITEMS:
            row = collection.get_item(item)
            if row['split'] != 'train' or row['image_sha256'] != sha:
                raise ValueError('Exact source smoke identity differs.')
            data = collection.read_image(item)
            if hashlib.sha256(data).hexdigest() != sha: raise ValueError('Exact source bytes differ.')
            images.append((item, data))
        @contextmanager
        def session_factory(role):
            load_start = time.monotonic()
            with FeatureSession(args.root, role) as session:
                receipt['native'][role] = dict(provenance=session.provenance(), load_seconds=time.monotonic()-load_start)
                save()
                yield session
        def attempt(role, item, action, function):
            if receipt['image_forwards'] >= 18: raise ValueError('Image-forward ceiling reached.')
            receipt['image_forwards'] += 1
            entry = dict(role=role, item_id=item, action=action, complete=False)
            receipt['attempts'].append(entry); save()
            began = time.monotonic(); value = function()
            entry.update(complete=True, seconds=time.monotonic()-began); save()
            return value
        receipt['checks'] = parity_recipe(session_factory, images, attempt)
        receipt['complete'] = receipt['image_forwards'] == 18
    except BaseException as exc:
        receipt['failure_type'] = type(exc).__name__
        # Native exceptions can contain paths; public failure is deliberately bounded.
        receipt['failure'] = 'Acceptance stopped; inspect the failed role/action and owning adapter.'
    finally:
        signal.alarm(0); receipt['finished_at'] = time.time(); save()
    print(json.dumps({k:receipt[k] for k in ('complete','image_forwards','text_encodings','elapsed_seconds','peak_process_rss_bytes_macos')}))
    return 0 if receipt['complete'] else 1


if __name__ == '__main__': raise SystemExit(main())
