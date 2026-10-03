"""Fake local campaign boundaries: no actual training/data/provider operations."""
import hashlib
import importlib
import json
from pathlib import Path
import time

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.cross_source_campaign')


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True))


def fake_world(tmp_path, monkeypatch):
    m = module(); source = tmp_path/'source.json'; held = tmp_path/'held.json'
    write(source, {'kind': 'source'}); write(held, {'kind': 'held'})
    calls = []
    def admission(*args, **kwargs):
        return {'source_sha256': m._sha(source), 'heldout_sha256': m._sha(held),
                'source_items': [], 'target_items': [], 'target_root': str(tmp_path)}
    monkeypatch.setattr(m, '_admission', admission)
    monkeypatch.setattr(m, 'code_hashes', lambda: {'test.py': 'a'*64})
    def execute(job, context, seconds):
        assert seconds > 0
        calls.append(job['id'])
        out = Path(context['output_dir'])
        for path in m._job_paths(job, out):
            if path.suffix:
                write(path, {'complete': True, 'job': job['id']})
            else:
                write(path/'receipt.json', {'complete': True, 'job': job['id']})
        return None
    monkeypatch.setattr(m, '_execute_job', execute)
    def validate(job, context):
        paths = m._job_paths(job, Path(context['output_dir']))
        if not all(p.exists() for p in paths): raise ValueError('incomplete job')
        for p in paths:
            target = p/'receipt.json' if p.is_dir() else p
            if not json.loads(target.read_text()).get('complete'): raise ValueError('incomplete job')
    monkeypatch.setattr(m, '_validate_job', validate)
    def export(campaign_dir, source_manifest, heldout_manifest, archive):
        ready = json.loads((Path(campaign_dir)/'ready-for-export.json').read_text())
        assert ready['completed_fits'] == 24 and ready['prediction_streams'] == 12
        for name, digest in ready['outputs'].items():
            assert m._sha(Path(campaign_dir)/name) == digest
        Path(archive).write_bytes(b'fake archive')
        write(Path(str(archive)+'.json'), {'archive_sha256': m._sha(archive)})
        calls.append('export')
        return {'archive_sha256': m._sha(archive)}
    monkeypatch.setattr(m, '_export', export)
    monkeypatch.setattr(m, '_verify_archive', lambda archive: {'archive_sha256': m._sha(archive)})
    arguments = dict(source_manifest=source, heldout_manifest=held, encoder_weights=None,
        output_dir=tmp_path/'campaign', synthetic=True, epochs=1, image_size=64, max_seconds=60)
    return m, arguments, calls


def test_fixed_queue_24fits_12predictions_all_fits_first():
    jobs = module().campaign_jobs()
    fits = [j for j in jobs if j['kind'] == 'fit']
    predictions = [j for j in jobs if j['kind'] == 'predict']
    assert len(fits) == 24 and len(predictions) == 12
    assert len({j['id'] for j in jobs}) == len(jobs)
    assert jobs[0]['kind'] == 'profile'
    assert max(jobs.index(j) for j in fits) < min(jobs.index(j) for j in predictions)
    assert {j['seed'] for j in fits if j['fold'] is not None} == {20260926}
    assert sum(j['fold'] is None for j in fits) == 12
    assert {j['seed'] for j in predictions} == {20260926, 20260927, 20260928}


def test_full_fake_campaign_and_byte_identical_verified_resume(tmp_path, monkeypatch):
    m, args, calls = fake_world(tmp_path, monkeypatch)
    result = m.run_campaign(**args)
    assert result['ready_for_backup'] and result['completed_fits'] == 24
    assert result['prediction_streams'] == 12 and calls[-1] == 'export'
    output = args['output_dir']
    before = {str(p): p.read_bytes() for p in output.rglob('*') if p.is_file()}
    monkeypatch.setattr(m, '_execute_job', lambda *a: pytest.fail('resume executed job'))
    assert m.run_campaign(**args, resume=True) == result
    assert before == {str(p): p.read_bytes() for p in output.rglob('*') if p.is_file()}
    with pytest.raises(ValueError, match='exist|resume'):
        m.run_campaign(**args)


def test_partial_requires_explicit_once_retry_and_preserves_attempt(tmp_path, monkeypatch):
    m, args, calls = fake_world(tmp_path, monkeypatch)
    original = m._execute_job
    def fail(job, context, seconds):
        original(job, context, seconds)
        if job['kind'] == 'fit':
            write(m._job_paths(job, args['output_dir'])[0]/'receipt.json', {'complete': False})
            raise RuntimeError('generated partial fit')
    monkeypatch.setattr(m, '_execute_job', fail)
    with pytest.raises(RuntimeError): m.run_campaign(**args)
    first_state = json.loads((args['output_dir']/'queue.json').read_text())
    with pytest.raises(ValueError, match='retry'):
        m.run_campaign(**args, resume=True)
    monkeypatch.setattr(m, '_execute_job', original)
    result = m.run_campaign(**args, resume=True, retry_failed=True)
    assert result['ready_for_backup']
    assert list((args['output_dir']/'attempts').rglob('receipt.json'))
    assert json.loads((args['output_dir']/'queue.json').read_text()) == first_state
    assert calls.count('profile') == 1


