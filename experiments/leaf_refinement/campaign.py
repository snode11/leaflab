"""Finite, immutable campaign queue. Executors must enforce their supplied time bound.

This module never loads a model. Scientific executors are injected by the launch
integration; creating a queue is not resource or experimental authorization.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import tempfile
import time

from .evaluate import canonical, identity_digest, require, sha


def _directory(path):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        if part.exists() or part.is_symlink():
            require(stat.S_ISDIR(part.lstat().st_mode), 'unsafe directory')
    return path


def read_file(path):
    """Read one regular, non-symlink file and reject concurrent replacement."""
    path = Path(path).absolute()
    _directory(path.parent)
    try:
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode), 'unsafe file')
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        with os.fdopen(fd, 'rb') as handle:
            opened = os.fstat(handle.fileno())
            data = handle.read()
            after = os.fstat(handle.fileno())
        named = path.lstat()
        signature = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(signature(before) == signature(opened) == signature(after) == signature(named),
                'file changed while reading')
        return data
    except OSError as exc:
        raise ValueError('cannot authenticate file') from exc


def file_sha256(path):
    return hashlib.sha256(read_file(path)).hexdigest()


def publish(path, value):
    """Publish canonical JSON without overwriting a conflicting artifact."""
    publish_bytes(path, canonical(value) + b'\n')


def publish_bytes(path, data):
    """Publish exact immutable bytes; shared by JSON and prediction JSONL."""
    path = Path(path)
    if path.exists() or path.is_symlink():
        require(read_file(path) == data, 'immutable publication conflict')
        return
    _directory(path.parent)
    fd, temporary = tempfile.mkstemp(prefix='.publish-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            require(read_file(path) == data, 'immutable publication conflict')
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        os.unlink(temporary)


def planned_work(outcome):
    require(outcome in ('no_go', 'P', 'M'), 'invalid source outcome')
    fits, predictions = {'no_go': (9, 0), 'P': (12, 2820), 'M': (15, 5640)}[outcome]
    return dict(fits=fits, target_predictions=predictions, head_fit_epochs=50 * fits)


def _budget(budget, now, *, job_seconds=0):
    try:
        values = {}
        for key in ('cumulative_ceiling', 'observed_spend', 'outstanding', 'reserve',
                    'hourly_rate', 'storage_transfer'):
            require(type(budget[key]) is str, 'explicit decimal budget required')
            value = Decimal(budget[key])
            require(value.is_finite() and value >= 0, 'invalid budget')
            values[key] = value
        require(0 < values['cumulative_ceiling'] <= 300, 'cumulative ceiling exceeds authority')
        for key in ('started_at', 'deadline', 'max_compute_seconds', 'preservation_seconds'):
            require(type(budget[key]) in (int, float) and math.isfinite(budget[key]), 'invalid clock bound')
        require(budget['max_compute_seconds'] > 0 and budget['preservation_seconds'] > 0,
                'positive time bounds required')
        require(type(now) in (int, float) and math.isfinite(now), 'invalid clock')
        require(budget['started_at'] <= now, 'clock precedes original start')
        stop = min(budget['deadline'], budget['started_at'] + budget['max_compute_seconds'])
        require(now + job_seconds + budget['preservation_seconds'] <= stop, 'original deadline exhausted')
        cost = sum(values[k] for k in ('observed_spend', 'outstanding', 'reserve', 'storage_transfer'))
        cost += values['hourly_rate'] * Decimal(str(budget['max_compute_seconds'])) / 3600
        require(cost <= values['cumulative_ceiling'], 'budget ceiling exceeded')
        bounds = budget['job_seconds']
        for phase in ('source_fit', 'decision', 'final_fit', 'target_predict'):
            require(type(bounds[phase]) in (int, float) and math.isfinite(bounds[phase]) and bounds[phase] > 0,
                    'missing positive job time bound')
        return stop
    except (KeyError, TypeError, InvalidOperation) as exc:
        raise ValueError('invalid explicit budget') from exc


def _outputs(receipt, directory):
    require(type(receipt) is dict and receipt.get('schema_version') == 1
            and receipt.get('complete') is True, 'incomplete receipt')
    outputs = receipt.get('outputs')
    require(type(outputs) is dict and outputs, 'missing job outputs')
    for name, digest in outputs.items():
        require(type(name) is str and name and '\\' not in name and
                not Path(name).is_absolute() and all(p not in ('', '.', '..') for p in name.split('/')),
                'unsafe output member')
        require(sha(digest) and file_sha256(directory / name) == digest, 'output digest conflict')


def execute_campaign(root, identity, budget, executor, *, now=time.time):
    """Execute fixed jobs or authenticate completed jobs; never retry uncertainty.

    An executor receives (job, job_directory, context). Its maximum duration is
    context['max_seconds']; the queue also checks the absolute clock on return.
    Launch integration must use a bounded process for non-cooperative executors.
    """
    require(type(identity) is dict and identity.get('schema_version') == 1
            and type(identity.get('synthetic')) is bool, 'invalid campaign identity')
    for field in ('protocol_sha256', 'source_sha256', 'encoder_sha256', 'code_sha256'):
        require(sha(identity.get(field)), 'missing campaign identity hash')
    if hasattr(executor, 'input_sha256'):
        require(identity.get('executor_sha256') == executor.input_sha256, 'executor input identity conflict')
    _budget(budget, now())
    bounds = budget['job_seconds']
    worst = 9 * bounds['source_fit'] + bounds['decision'] + 6 * (bounds['final_fit'] + bounds['target_predict'])
    root = _directory(root)
    if not root.exists():
        _budget(budget, now(), job_seconds=worst)
    root.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(root / '.campaign.lock', os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('campaign is locked') from exc
        require(stat.S_ISREG(os.fstat(lock_fd).st_mode), 'unsafe lock')
        binding = dict(schema_version=1, identity=identity, budget=budget)
        publish(root / 'campaign.json', binding)
        campaign_id = identity_digest(binding)
        artifacts = executor.prepare(root) if hasattr(executor, 'prepare') else {}
        jobs_root = _directory(root / 'jobs')
        jobs_root.mkdir(exist_ok=True)
        receipts = {}

        def execute(job, inputs, *, preview=False):
            directory = _directory(jobs_root / job['id'])
            context = dict(inputs, campaign_id=campaign_id, max_seconds=bounds[job['phase']],
                           absolute_deadline=min(budget['deadline'], budget['started_at'] + budget['max_compute_seconds'])
                           - budget['preservation_seconds'])
            expected = dict(job=job, context=context)
            receipt_path = directory / 'receipt.json'
            if receipt_path.exists() or receipt_path.is_symlink():
                stored = json.loads(read_file(receipt_path))
                require(stored.get('binding') == expected, 'receipt identity conflict')
                result = stored['result']
            else:
                require(not directory.exists(), 'uncertain job requires review; no relaunch')
                if preview:
                    return None
                _budget(budget, now(), job_seconds=bounds[job['phase']])
                directory.mkdir()
                publish(directory / 'intent.json', expected)
                job_started = now()
                result = executor(job, directory, context)
                require(now() - job_started <= bounds[job['phase']], 'job time bound exceeded; completion uncertain')
                _budget(budget, now())
            if job['phase'] == 'decision':
                require(type(result) is dict and result.get('complete') is True and result.get('valid') is True
                        and result.get('input_sha256') == inputs['source_receipts_sha256'], 'invalid source decision')
                planned_work(result.get('outcome'))
                if 'outputs' in result:
                    _outputs(result, directory)
            else:
                _outputs(result, directory)
            if not preview:
                publish(receipt_path, dict(binding=expected, result=result))
            receipts[job['id']] = file_sha256(receipt_path)
            return result

        # Authenticate retained source work before reserving reachable work.
        missing_source = 0
        for arm in ('P','A','M'):
            for fold in range(3):
                job=dict(id=f'source-{arm}-{fold}',phase='source_fit',arm=arm,
                         fold=fold,base_seed=20260926,actual_seed=20260926+fold,epochs=50)
                missing_source += execute(job,{},preview=True) is None
        remaining=missing_source*bounds['source_fit']+bounds['decision']+6*(bounds['final_fit']+bounds['target_predict'])
        if not missing_source:
            retained_decision=execute(dict(id='decision',phase='decision'),
                {'source_receipts_sha256':identity_digest(receipts)},preview=True)
            if retained_decision is not None:
                remaining=0
                if retained_decision['outcome']!='no_go':
                    retained_arms=('P',) if retained_decision['outcome']=='P' else ('P','M')
                    finals={}; missing_final=0
                    for arm in retained_arms:
                        for seed in (20260926,20260927,20260928):
                            job=dict(id=f'final-{arm}-{seed}',phase='final_fit',arm=arm,fold=None,
                                     base_seed=seed,actual_seed=seed+3,epochs=50)
                            if execute(job,{'source_decision_sha256':receipts['decision']},preview=True) is None:
                                missing_final+=1
                            else:finals[job['id']]=receipts[job['id']]
                    remaining=missing_final*bounds['final_fit']+len(retained_arms)*3*bounds['target_predict']
                    if not missing_final:
                        seal=dict(campaign_id=campaign_id,source_decision_sha256=receipts['decision'],final_receipts=finals)
                        seal_hash=hashlib.sha256(canonical(seal)+b'\n').hexdigest()
                        seal_path=root/'final_seal.json'
                        if seal_path.exists() or seal_path.is_symlink():
                            require(file_sha256(seal_path)==seal_hash,'final seal changed')
                        for arm in retained_arms:
                            for seed in (20260926,20260927,20260928):
                                job=dict(id=f'target-{arm}-{seed}',phase='target_predict',arm=arm,base_seed=seed,expected_rows=940)
                                if execute(job,{'final_seal_sha256':seal_hash},preview=True) is not None:
                                    require(seal_path.exists(),'target work without final seal')
                                    remaining-=bounds['target_predict']
        _budget(budget,now(),job_seconds=remaining)
        receipts.clear()

        for arm in ('P', 'A', 'M'):
            for fold in range(3):
                execute(dict(id=f'source-{arm}-{fold}', phase='source_fit', arm=arm,
                             fold=fold, base_seed=20260926, actual_seed=20260926 + fold, epochs=50), {})
        source_digest = identity_digest(receipts)
        decision = execute(dict(id='decision', phase='decision'), {'source_receipts_sha256': source_digest})
        outcome = decision['outcome']
        if outcome != 'no_go':
            arms = ('P',) if outcome == 'P' else ('P', 'M')
            final_receipts = {}
            for arm in arms:
                for seed in (20260926, 20260927, 20260928):
                    job = dict(id=f'final-{arm}-{seed}', phase='final_fit', arm=arm,
                               fold=None, base_seed=seed, actual_seed=seed + 3, epochs=50)
                    execute(job, {'source_decision_sha256': receipts['decision']})
                    final_receipts[job['id']] = receipts[job['id']]
            publish(root / 'final_seal.json', dict(campaign_id=campaign_id,
                    source_decision_sha256=receipts['decision'], final_receipts=final_receipts))
            seal_hash = file_sha256(root / 'final_seal.json')
            for arm in arms:
                for seed in (20260926, 20260927, 20260928):
                    execute(dict(id=f'target-{arm}-{seed}', phase='target_predict', arm=arm,
                                 base_seed=seed, expected_rows=940), {'final_seal_sha256': seal_hash})
        if hasattr(executor, 'finalize'):
            artifacts.update(executor.finalize(root, outcome))
        result = dict(schema_version=1, complete=True, campaign_id=campaign_id, outcome=outcome,
                      workload=planned_work(outcome), receipts=receipts, artifacts=artifacts)
        publish(root / 'complete.json', result)
        return result
    finally:
        os.close(lock_fd)


def make_training_executor(authority, feature_cache, incumbent, cpu_feasibility, *,
                           expected_cpu_identities, target_predict=None, target_identity=None,
                           device='cpu'):
    """Bind A's public fit/load/predict hooks to this queue, without loading pixels.

    `target_predict(job, directory, context)` is a separately admitted streaming
    comparison hook, never a training cache. Its immutable identity is mandatory
    for a scientific launch. Engineering no-go tests need no target hook.
    """
    from . import train
    from .evaluate import validate_authority, validate_cpu, _stream, evaluate_source, LABELS
    authority = json.loads(canonical(authority))
    incumbent = json.loads(canonical(incumbent))
    cpu_feasibility = json.loads(canonical(cpu_feasibility))
    expected_cpu_identities = json.loads(canonical(expected_cpu_identities))
    if target_predict is not None:
        require(hasattr(target_predict, 'identity'), 'identity-bound target executor required')
        if target_identity is None:
            target_identity = target_predict.identity
        require(target_identity == target_predict.identity, 'target hook identity differs')
        require(target_identity['source_manifest_sha256'] == authority['source_manifest_sha256']
                and target_identity['synthetic'] is authority['synthetic'], 'target/source authority mismatch')
    by_id = validate_authority(authority)
    validate_cpu(cpu_feasibility, expected_cpu_identities, authority)
    _stream(incumbent, authority, by_id, incumbent['identity'])
    require(device in ('cpu', 'cuda'), 'explicit fitting device required')
    if not authority['synthetic']:
        require(callable(target_predict) and type(target_identity) is dict and target_identity,
                'scientific execution requires admitted streaming target hook/identity')
    producers = train.code_hashes()
    code_root = Path(__file__).parent
    producer_files = {name:read_file(code_root/name) for name in
                      (*producers, 'evaluate.py','campaign.py','export.py')}
    cache_identity = json.loads(canonical(feature_cache.identity))
    expected = {'I': incumbent['identity']}
    for arm in ('P', 'A', 'M'):
        expected[arm] = dict(producer_sha256=identity_digest(producers),
                            model_recipe_sha256=identity_digest(train.RECIPE),
                            runtime_identity=expected_cpu_identities[arm],
                            arm=arm, feature_identity=cache_identity)
    inputs = dict(authority=authority, incumbent=incumbent, cpu_feasibility=cpu_feasibility,
                  expected=expected, target_identity=target_identity, device=device,
                  producers={name:hashlib.sha256(raw).hexdigest() for name,raw in producer_files.items()})

    def prepare(root):
        publish(root/'provenance.json',inputs)
        producer_root = _directory(root/'producer'); producer_root.mkdir(exist_ok=True)
        for name,raw in producer_files.items():
            require(read_file(code_root/name)==raw, 'producer changed since queue preparation')
            publish_bytes(producer_root/name,raw)
        return {name:file_sha256(root/name) for name in ('provenance.json',
                *(f'producer/{name}' for name in producer_files))}

    def finalize(root,outcome):
        from .evaluate import summarize_targets
        source = json.loads(read_file(root/'jobs/decision/source_decision.json'))
        analysis = dict(schema_version=1,outcome=outcome,source=source,target=None)
        if outcome!='no_go':
            require(target_predict is not None and hasattr(target_predict,'bundle'), 'target authority required for evaluation')
            arms=('P',) if outcome=='P' else ('P','M')
            streams={}
            for arm in arms:
                for seed in (20260926,20260927,20260928):
                    raw=read_file(root/f'jobs/target-{arm}-{seed}/predictions.jsonl')
                    streams[f'{arm}-{seed}']=[json.loads(line) for line in raw.splitlines()]
            analysis['target']=summarize_targets(target_predict.bundle['items'],streams)
        publish(root/'analysis.json',analysis)
        return {'analysis.json':file_sha256(root/'analysis.json')}

    def execute(job, directory, context):
        require(train.code_hashes() == producers and feature_cache.identity == cache_identity,
                'producer/cache changed after preparation')
        phase = job['phase']
        if phase in ('source_fit', 'final_fit'):
            fold = job['fold']
            fitting = [r for r in authority['records'] if fold is None or r['fold'] != fold]
            receipt = train.fit_head(fitting, feature_cache, directory/'fit', arm=job['arm'],
                fold=fold, seed=job['base_seed'], authority=authority['records'],
                max_seconds=context['max_seconds'], device=device, engineering=authority['synthetic'])
            require(receipt['epochs'] == 50 and receipt['actual_seed'] == job['actual_seed'], 'fit recipe conflict')
            outputs = {name:file_sha256(directory/name) for name in ('fit/head.pt','fit/receipt.json')}
            if phase == 'source_fit':
                head, _ = train.load_head(directory/'fit', expected_identity=receipt)
                held = [r for r in authority['records'] if r['fold'] == fold]
                predictions = train.predict_records(head, held, feature_cache)
                converted = [dict(row, probabilities=row['scores']) for row in predictions]
                publish(directory/'held_predictions.json', converted)
                outputs['held_predictions.json'] = file_sha256(directory/'held_predictions.json')
            return dict(schema_version=1, complete=True, outputs=outputs)
        if phase == 'decision':
            streams = {'I': incumbent}
            for arm in ('P', 'A', 'M'):
                rows = []
                for fold in range(3):
                    path = directory.parent/f'source-{arm}-{fold}'/'held_predictions.json'
                    rows.extend(json.loads(read_file(path)))
                streams[arm] = dict(schema_version=1, synthetic=authority['synthetic'],
                    identity=expected[arm], source_manifest_sha256=authority['source_manifest_sha256'],
                    fold_map_sha256=authority['fold_map_sha256'], rows=rows)
            evaluation = evaluate_source(authority, streams, expected_identities=expected,
                                         cpu_feasibility=cpu_feasibility)
            publish(directory/'source_decision.json', evaluation)
            return dict(evaluation, evaluation_input_sha256=evaluation['input_sha256'],
                input_sha256=context['source_receipts_sha256'],
                outputs={'source_decision.json':file_sha256(directory/'source_decision.json')})
        require(phase == 'target_predict' and callable(target_predict), 'admitted target streaming hook missing')
        return target_predict(job, directory, context)

    execute.input_sha256 = identity_digest(inputs)
    execute.prepare = prepare
    execute.finalize = finalize
    return execute


def make_target_executor(bundle, admission_path, image_root, *, expected_encoder_identity,
                         encoder_factory=None):
    """Admit immutable nonsource metadata now; stream pixels only after final seal.

    Default runtime shares one admitted encoder across final heads. No target
    tokens are persisted. The injected factory exists for generated tests only.
    """
    from ..leaf_reference.cross_source_campaign_evaluate import validate_campaign_bundle
    from . import assets
    bundle = json.loads(canonical(bundle))
    validate_campaign_bundle(bundle)
    require(encoder_factory is None or bundle['synthetic'], 'real target runtime cannot override encoder loader')
    require(type(expected_encoder_identity) is dict and expected_encoder_identity, 'expected encoder identity required')
    encoder_identity = json.loads(canonical(expected_encoder_identity))
    admission_path = Path(admission_path).absolute()
    admission_hash = file_sha256(admission_path)
    image_root = _directory(image_root)
    require(image_root.is_dir(), 'existing target image root required')
    if not bundle['synthetic']:
        require(len(bundle['items']) == 940, 'complete real target denominator')
    factory = encoder_factory or assets.load_encoder
    shared = []
    identity = {k:v for k,v in bundle.items() if k not in ('items','source_items')}
    identity.update(encoder_identity=encoder_identity, admission_sha256=admission_hash,
                    producer_sha256=file_sha256(Path(__file__)), mode='automatic', persistent_target_cache=False)

    def execute(job, directory, context):
        from .train import load_head
        from .runtime import Predictor, decode_image
        from ..leaf_reference.data import safe_image_path
        from .evaluate import LABELS, number
        require(job['phase']=='target_predict' and job['arm'] in ('P','M')
                and job['base_seed'] in (20260926,20260927,20260928), 'fixed final target job required')
        root = directory.parent.parent
        seal_path = root/'final_seal.json'
        require(file_sha256(seal_path) == context['final_seal_sha256'], 'final seal changed')
        seal = json.loads(read_file(seal_path))
        final_id = f"final-{job['arm']}-{job['base_seed']}"
        final = directory.parent/final_id
        require(file_sha256(final/'receipt.json') == seal['final_receipts'].get(final_id), 'sealed final receipt differs')
        final_receipt = json.loads(read_file(final/'receipt.json'))['result']
        for name in ('fit/head.pt','fit/receipt.json'):
            require(file_sha256(final/name) == final_receipt['outputs'][name], 'sealed head changed')
        require(file_sha256(admission_path) == admission_hash, 'encoder admission changed')
        deadline = time.monotonic()+context['max_seconds']
        # Authenticate all governed paths/bytes before runtime construction. Each
        # image is authenticated again at consumption; no target tokens cached.
        for row in bundle['items']:
            require(file_sha256(safe_image_path(row,image_root)) == row['image_sha256'], 'target image changed')
        head, receipt = load_head(final/'fit', expected_identity=dict(arm=job['arm'],fold=None,
                        base_seed=job['base_seed'],engineering=bundle['synthetic'],encoder_identity=encoder_identity))
        if not shared:
            encoder, actual = factory(admission_path)
            require(actual == encoder_identity, 'loaded encoder differs from frozen identity')
            shared.append(encoder)
        predictor = Predictor(shared[0],head,encoder_identity,
            dict(arm=receipt['arm'],head_sha256=receipt['head_sha256'],receipt_sha256=identity_digest(receipt),
                 base_seed=receipt['base_seed'],status='engineering' if bundle['synthetic'] else 'trained-final'),
            engineering_only=bundle['synthetic'])
        records = []
        for row in bundle['items']:
            require(time.monotonic()<deadline, 'target streaming deadline exhausted')
            data = read_file(safe_image_path(row,image_root))
            require(hashlib.sha256(data).hexdigest() == row['image_sha256'], 'target image changed at consumption')
            prediction = predictor.predict(decode_image(data),mode='automatic')
            scores = prediction['scores']
            require(prediction['labels']==list(LABELS) and len(scores)==3
                    and all(number(x) and 0<=x<=1 for x in scores) and abs(sum(scores)-1)<=1e-6
                    and prediction['predicted_label']==LABELS[max(range(3),key=scores.__getitem__)], 'invalid streamed prediction')
            records.append(dict(row,schema_version=1,arm=job['arm'],base_seed=job['base_seed'],
                synthetic=bundle['synthetic'],labels=list(LABELS),probabilities=scores,
                predicted_label=prediction['predicted_label'],timing_ms=prediction['timing_ms'],
                model_identity=prediction['model_identity'],preprocess_identity=prediction['preprocess_identity']))
        require(time.monotonic()<deadline, 'target streaming deadline exhausted')
        publish_bytes(directory/'predictions.jsonl',b''.join(canonical(row)+b'\n' for row in records))
        publish(directory/'prediction_identity.json',dict(identity=identity,head_sha256=receipt['head_sha256'],
            final_seal_sha256=context['final_seal_sha256'],count=len(records),arm=job['arm'],base_seed=job['base_seed']))
        return dict(schema_version=1,complete=True,count=len(records),outputs={
            name:file_sha256(directory/name) for name in ('predictions.jsonl','prediction_identity.json')})

    execute.identity = identity
    execute.bundle = bundle
    return execute
