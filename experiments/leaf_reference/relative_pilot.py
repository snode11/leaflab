"""Four-condition source-only CPU pilot. Default is a non-mutating dry run."""
import argparse
import hashlib
import json
from pathlib import Path
import time

METHOD_ID = 'relative_leaf_evidence_v1'
CONDITIONS = ('attention', 'uniform', 'shuffled', 'learned')
LABELS = ('early_blight', 'late_blight', 'leaf_mold')
SOURCES = ('plantvillage', 'plantseg')
ENCODER_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
PATH_KEYS = ('training_manifest', 'validation_manifest', 'encoder_weights', 'output')
KEYS = set(PATH_KEYS) | {'method_id', 'phase', 'conditions', 'seed', 'epochs', 'batch_size',
    'image_size', 'learning_rate', 'threads', 'device', 'max_seconds', 'synthetic'}


def _read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    return json.loads(Path(path).read_text(), object_pairs_hook=unique)


def _safe_path(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('nonempty path required')
    candidate = Path(value).absolute()
    if any(p.is_symlink() for p in (candidate, *candidate.parents)):
        raise ValueError('paths must not traverse symlinks')
    return candidate.resolve()


def load_config(path):
    path = _safe_path(str(path))
    config = _read(path)
    for key in PATH_KEYS:
        if config.get(key) is not None:
            config[key] = str(_safe_path(str(path.parent / config[key])))
    return config


def _documents(config):
    if config['synthetic']:
        source, validation = (_read(config[k]) for k in PATH_KEYS[:2])
        if source.get('synthetic') is not True or validation.get('synthetic') is not True:
            raise ValueError('generated manifests require explicit synthetic markers')
    else:
        from .automatic_data import load_whole_image_manifest
        source = load_whole_image_manifest(config['training_manifest'], purpose='train')
        validation = load_whole_image_manifest(config['validation_manifest'], purpose='predict')
    rows = source.get('items', [])
    selected = validation.get('items', [])
    for collection in (rows, selected):
        seen = set()
        for row in collection:
            if (row.get('image_id') in seen or not isinstance(row.get('image_id'), str)
                    or not row['image_id'] or row.get('dataset_id') not in SOURCES
                    or row.get('split') not in ('train', 'validation')
                    or row.get('label_id') not in LABELS or row.get('eligibility') != 'leaf'
                    or not row.get('group_id') or not row.get('image_sha256')):
                raise ValueError('invalid source identity, class, split or organ')
            seen.add(row['image_id'])
    expected = {r['image_id']: r for r in rows if r['split'] == 'validation'}
    if not expected or {r['image_id']: r for r in selected} != expected:
        raise ValueError('validation must exactly match unchanged source validation records')
    train = [r for r in rows if r['split'] == 'train']
    for key in ('image_id', 'group_id', 'image_sha256'):
        if {r[key] for r in train} & {r[key] for r in selected}:
            raise ValueError('source training/validation overlap')
    cells = {(r['dataset_id'], r['label_id']) for r in train}
    if cells != {(source, label) for source in SOURCES for label in LABELS}:
        raise ValueError('all six training source/class cells required')
    if not config['synthetic'] and (len(train), len(selected)) != (580, 138):
        raise ValueError('real source pilot requires the accepted 580/138 cohort')
    return source, validation


def plan(config):
    if not isinstance(config, dict) or set(config) != KEYS:
        raise ValueError('exact local pilot configuration fields required')
    if (config['method_id'] != METHOD_ID or config['phase'] != 'source_pilot'
            or config['conditions'] != list(CONDITIONS) or config['device'] != 'cpu'
            or type(config['synthetic']) is not bool):
        raise ValueError('wrong method, conditions, phase or local device')
    for key in ('seed', 'epochs', 'batch_size', 'image_size', 'threads', 'max_seconds'):
        if type(config[key]) is not int or config[key] < (0 if key == 'seed' else 1):
            raise ValueError('invalid integer training setting')
    if (type(config['learning_rate']) not in (int, float)
            or config['learning_rate'] != .001 or config['max_seconds'] > 7200
            or config['threads'] != 2):
        raise ValueError('pilot recipe or two-hour ceiling changed')
    if not config['synthetic']:
        fixed = dict(seed=20260923, epochs=10, batch_size=16, image_size=448)
        if any(config[k] != value for k, value in fixed.items()):
            raise ValueError('real pilot recipe changed')
    for key in PATH_KEYS:
        if key != 'encoder_weights' or config[key] is not None:
            _safe_path(config[key])
    output = _safe_path(config['output'])
    for value in (config['training_manifest'], config['validation_manifest'], config['encoder_weights']):
        if value and _safe_path(value).is_relative_to(output):
            raise ValueError('output directory must not contain inputs')
    source, validation = _documents(config)
    image_root = Path(source['image_root']).resolve()
    if image_root.is_relative_to(output) or output.is_relative_to(image_root):
        raise ValueError('results must be separate from image storage')
    if not config['synthetic'] or config['encoder_weights'] is not None:
        if config['encoder_weights'] is None:
            raise ValueError('real training needs the pinned local encoder')
        with _safe_path(config['encoder_weights']).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != ENCODER_SHA256:
                raise ValueError('initializer identity differs from accepted pin')
    return dict(method_id=METHOD_ID, fits=4, validation_streams=4, external_predictions=0,
                training_images=sum(r['split']=='train' for r in source['items']),
                validation_images=len(validation['items']), synthetic=config['synthetic'],
                max_seconds=config['max_seconds'], output=str(output))


def _sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _write(path, value):
    from .train import _atomic, _json_bytes
    _atomic(Path(path), lambda stream: stream.write(_json_bytes(value)))


def _producer(config):
    import platform
    from importlib.metadata import version
    names = ('relative.py', 'relative_train.py', 'relative_evaluate.py', 'relative_pilot.py',
             'automatic_data.py', 'automatic_train.py', 'automatic.py', 'models.py',
             'train.py', 'data.py', 'evaluate.py', 'regions.py', 'transforms.py',
             'student_evaluate.py')
    return dict(config=config,
        source_files={name:(Path(__file__).parent/name).read_text() for name in names},
        input_documents={k:_read(config[k]) for k in PATH_KEYS[:2]},
        input_sha256={k:_sha(config[k]) for k in PATH_KEYS[:2]},
        encoder_sha256=_sha(config['encoder_weights']) if config['encoder_weights'] else None,
        environment=dict(python=platform.python_version(), platform=platform.platform(),
            packages={name:version(name) for name in ('torch','torchvision','numpy','Pillow')}))


def _paths(config, condition, stage):
    root = Path(config['output'])
    name = f'{condition}-seed-{config["seed"]}'
    if stage == 'fit':
        return [root/'fits'/name/'selected.pt', root/'fits'/name/'history.json']
    if stage == 'predict':
        target = root/'predictions'/f'{name}.jsonl'
        return [target, target.with_suffix('.jsonl.binding.json')]
    return [root/'evaluation'/f'{name}.json']


def _perform(config, condition, stage, deadline):
    from .relative_train import fit_relative, predict_relative
    from .relative_evaluate import evaluate_relative
    fit = _paths(config, condition, 'fit')[0]
    prediction = _paths(config, condition, 'predict')[0]
    if stage == 'fit':
        result = fit_relative(config['training_manifest'], fit.parent, condition=condition,
            encoder_weights=config['encoder_weights'], epochs=config['epochs'],
            batch_size=config['batch_size'], image_size=config['image_size'],
            learning_rate=config['learning_rate'], threads=config['threads'], seed=config['seed'],
            device='cpu', resume=True, synthetic=config['synthetic'], deadline=deadline)
        if result.get('complete') is False:
            raise TimeoutError('fit saved incomplete progress at the shared deadline')
        if result.get('epochs_done') != config['epochs']:
            raise RuntimeError('fit did not complete the declared epochs')
    elif stage == 'predict':
        predict_relative(fit, config['validation_manifest'], prediction,
            batch_size=config['batch_size'], threads=config['threads'], device='cpu',
            synthetic=config['synthetic'])
    else:
        evaluate_relative(config['validation_manifest'], prediction,
            _paths(config, condition, stage)[0], synthetic=config['synthetic'])


def _verify_recorded(root, outputs):
    for relative, expected in outputs.items():
        path = _safe_path(str(root / relative))
        if not path.is_relative_to(root) or not path.is_file() or _sha(path) != expected:
            raise ValueError('recorded completed output changed or is missing')


def run(config):
    """Run once or resume under the original common deadline, never a new rental."""
    import fcntl
    import shutil
    plan(config)
    root = _safe_path(config['output'])
    existing = root
    while not existing.exists():
        existing = existing.parent
    if shutil.disk_usage(existing).free < 16 * 1024**3:
        raise ValueError('pilot needs 15GiB free headroom plus 1GiB output allowance')
    root.mkdir(parents=True, exist_ok=True)
    with (root/'.pilot.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError('a pilot writer is already active') from error
        state_path, producer_path = root/'state.json', root/'producer.json'
        if not state_path.exists() and any(p.name != '.pilot.lock' for p in root.iterdir()):
            raise ValueError('existing output lacks an authenticated resumable state')
        producer = _producer(config)
        identity = hashlib.sha256(json.dumps(producer, sort_keys=True, allow_nan=False).encode()).hexdigest()
        if state_path.exists():
            state = _read(state_path)
            if state.get('identity') != identity or _read(producer_path) != producer:
                raise ValueError('pilot inputs, code, environment or recipe changed')
            for outputs in state['completed'].values():
                _verify_recorded(root, outputs)
            if state['status'] == 'complete':
                if len(state['completed']) != 12:
                    raise ValueError('incomplete queue marked complete')
                _verify_recorded(root, state['final_outputs'])
                return state
        else:
            started = time.time()
            state = dict(schema_version=1, method_id=METHOD_ID, identity=identity,
                status='running', started_at=started, deadline=started+config['max_seconds'],
                completed={}, current=None)
            _write(producer_path, producer)
            _write(state_path, state)
        try:
            for condition in CONDITIONS:
                for stage in ('fit', 'predict', 'evaluate'):
                    key = f'{condition}:{stage}'
                    if key in state['completed']:
                        continue
                    if time.time() >= state['deadline']:
                        raise TimeoutError('original cumulative pilot deadline reached')
                    state.update(status='running', current=key)
                    _write(state_path, state)
                    _perform(config, condition, stage, state['deadline'])
                    state['completed'][key] = {
                        str(p.relative_to(root)):_sha(p) for p in _paths(config, condition, stage)}
                    _write(state_path, state)
            from .relative_evaluate import pilot_decision
            reports = {c:_read(_paths(config,c,'evaluate')[0]) for c in CONDITIONS}
            decision = root/'decision.json'
            _write(decision, pilot_decision(reports))
            state.update(status='complete', current=None, finished_at=time.time(),
                         final_outputs={'decision.json':_sha(decision)})
            state.pop('error', None)
            _write(state_path, state)
            return state
        except BaseException as error:
            state.update(status='incomplete' if isinstance(error, TimeoutError) else 'failed',
                         error=f'{type(error).__name__}: {str(error)[:300]}')
            _write(state_path, state)
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        result = run(config) if args.run else plan(config)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError) as error:
        parser.exit(2, f'validation: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
