"""Fixed completion-aware campaign; no provider lifecycle or implicit retries.

This is a local POSIX queue. Real execution needs a separately approved rental.
The original wall-clock deadline survives disconnects, idle time and retries.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import stat
import tempfile
import time

ARMS = ('frozen', 'finetune', 'supcon', 'cross_source')
SEEDS = (20260926, 20260927, 20260928)
METHOD_ID = 'leaf_cross_source_campaign_v1'
MAX_SECONDS = 21600
HEADROOM = 15*1024**3


def _now():
    return time.time()


def _utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec='microseconds')


def _epoch(value):
    if type(value) is not str:
        raise ValueError('explicit UTC timestamp required')
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError('invalid UTC timestamp') from None
    if parsed.tzinfo is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError('UTC timestamp required')
    return parsed.timestamp()


def _path(path):
    path = Path(path).absolute()
    if path.resolve() != path or path.is_symlink():
        raise ValueError('real nonsymlink path required')
    return path


def _read(path):
    path = _path(path)
    if not path.is_file():
        raise ValueError('regular complete artifact required')
    before = path.stat(); raw = path.read_bytes(); after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError('artifact changed while reading')
    return raw


def _sha(path):
    return hashlib.sha256(_read(path)).hexdigest()


def _pairs(rows):
    result = {}
    for key, value in rows:
        if key in result: raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def _json(path):
    return json.loads(_read(path), object_pairs_hook=_pairs)


def _write(path, value):
    path = _path(path); path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    fd, temporary = tempfile.mkstemp(prefix='.campaign-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


@contextmanager
def campaign_lock(output_dir, *, suffix='campaign'):
    out = _path(output_dir); out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.parent / ('.'+out.name+'.'+suffix+'.lock')
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('regular single-link campaign lock required')
        try: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError('campaign/launch already active') from None
        yield fd
    finally:
        # Do not unlink: every contender must lock the same inode.
        os.close(fd)


def campaign_jobs():
    jobs = [dict(id='profile', kind='profile')]
    for arm in ARMS:
        for fold in (0, 1, 2, None):
            directory = f'{arm}/'+('final' if fold is None else f'fold-{fold}')
            jobs.append(dict(id='fit:'+directory, kind='fit', arm=arm,
                             fold=fold, seed=SEEDS[0], directory=directory))
    for seed in SEEDS[1:]:
        for arm in ARMS:
            directory = f'repeats/seed-{seed}/{arm}/final'
            jobs.append(dict(id='fit:'+directory, kind='fit', arm=arm,
                             fold=None, seed=seed, directory=directory))
    jobs.append(dict(id='cpu-benchmarks', kind='benchmark'))
    for seed in SEEDS:
        for arm in ARMS:
            directory = f'{arm}/final' if seed == SEEDS[0] else f'repeats/seed-{seed}/{arm}/final'
            jobs.append(dict(id=f'predict:{arm}:{seed}', kind='predict', arm=arm,
                seed=seed, checkpoint=directory+'/selected.pt',
                prediction=f'predictions/{arm}.seed-{seed}.jsonl'))
    return jobs+[dict(id='evaluation', kind='evaluate')]


def code_hashes():
    from .cross_source_campaign_package import source_closure
    root = Path(__file__).resolve().parents[2]
    return {name: hashlib.sha256(raw).hexdigest() for name, raw in source_closure(root).items()}


def rental_guard(rental, deadline, *, now=None):
    """Conservative declared-spend check, not an account or billing query."""
    now = _now() if now is None else now
    keys = {'rate_usd_per_hour', 'started_at_utc', 'observed_at_utc',
            'observed_cumulative_usd', 'allowance_usd', 'reserve_usd',
            'prior_setup_usd', 'cumulative_ceiling_usd'}
    if type(rental) is not dict or set(rental) != keys:
        raise ValueError('complete explicit rental/spend record required')
    start, observed = _epoch(rental['started_at_utc']), _epoch(rental['observed_at_utc'])
    if start > observed+.000001 or observed > now+.000001 or deadline <= now or deadline-start > MAX_SECONDS+.000001:
        raise ValueError('rental timestamps/deadline exceed the cumulative six-hour bound')
    with localcontext() as ctx:
        ctx.prec = 40
        money = {}
        for name in keys-{'started_at_utc', 'observed_at_utc'}:
            value = rental[name]
            if type(value) is not str:
                raise ValueError('explicit decimal-string money fields required')
            try: number = Decimal(value)
            except Exception: raise ValueError('invalid decimal money field') from None
            if not number.is_finite() or number < 0:
                raise ValueError('finite nonnegative money required')
            money[name] = number
        rate = money['rate_usd_per_hour']
        if (rate <= 0 or money['prior_setup_usd'] != 20 or money['reserve_usd'] != 120
                or money['cumulative_ceiling_usd'] != 300
                or money['observed_cumulative_usd'] < money['prior_setup_usd']):
            raise ValueError('fixed ceiling/reserve/setup and known observed spend required')
        projected = money['observed_cumulative_usd']+rate*Decimal(str(deadline-observed))/3600
        rental_total = rate*Decimal(str(deadline-start))/3600
        if (projected+money['reserve_usd'] > money['cumulative_ceiling_usd']
                or rental_total > money['allowance_usd']):
            raise ValueError('rental allowance or cumulative reserve would be exceeded')
        return dict(projected_cumulative_usd=format(projected.normalize(), 'f'),
                    rental_window_cost_usd=format(rental_total.normalize(), 'f'),
                    billing_is_declared_not_verified=True)


def _admission(source, heldout, *, image_root, synthetic):
    from .cross_source_campaign_evaluate import admit_campaign
    bundle = admit_campaign(source, heldout, synthetic=synthetic)
    from .challenger_train import make_folds
    from .cross_source_data import balanced_batches
    folds = make_folds(bundle['source_items'], seed=SEEDS[0])
    for fold in (0, 1, 2, None):
        fitting = [row for row in bundle['source_items'] if row['split'] == 'train'
                   and (fold is None or folds[row['image_id']] != fold)]
        balanced_batches(fitting, seed=SEEDS[0], steps=1)
    root = image_root or _json(heldout)['image_root']
    return dict(source_sha256=bundle['source_manifest_sha256'],
                heldout_sha256=bundle['target_manifest_sha256'],
                source_items=bundle['source_items'], target_items=bundle,
                target_root=str(_path(root)))


def _reference_records(manifest_path):
    """Read only declared small JSON records; never an archive or model file."""
    if manifest_path is None: return {}
    manifest_path = _path(manifest_path); document = _json(manifest_path)
    if type(document.get('included')) is not list or len(document['included']) > 4:
        raise ValueError('bounded declared reference records required')
    records = {}
    for entry in document['included']:
        keys = {'source', 'target', 'predictions', 'binding'}
        if set(entry.get('files', {})) != keys or set(entry.get('sha256', {})) != keys:
            raise ValueError('exact four small reference records required')
        for key, name in entry['files'].items():
            if type(name) is not str: raise ValueError('relative reference record path required')
            path = Path(name)
            if (not path.parts or path.is_absolute() or '..' in path.parts or path.as_posix() != name
                    or '\\' in name or ':' in name or any(ord(c) < 32 for c in name)
                    or path.suffix not in ('.json', '.jsonl') or name == 'admission.json'):
                raise ValueError('safe small reference record path required')
            original = _path(manifest_path.parent/path)
            if not original.is_file() or original.stat().st_size > 8*1024**2:
                raise ValueError('reference record exceeds bounded size or is missing')
            raw = _read(original)
            if hashlib.sha256(raw).hexdigest() != entry['sha256'][key]:
                raise ValueError('reference record digest mismatch')
            records[name] = raw
    return records


def check_campaign(source_manifest, heldout_manifest, encoder_weights, *, output_dir=None,
                   image_root=None, device='cpu', synthetic=False, epochs=20,
                   image_size=224, max_seconds=MAX_SECONDS, references=None, rental=None):
    """Metadata/initializer/code preflight; no runtime construction or outputs."""
    if (type(max_seconds) not in (int, float) or not math.isfinite(max_seconds)
            or not 0 < max_seconds <= MAX_SECONDS):
        raise ValueError('max_seconds deadline must be positive and at most21600')
    if type(synthetic) is not bool or device not in ('cpu', 'cuda'):
        raise ValueError('exact synthetic/device configuration required')
    if (type(epochs) is not int or epochs < 1 or type(image_size) is not int
            or not 64 <= image_size <= 512 or (not synthetic and (epochs, image_size) != (20, 224))):
        raise ValueError('fixed real recipe20epochs/224 required')
    if device == 'cuda' and not synthetic and rental is None:
        raise ValueError('real CUDA requires explicit rental allowance/spend record')
    start = _now()
    if rental is not None:
        start = _epoch(rental.get('started_at_utc'))
        rental_guard(rental, start+max_seconds)
    source, heldout = _path(source_manifest), _path(heldout_manifest)
    admission = _admission(source, heldout, image_root=image_root, synthetic=synthetic)
    if encoder_weights is None and not synthetic:
        raise ValueError('real campaign requires pinned initializer')
    if encoder_weights is not None:
        from .investigator import _initializer_bytes
        _initializer_bytes(encoder_weights)
    references = _path(references) if references is not None else None
    reference_hashes = {name: hashlib.sha256(raw).hexdigest()
                        for name, raw in _reference_records(references).items()}
    binding = dict(source_manifest_sha256=admission['source_sha256'],
        heldout_manifest_sha256=admission['heldout_sha256'],
        initializer_sha256=_sha(encoder_weights) if encoder_weights else None,
        references_sha256=_sha(references) if references else None,
        reference_records_sha256=reference_hashes, code_sha256s=code_hashes(),
        device=device, synthetic=synthetic, epochs=epochs, image_size=image_size,
        max_seconds=float(max_seconds), rental=rental)
    return dict(binding=binding, jobs=campaign_jobs(), admission=admission,
        source_manifest=str(source), heldout_manifest=str(heldout),
        encoder_weights=str(_path(encoder_weights)) if encoder_weights else None,
        image_root=str(_path(image_root)) if image_root else None,
        references=str(references) if references else None,
        output_dir=str(_path(output_dir)) if output_dir is not None else None,
        started_at_utc=_utc(start), deadline_utc=_utc(start+max_seconds))


def _job_paths(job, out):
    if job['kind'] == 'profile': return [out/'profile.json']
    if job['kind'] == 'benchmark': return [out/'cpu-benchmarks.json']
    if job['kind'] == 'fit': return [out/job['directory']]
    if job['kind'] == 'predict':
        path = out/job['prediction']
        return [path, Path(str(path)+'.receipt.json')]
    return [out/'evaluation']


def _snapshot(paths, out):
    result = {}
    for path in paths:
        path = _path(path)
        files = sorted(path.rglob('*')) if path.is_dir() else [path]
        for file in files:
            _path(file)
            if file.is_dir(): continue
            result[file.relative_to(out).as_posix()] = _sha(file)
    if not result: raise ValueError('empty or incomplete job artifacts')
    return result


def _verify_hashes(out, outputs):
    if type(outputs) is not dict or not outputs:
        raise ValueError('nonempty complete artifact hashes required')
    for name, digest in outputs.items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts or path.as_posix() != name:
            raise ValueError('safe relative artifact name required')
        if _sha(out/path) != digest: raise ValueError('completed artifact checksum changed')


def _execute_job(job, context, seconds):
    from .cross_source_runtime import profile_campaign, predict_checkpoint, benchmark_checkpoint
    out = Path(context['output_dir']); binding = context['binding']
    common = dict(image_root=context['image_root'], device=binding['device'],
                  synthetic=binding['synthetic'], image_size=binding['image_size'])
    if job['kind'] == 'profile':
        result = profile_campaign(context['source_manifest'], context['encoder_weights'],
                                  **common, max_seconds=min(120, seconds))
        _write(out/'profile.json', result)
    elif job['kind'] == 'fit':
        from .cross_source_train import fit_cross_source
        fit_cross_source(context['source_manifest'], context['encoder_weights'], out/job['directory'],
            **common, arm=job['arm'], fold=job['fold'], seed=job['seed'],
            epochs=binding['epochs'], max_seconds=min(3600, seconds))
    elif job['kind'] == 'benchmark':
        from .cross_source_data import admit_source
        _, _, rows = admit_source(context['source_manifest'], image_root=context['image_root'],
                                  synthetic=binding['synthetic'])
        row = min((r for r in rows if r['item']['split'] == 'train'), key=lambda r: r['item']['image_id'])
        results = {}
        for arm in ARMS:
            _remaining(context)
            results[arm] = benchmark_checkpoint(out/arm/'final'/'selected.pt', row['path'], repeats=5)
        _write(out/'cpu-benchmarks.json', dict(complete=True, primary_seed=SEEDS[0],
            image_id=row['item']['image_id'], image_sha256=row['item']['image_sha256'], arms=results))
    elif job['kind'] == 'predict':
        predict_checkpoint(out/job['checkpoint'], context['admission']['target_items'],
            context['admission']['target_root'], out/job['prediction'],
            device=binding['device'], max_seconds=min(3600, seconds))
    else:
        from .cross_source_campaign_evaluate import evaluate_campaign
        evaluate_campaign(context['source_manifest'], context['heldout_manifest'], out, out/'evaluation',
            image_root=context['image_root'], synthetic=binding['synthetic'], references=context['references'])


def _validate_job(job, context):
    out = Path(context['output_dir']); binding = context['binding']
    if job['kind'] == 'fit':
        from .cross_source_train import load_cross_source
        _, meta = load_cross_source(out/job['directory']/'selected.pt', device='cpu')
        receipt = _json(out/job['directory']/'receipt.json')
        expected = dict(arm=job['arm'], fold=job['fold'], synthetic=binding['synthetic'],
                        source_manifest_sha256=binding['source_manifest_sha256'])
        if any(meta.get(key) != value for key, value in expected.items()):
            raise ValueError('fit job/authority mismatch')
        config = meta['config']
        if any(config.get(key) != value for key, value in dict(seed=job['seed'],
                epochs=binding['epochs'], image_size=binding['image_size'], device=binding['device']).items()):
            raise ValueError('fit job recipe mismatch')
        from .challenger_train import make_folds
        items = context['admission']['source_items']; folds = make_folds(items, seed=SEEDS[0])
        fitting = sorted(r['image_id'] for r in items if r['split'] == 'train'
                         and (job['fold'] is None or folds[r['image_id']] != job['fold']))
        held = sorted(r['image_id'] for r in items if (r['split'] == 'validation' if job['fold'] is None
                       else r['split'] == 'train' and folds[r['image_id']] == job['fold']))
        if meta['fit_image_ids'] != fitting or meta['held_image_ids'] != held:
            raise ValueError('fit job membership mismatch')
        if set(receipt.get('outputs', {})) != {'selected.pt', 'history.json', 'held_predictions.jsonl'}:
            raise ValueError('complete fit receipt outputs required')
        _verify_hashes(out/job['directory'], receipt['outputs'])
    elif job['kind'] == 'predict':
        from .cross_source_runtime import verify_prediction
        verify_prediction(out/job['prediction'], out/job['checkpoint'], context['admission']['target_items'])
    elif job['kind'] == 'evaluate':
        root = out/'evaluation'; receipt = _json(root/'binding.json')
        expected = dict(schema_version=1, method_id='leaf_cross_source_campaign_evaluation_v1',
            complete=True, source_manifest_sha256=binding['source_manifest_sha256'],
            target_manifest_sha256=binding['heldout_manifest_sha256'],
            reference_manifest_sha256=binding['references_sha256'])
        if any(receipt.get(key) != value for key, value in expected.items()):
            raise ValueError('evaluation completion binding mismatch')
        if set(receipt.get('outputs', {})) != {'report.json', 'development/report.json', 'development/binding.json'}:
            raise ValueError('complete evaluation projection binding required')
        _verify_hashes(root, receipt['outputs'])
    else:
        name = {'profile': 'profile.json', 'benchmark': 'cpu-benchmarks.json',
                'evaluate': 'evaluation/report.json'}[job['kind']]
        report = _json(out/name)
        if report.get('complete') is not True: raise ValueError('complete job report required')
        if job['kind'] == 'profile' and (report.get('synthetic') is not binding['synthetic']
                or report.get('source_manifest_sha256') != binding['source_manifest_sha256']):
            raise ValueError('profile authority mismatch')
        if job['kind'] == 'profile':
            arms = report.get('arms')
            if (type(arms) is not dict or set(arms) != set(ARMS)
                    or report.get('image_size') != binding['image_size']
                    or report.get('encoder_sha256') != binding['initializer_sha256']
                    or report.get('environment', {}).get('device') != binding['device']):
                raise ValueError('complete four-arm profile required')
            for arm in arms.values():
                if (arm.get('batch_size') != 12 or arm.get('views_per_image') != 10
                        or any(arm.get(k) is not True for k in ('finite_gradients', 'optimizer_step', 'model_discarded'))
                        or any(type(arm.get(k)) not in (int, float) or not math.isfinite(arm[k]) or arm[k] < 0
                               for k in ('loss', 'preparation_seconds', 'full_step_seconds'))):
                    raise ValueError('complete finite full-objective profile step required')


def _published_completion(job, out):
    """A published success marker is never treated as a retryable partial."""
    if job['kind'] == 'fit': path = out/job['directory']/'receipt.json'
    elif job['kind'] == 'predict': path = Path(str(out/job['prediction'])+'.receipt.json')
    elif job['kind'] == 'evaluate': path = out/'evaluation'/'binding.json'
    else: path = _job_paths(job, out)[0]
    if not path.exists(): return False
    try: return _json(path).get('complete') is True
    except (ValueError, AttributeError):
        raise ValueError('published completion marker corrupt; owner inspection required') from None


def _verify_inputs(context):
    expected = context['binding']
    for path_key, hash_key in (('source_manifest', 'source_manifest_sha256'),
                              ('heldout_manifest', 'heldout_manifest_sha256'),
                              ('encoder_weights', 'initializer_sha256'),
                              ('references', 'references_sha256')):
        path = context.get(path_key)
        if path is not None and _sha(path) != expected[hash_key]:
            raise ValueError('campaign input bytes changed')
    if code_hashes() != expected['code_sha256s']:
        raise ValueError('campaign code changed')
    if {name: hashlib.sha256(raw).hexdigest() for name, raw in
            _reference_records(context.get('references')).items()} != expected['reference_records_sha256']:
        raise ValueError('reference input records changed')


def _remaining(context):
    now = _now(); deadline = _epoch(context['deadline_utc'])
    remaining = deadline-now
    if '_monotonic_deadline' in context:
        remaining = min(remaining, context['_monotonic_deadline']-time.monotonic())
    if now+.000001 < _epoch(context['started_at_utc']) or remaining <= 0:
        raise TimeoutError('persistent cumulative campaign deadline expired or clock regressed')
    if context['binding']['rental'] is not None:
        rental_guard(context['binding']['rental'], deadline, now=now)
    return remaining


def _open_context(context, resume):
    out = Path(context['output_dir'])
    if out.exists():
        if not resume: raise ValueError('campaign exists; explicit resume required')
        previous = _json(out/'queue.json')
        if (previous.get('binding') != context['binding'] or previous.get('jobs') != context['jobs']
                or previous.get('method_id') != METHOD_ID):
            raise ValueError('campaign input/code/recipe/queue changed')
        context.update(started_at_utc=previous['started_at_utc'], deadline_utc=previous['deadline_utc'])
        if abs(_epoch(context['deadline_utc'])-_epoch(context['started_at_utc'])-context['binding']['max_seconds']) > .000001:
            raise ValueError('persisted deadline differs from original bound')
        state = _json(out/'queue-state.json')
        if state.get('queue_sha256') != _sha(out/'queue.json'):
            raise ValueError('original queue/deadline binding changed')
    else:
        if resume: raise ValueError('no prepared campaign to resume')
        _remaining(context)
        ancestor = out.parent
        while not ancestor.exists(): ancestor = ancestor.parent
        if shutil.disk_usage(ancestor).free < HEADROOM+500*1024**2:
            raise ValueError('campaign needs15GiB headroom plus500MiB artifacts')
        out.mkdir(parents=True)
        _write(out/'queue.json', dict(schema_version=1, method_id=METHOD_ID,
            binding=context['binding'], jobs=context['jobs'],
            started_at_utc=context['started_at_utc'], deadline_utc=context['deadline_utc']))
        state = dict(status='prepared', active=None, jobs={}, last_observed_utc=context['started_at_utc'],
                     queue_sha256=_sha(out/'queue.json'))
        _write(out/'queue-state.json', state)
    return state


def _preserve_attempt(paths, out, job_id, attempt, state_entry):
    destination = out/'attempts'/job_id.replace(':', '_').replace('/', '_')/f'attempt-{attempt}'
    if destination.exists(): raise ValueError('preserved attempt already exists; owner inspection required')
    destination.mkdir(parents=True)
    _write(destination/'attempt.json', state_entry)
    for index, path in enumerate(paths):
        if path.exists() or path.is_symlink():
            _path(path)
            path.rename(destination/f'{index}-{path.name}')


def _export(campaign_dir, source, heldout, archive):
    from .cross_source_campaign_export import export_campaign
    return export_campaign(campaign_dir, source, heldout, archive)


def _verify_archive(archive):
    from .cross_source_campaign_export import verify_campaign_archive
    return verify_campaign_archive(archive)


def _finish(context, state, retry_failed):
    out = Path(context['output_dir']); archive = out.with_name(out.name+'.tar.gz')
    side = Path(str(archive)+'.json'); ready_path = out/'ready-for-export.json'
    entry = state.get('export')
    if entry is not None:
        # A fully published archive after a worker crash can be verified, never regenerated.
        if archive.exists() and side.exists() and ready_path.exists():
            _verify_hashes(out, _json(ready_path)['outputs']); result = _verify_archive(archive)
            return _complete(context, archive, result)
        if not retry_failed or entry['attempt'] >= 1:
            raise ValueError('partial export needs explicit bounded retry or owner intervention')
        _remaining(context)
        _preserve_attempt([archive, side, ready_path], out, 'export', entry['attempt'], entry)
        attempt = entry['attempt']+1
    else:
        if any(p.exists() for p in (archive, side, ready_path)):
            raise ValueError('unexpected export files; preserve and inspect')
        attempt = 0
    state.update(status='exporting', active='export', export=dict(attempt=attempt))
    _write(out/'queue-state.json', state)
    outputs = {}
    for entry in state['jobs'].values(): outputs.update(entry['outputs'])
    if context['references'] is not None:
        records = _reference_records(context['references'])
        records['admission.json'] = _read(context['references'])
        for name, raw in records.items():
            reference = out/'references'/name
            _path(reference); reference.parent.mkdir(parents=True, exist_ok=True)
            if reference.exists():
                if _read(reference) != raw: raise ValueError('reference export copy changed')
            else:
                with reference.open('xb') as stream:
                    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            outputs.update(_snapshot([reference], out))
    outputs.update(_snapshot([out/'queue.json', out/'queue-state.json'], out))
    _verify_hashes(out, outputs)
    _write(ready_path, dict(schema_version=1, method_id=METHOD_ID, complete=True,
        synthetic=context['binding']['synthetic'], completed_fits=24, prediction_streams=12,
        source_manifest_sha256=context['binding']['source_manifest_sha256'],
        heldout_manifest_sha256=context['binding']['heldout_manifest_sha256'],
        code_sha256s=context['binding']['code_sha256s'], outputs=outputs))
    _remaining(context)
    _export(out, context['source_manifest'], context['heldout_manifest'], archive)
    _remaining(context)
    return _complete(context, archive, _verify_archive(archive))


def _complete(context, archive, result):
    out = Path(context['output_dir'])
    complete = dict(schema_version=1, method_id=METHOD_ID, complete=True, ready_for_backup=True,
        synthetic=context['binding']['synthetic'], completed_fits=24, prediction_streams=12,
        queue_sha256=_sha(out/'queue.json'), ready_sha256=_sha(out/'ready-for-export.json'),
        archive=str(archive), archive_sha256=result['archive_sha256'],
        provider_stop_performed=False, deadline_utc=context['deadline_utc'])
    _write(out/'completion.json', complete)
    return complete


def run_campaign(source_manifest, heldout_manifest, encoder_weights, output_dir, *, image_root=None,
                 device='cpu', synthetic=False, epochs=20, image_size=224, max_seconds=MAX_SECONDS,
                 resume=False, references=None, rental=None, retry_failed=False):
    """One continuous queue. At most one explicit retry for each preserved job."""
    if any(type(flag) is not bool for flag in (resume, retry_failed)) or (retry_failed and not resume):
        raise ValueError('retry requires explicit resume and built-in boolean flags')
    context = check_campaign(source_manifest, heldout_manifest, encoder_weights, output_dir=output_dir,
        image_root=image_root, device=device, synthetic=synthetic, epochs=epochs, image_size=image_size,
        max_seconds=max_seconds, references=references, rental=rental)
    out = Path(context['output_dir'])
    with campaign_lock(out):
        state = _open_context(context, resume)
        if (out/'completion.json').exists():
            complete = _json(out/'completion.json')
            if (complete.get('queue_sha256') != _sha(out/'queue.json')
                    or complete.get('ready_sha256') != _sha(out/'ready-for-export.json')
                    or complete.get('ready_for_backup') is not True
                    or complete.get('complete') is not True
                    or complete.get('method_id') != METHOD_ID
                    or complete.get('completed_fits') != 24 or complete.get('prediction_streams') != 12
                    or complete.get('synthetic') is not synthetic
                    or complete.get('deadline_utc') != context['deadline_utc']
                    or complete.get('archive') != str(out.with_name(out.name+'.tar.gz'))):
                raise ValueError('campaign completion binding changed')
            _verify_hashes(out, _json(out/'ready-for-export.json')['outputs'])
            verified = _verify_archive(complete['archive'])
            if verified['archive_sha256'] != complete.get('archive_sha256'):
                raise ValueError('archive identity changed')
            for job in context['jobs']: _validate_job(job, context)
            return complete
        _remaining(context)
        if _now()+.000001 < _epoch(state['last_observed_utc']):
            raise TimeoutError('clock regressed since previous attempt')
        context['_monotonic_deadline'] = time.monotonic()+_remaining(context)
        # Verify ALL completed artifacts before any new job or retry mutation.
        for job in context['jobs']:
            entry = state['jobs'].get(job['id'])
            if entry is not None and entry.get('status') == 'complete':
                _verify_hashes(out, entry['outputs']); _validate_job(job, context)
                if _snapshot(_job_paths(job, out), out) != entry['outputs']:
                    raise ValueError('completed job file set changed')
        try:
            for job in context['jobs']:
                seconds = _remaining(context); paths = _job_paths(job, out)
                entry = state['jobs'].get(job['id'])
                if entry is not None and entry.get('status') == 'complete': continue
                if entry is not None:
                    try:
                        _validate_job(job, context); recovered = _snapshot(paths, out)
                    except (ValueError, FileNotFoundError, json.JSONDecodeError):
                        if _published_completion(job, out):
                            raise ValueError('completed receipt failed integrity verification; no retry') from None
                        if not retry_failed or entry['attempt'] >= 1:
                            raise ValueError('partial job requires explicit bounded retry; attempt limit1') from None
                        _preserve_attempt(paths, out, job['id'], entry['attempt'], entry)
                        attempt = entry['attempt']+1
                    else:
                        entry.update(status='complete', outputs=recovered)
                        _write(out/'queue-state.json', state); continue
                else:
                    if any(p.exists() for p in paths): raise ValueError('unrecorded job output; inspect owner')
                    attempt = 0
                entry = dict(status='running', attempt=attempt)
                _verify_inputs(context)
                state['jobs'][job['id']] = entry
                state.update(status='running', active=job['id'], last_observed_utc=_utc(_now()))
                _write(out/'queue-state.json', state)
                _execute_job(job, context, seconds)
                _remaining(context); _validate_job(job, context)
                entry.update(status='complete', outputs=_snapshot(paths, out))
                state['last_observed_utc'] = _utc(_now())
                _write(out/'queue-state.json', state)
            _verify_inputs(context)
            return _finish(context, state, retry_failed)
        except BaseException as error:
            # The exporting snapshot is immutable once ready is published. Failure
            # diagnostics live separately so its checksum remains recoverable.
            if state.get('status') != 'exporting':
                state.update(status='failed', error_type=type(error).__name__, last_observed_utc=_utc(_now()))
                _write(out/'queue-state.json', state)
            else:
                _write(out/'export-failure.json', dict(error_type=type(error).__name__))
            raise


def prepare_launch(config, *, resume=False):
    """Persist original deadline before detaching; worker then resumes prepared state."""
    context = check_campaign(**config)
    with campaign_lock(context['output_dir']):
        _open_context(context, resume)
        _remaining(context)
    return context


def load_config(path):
    config = _json(path)
    allowed = {'source_manifest', 'heldout_manifest', 'encoder_weights', 'output_dir', 'image_root',
               'device', 'synthetic', 'epochs', 'image_size', 'max_seconds', 'references', 'rental'}
    if type(config) is not dict or not {'source_manifest', 'heldout_manifest', 'encoder_weights', 'output_dir'} <= set(config) or not set(config) <= allowed:
        raise ValueError('closed complete campaign configuration required')
    for key in ('source_manifest', 'heldout_manifest', 'encoder_weights', 'output_dir', 'image_root', 'references'):
        if config.get(key) is not None: config[key] = str(_path(config[key]))
    return config


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('check', 'run', 'resume'))
    parser.add_argument('--config', required=True)
    parser.add_argument('--retry-failed', action='store_true')
    args = parser.parse_args(argv); config = load_config(args.config)
    if args.retry_failed and args.operation != 'resume': parser.error('retry requires resume')
    if args.operation == 'check':
        result = check_campaign(**config)
        result = dict(ready=True, fits=24, prediction_streams=12, jobs=result['jobs'],
                      outputs_created=False, actual_cuda_tested=False, binding=result['binding'])
    else:
        previous = {}
        def interrupted(signum, frame): raise InterruptedError('campaign termination signal')
        try:
            for sig in (signal.SIGTERM, signal.SIGINT):
                previous[sig] = signal.signal(sig, interrupted)
            result = run_campaign(**config, resume=args.operation == 'resume', retry_failed=args.retry_failed)
        finally:
            for sig, handler in previous.items(): signal.signal(sig, handler)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