def test_second_partial_retry_refuses(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    monkeypatch.setattr(m, '_execute_job', lambda *a: (_ for _ in ()).throw(RuntimeError('partial')))
    with pytest.raises(RuntimeError): m.run_campaign(**args)
    with pytest.raises(RuntimeError): m.run_campaign(**args, resume=True, retry_failed=True)
    with pytest.raises(ValueError, match='retry|attempt'):
        m.run_campaign(**args, resume=True, retry_failed=True)


@pytest.mark.parametrize('tamper', ['artifact', 'source', 'code', 'recipe'])
def test_changed_completed_binding_never_repaired(tmp_path, monkeypatch, tamper):
    m, args, _ = fake_world(tmp_path, monkeypatch); m.run_campaign(**args)
    if tamper == 'artifact': (args['output_dir']/'profile.json').write_bytes(b'tamper')
    if tamper == 'source': write(args['source_manifest'], {'changed': True})
    if tamper == 'code': monkeypatch.setattr(m, 'code_hashes', lambda: {'test.py': 'b'*64})
    if tamper == 'recipe': args['epochs'] = 2
    before = {str(p): p.read_bytes() for p in args['output_dir'].rglob('*') if p.is_file()}
    monkeypatch.setattr(m, '_execute_job', lambda *a: pytest.fail('tamper executed job'))
    with pytest.raises(ValueError): m.run_campaign(**args, resume=True, retry_failed=True)
    assert before == {str(p): p.read_bytes() for p in args['output_dir'].rglob('*') if p.is_file()}


def test_persisted_deadline_cannot_reset_on_resume(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    now = [time.time()]; monkeypatch.setattr(m, '_now', lambda: now[0])
    monkeypatch.setattr(m, '_execute_job', lambda *a: (_ for _ in ()).throw(RuntimeError('partial')))
    with pytest.raises(RuntimeError): m.run_campaign(**args)
    queue = (args['output_dir']/'queue.json').read_bytes()
    now[0] += 61
    with pytest.raises(TimeoutError): m.run_campaign(**args, resume=True, retry_failed=True)
    assert (args['output_dir']/'queue.json').read_bytes() == queue


def test_duplicate_campaign_lock_refuses(tmp_path):
    m = module(); out = tmp_path/'run'
    with m.campaign_lock(out):
        with pytest.raises(ValueError, match='active|lock'):
            with m.campaign_lock(out): pytest.fail('duplicate lock')


def test_durable_job_after_crash_is_adopted_without_resend(tmp_path, monkeypatch):
    m, args, calls = fake_world(tmp_path, monkeypatch); original = m._execute_job
    def crash(job, context, seconds):
        original(job, context, seconds)
        if job['kind'] == 'profile': raise SystemExit('crash before state commit')
    monkeypatch.setattr(m, '_execute_job', crash)
    with pytest.raises(SystemExit): m.run_campaign(**args)
    monkeypatch.setattr(m, '_execute_job', original)
    assert m.run_campaign(**args, resume=True)['ready_for_backup']
    assert calls.count('profile') == 1


def test_corrupt_completed_receipt_cannot_be_retried_as_partial(tmp_path, monkeypatch):
    m, args, calls = fake_world(tmp_path, monkeypatch); original = m._execute_job
    def crash(job, context, seconds):
        original(job, context, seconds)
        if job['kind'] == 'fit': raise SystemExit('after receipt publication')
    monkeypatch.setattr(m, '_execute_job', crash)
    with pytest.raises(SystemExit): m.run_campaign(**args)
    validate = m._validate_job
    def invalid(job, context):
        if job['kind'] == 'fit': raise ValueError('checkpoint hash changed')
        return validate(job, context)
    monkeypatch.setattr(m, '_validate_job', invalid)
    monkeypatch.setattr(m, '_execute_job', lambda *a: pytest.fail('corrupt complete receipt resent'))
    with pytest.raises(ValueError, match='complete|integrity'):
        m.run_campaign(**args, resume=True, retry_failed=True)
    assert not (args['output_dir']/'attempts').exists()


def test_evaluation_adoption_requires_final_binding_not_report_only(tmp_path):
    m = module(); out = tmp_path/'campaign'
    context = dict(output_dir=str(out), binding=dict(synthetic=True,
        source_manifest_sha256='a'*64, heldout_manifest_sha256='b'*64, references_sha256=None))
    write(out/'evaluation'/'report.json', {'complete': True})
    with pytest.raises(ValueError, match='complete|regular|binding'):
        m._validate_job(dict(kind='evaluate'), context)


def test_prepare_launch_starts_deadline_before_worker(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    now = [float(int(time.time()))]; monkeypatch.setattr(m, '_now', lambda: now[0])
    prepared = m.prepare_launch(args)
    now[0] += 20
    result = m.run_campaign(**args, resume=True)
    assert result['deadline_utc'] == prepared['deadline_utc']


def test_reference_manifest_retained_in_verified_export_inputs(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    references = tmp_path/'reference.json'; write(references, {'included': [], 'excluded': []})
    m.run_campaign(**args, references=references)
    output = args['output_dir']; ready = json.loads((output/'ready-for-export.json').read_text())
    assert ready['outputs']['references/admission.json'] == m._sha(references)
    assert (output/'references'/'admission.json').read_bytes() == references.read_bytes()


def test_declared_reference_records_are_bound_and_copied_without_weights(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    files = {key: 'qwen8b_lora/'+name for key, name in dict(source='source.json', target='target.json',
             predictions='predictions.jsonl', binding='predictions.jsonl.binding.json').items()}
    for name in files.values(): write(tmp_path/name, {'small': name})
    manifest = tmp_path/'refs.json'
    write(manifest, {'included': [dict(condition='qwen8b_lora', files=files,
        sha256={key: m._sha(tmp_path/name) for key, name in files.items()})], 'excluded': []})
    m.run_campaign(**args, references=manifest)
    ready = json.loads((args['output_dir']/'ready-for-export.json').read_text())
    for name in files.values():
        assert ready['outputs']['references/'+name] == m._sha(tmp_path/name)
        assert (args['output_dir']/'references'/name).read_bytes() == (tmp_path/name).read_bytes()
    write(tmp_path/files['source'], {'tamper': True})
    monkeypatch.setattr(m, '_execute_job', lambda *a: pytest.fail('reference tamper executed'))
    with pytest.raises(ValueError): m.run_campaign(**args, references=manifest, resume=True)


def test_profile_requires_all_four_completed_full_steps(tmp_path):
    m = module(); out = tmp_path/'campaign'
    context = dict(output_dir=str(out), binding=dict(synthetic=True, device='cpu', image_size=64,
        initializer_sha256=None, source_manifest_sha256='a'*64))
    write(out/'profile.json', dict(complete=True, synthetic=True, source_manifest_sha256='a'*64))
    with pytest.raises(ValueError, match='profile|arm|step'):
        m._validate_job(dict(kind='profile'), context)


def test_queue_deadline_tamper_refuses_before_retry(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    m.prepare_launch(args)
    path = args['output_dir']/'queue.json'; queue = json.loads(path.read_text())
    queue['started_at_utc'] = m._utc(m._epoch(queue['started_at_utc'])+10)
    queue['deadline_utc'] = m._utc(m._epoch(queue['deadline_utc'])+10)
    write(path, queue)
    monkeypatch.setattr(m, '_execute_job', lambda *a: pytest.fail('tampered deadline executed'))
    with pytest.raises(ValueError, match='queue|binding'):
        m.run_campaign(**args, resume=True)


def test_rental_guard_explicit_observed_spend_and_six_hour_cap():
    m = module(); now = float(int(time.time()))  # exact UTC fixture, no sub-microsecond rounding
    rental = dict(rate_usd_per_hour='2', started_at_utc=m._utc(now-60),
        observed_at_utc=m._utc(now), observed_cumulative_usd='50', allowance_usd='20',
        reserve_usd='120', prior_setup_usd='20', cumulative_ceiling_usd='300')
    assert m.rental_guard(rental, now+3600, now=now)['projected_cumulative_usd'] == '52'
    for changed in ({'observed_cumulative_usd': '179'}, {'allowance_usd': '1'},
                    {'prior_setup_usd': '0'}, {'rate_usd_per_hour': None}):
        with pytest.raises(ValueError): m.rental_guard(dict(rental, **changed), now+3600, now=now)
    with pytest.raises(ValueError): m.rental_guard(rental, now+21600, now=now)


def test_real_cuda_missing_rental_and_invalid_bounds_refuse_before_admission(tmp_path, monkeypatch):
    m, args, _ = fake_world(tmp_path, monkeypatch)
    monkeypatch.setattr(m, '_admission', lambda *a, **k: pytest.fail('preflight ordering'))
    with pytest.raises(ValueError, match='rental'):
        m.run_campaign(**dict(args, device='cuda', synthetic=False, epochs=20, image_size=224))
    with pytest.raises(ValueError, match='seconds|deadline'):
        m.run_campaign(**dict(args, max_seconds=21601))
    assert not args['output_dir'].exists()
