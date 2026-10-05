"""Generated metadata and fake native boundaries; never real assets or CUDA."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import platform
from pathlib import Path
import uuid

import pytest

from experiments.leaf_second_opinion.contracts import (
    CollectionError, Limits, canonical_bytes, historical_profile, sha,
)


@pytest.fixture
def authority_files(tmp_path, admitted, monkeypatch):
    from experiments.leaf_second_opinion import source_campaign as campaign
    package = tmp_path / 'package'
    package.mkdir()
    (package / 'entry.py').write_text('# generated\n')
    monkeypatch.setattr(campaign, '_package_names', lambda: ('entry.py',))
    monkeypatch.setattr(campaign, '_executing_root', lambda: package)
    native = replace(admitted, synthetic=False, admission_sha256='')
    native = replace(native, admission_sha256=sha(canonical_bytes(native)))
    # Only independent metadata admission is substituted; manifest/approval gate is real.
    monkeypatch.setattr(campaign, '_admit_manifest', lambda manifest: native)
    now = datetime.now(timezone.utc)
    stamp = lambda value: value.strftime('%Y-%m-%dT%H:%M:%SZ')
    paths = {name: str(tmp_path) for name in (
        'repository_root', 'source_root', 'specialist_root', 'qwen_root')}
    manifest = dict(schema_version=1, purpose=campaign.PURPOSE, run_id=str(uuid.uuid4()),
        package_sha256s={'entry.py': sha((package/'entry.py').read_bytes())},
        admission_sha256=native.admission_sha256,
        profile_sha256=sha(canonical_bytes(historical_profile())),
        output_root=str(tmp_path/'run'), host_id=platform.node(),
        gpu_uuid='GPU-00000000-0000-0000-0000-000000000001', pci_bus_id='00000000:01:00.0',
        limits=campaign.CAMPAIGN_LIMITS, **paths)
    approval = dict(schema_version=1, manifest_sha256=sha(canonical_bytes(manifest)),
        run_id=manifest['run_id'], purpose=campaign.PURPOSE, operator='generated-test',
        host_id=manifest['host_id'], gpu_uuid=manifest['gpu_uuid'],
        not_before_utc=stamp(now-timedelta(seconds=20)),
        expires_at_utc=stamp(now+timedelta(hours=5)), allowance=campaign.ALLOWANCE)
    mp, ap = tmp_path/'manifest.json', tmp_path/'approval.json'
    def save():
        mp.write_bytes(canonical_bytes(manifest))
        approval['manifest_sha256'] = sha(mp.read_bytes())
        ap.write_bytes(canonical_bytes(approval))
        return sha(ap.read_bytes())
    return campaign, package, mp, ap, manifest, approval, save, native


def test_authority_is_inactive_context_and_preserves_original_clock(authority_files):
    c, package, mp, ap, manifest, approval, save, native = authority_files
    context = c.verify_source_run(mp, ap, save(), package_root=package)
    assert context.identity['admission_sha256'] == native.admission_sha256
    assert context.deadline_monotonic <= context.started_monotonic + 14400
    assert context.output_root == Path(manifest['output_root'])
    assert not context.output_root.exists()
    with pytest.raises(TypeError):
        context.identity['run_id'] = 'forged'
    with pytest.raises(CollectionError):
        context.reserve_fit('not-live')
    with pytest.raises(CollectionError):
        c.VerifiedSourceRun()


@pytest.mark.parametrize('case', ['digest', 'scope', 'expired', 'host', 'profile',
                                  'package', 'limits', 'existing', 'synthetic'])
def test_authority_refuses_before_output_or_native(authority_files, monkeypatch, case):
    c, package, mp, ap, manifest, approval, save, native = authority_files
    if case == 'scope': approval['purpose'] = 'single_generated_qwen_cuda_validation'
    if case == 'expired': approval['expires_at_utc'] = '2020-01-01T00:00:00Z'
    if case == 'host': manifest['host_id'] = 'another-host'
    if case == 'profile': manifest['profile_sha256'] = '0'*64
    if case == 'limits': manifest['limits'] = dict(c.CAMPAIGN_LIMITS, loads=17)
    if case == 'existing': Path(manifest['output_root']).mkdir()
    if case == 'synthetic': monkeypatch.setattr(c, '_admit_manifest', lambda _: replace(native, synthetic=True))
    pin = save()
    if case == 'digest': pin = '0'*64
    if case == 'package': (package/'entry.py').write_text('# altered\n')
    with pytest.raises(CollectionError):
        c.verify_source_run(mp, ap, pin, package_root=package)
    assert Path(manifest['output_root']).exists() is (case == 'existing')


def test_exact_context_methods_present(authority_files):
    c, package, mp, ap, _, _, save, _ = authority_files
    context = c.verify_source_run(mp, ap, save(), package_root=package)
    for name in ('validate_collection', 'check_budget', 'reserve_fit', 'finish_fit',
                 'reserve_publication', 'write_publication', 'finish_publication'):
        assert callable(getattr(context, name))


def test_native_journal_requires_issued_authority_and_bounded_admission(authority_files):
    from experiments.leaf_second_opinion.journal import CollectionJournal, inspect_collection
    c, package, mp, ap, _, _, save, native = authority_files
    authority = c.verify_source_run(mp, ap, save(), package_root=package)
    with pytest.raises(CollectionError):
        CollectionJournal.create(authority.collection_root, native, Limits())
    with pytest.raises(CollectionError):
        CollectionJournal.create_native(authority.collection_root, native, Limits(),
                                       authority=object(), started=authority.started_monotonic)
    authority.output_root.mkdir()
    with CollectionJournal.create_native(authority.collection_root, native, Limits(),
                                         authority=authority, started=authority.started_monotonic) as journal:
        result = journal.publish()
        assert result.status == 'partial'
    assert inspect_collection(authority.collection_root, native).status == 'partial'
    for path in authority.collection_root.iterdir():
        if path.suffix in ('.json', '.jsonl'):
            assert all(len(line)+1 <= 65536 for line in path.read_bytes().splitlines())
    assert b'"synthetic":false' in (authority.collection_root/'collection.json').read_bytes()


@pytest.fixture
def writer_context(authority_files):
    c, package, mp, ap, _, _, save, _ = authority_files
    context = c.verify_source_run(mp, ap, save(), package_root=package)
    writer = c._CampaignWriter(context)
    # This unit fixture isolates accounting after an acknowledged generated phase.
    writer.collection_phase = {'generated_test_phase': True}
    c._state(context)['rpc'] = writer.request
    try:
        yield c, context, writer
    finally:
        writer.close()


def test_fit_reservation_charges_constant_slots_and_refuses_retry(writer_context):
    _, context, writer = writer_context
    for number in range(252):
        context.reserve_fit(f'fit-{number}')
        with pytest.raises(CollectionError):
            context.reserve_fit(f'fit-{number}')
        context.finish_fit(f'fit-{number}', 'a'*64)
    with pytest.raises(CollectionError):
        context.reserve_fit('fit-253')
    assert len(writer.fits) == len(writer.fit_results) == 252


def test_unknown_fit_prevents_further_dispatch(writer_context):
    _, context, writer = writer_context
    context.reserve_fit('constant-or-solver')
    with pytest.raises(CollectionError):
        context.reserve_fit('replacement')
    assert list(writer.fits) == ['constant-or-solver']


def test_publication_exact_ack_cap_and_no_double_count(writer_context):
    _, context, writer = writer_context
    raw = canonical_bytes({'generated': True})
    pin = sha(raw)
    before = writer.total_used()
    context.reserve_publication('analysis/report.json', len(raw), pin)
    reserved = writer.total_used()
    assert reserved >= before+len(raw)
    assert context.write_publication('analysis/report.json', [raw[:5], raw[5:]],
                                     size=len(raw), sha256=pin) == {'size': len(raw), 'sha256': pin}
    context.finish_publication('analysis/report.json', len(raw), pin)
    assert (context.output_root/'analysis/report.json').read_bytes() == raw
    with pytest.raises(CollectionError):
        context.reserve_publication('analysis/report.json', len(raw), pin)
    with pytest.raises(CollectionError):
        context.reserve_publication('analysis/too-large.json', 512*2**20, pin)
    with pytest.raises(CollectionError):
        context.reserve_publication('../escape', 1, pin)


def test_record_bound_and_tamper_cannot_finish_publication(writer_context):
    _, context, _ = writer_context
    raw = b'"'+b'x'*65536+b'"\n'
    context.reserve_publication('analysis/report.json', len(raw), sha(raw))
    with pytest.raises(CollectionError):
        context.write_publication('analysis/report.json', [raw], size=len(raw), sha256=sha(raw))
    assert not (context.output_root/'analysis/report.json').exists()


def test_shared_clock_expiry_before_dispatch(writer_context, monkeypatch):
    c, context, writer = writer_context
    monkeypatch.setattr(c.time, 'monotonic', lambda: context.deadline_monotonic+1)
    with pytest.raises(CollectionError):
        context.reserve_fit('late')
    assert writer.fits == {}


def test_verification_time_cannot_extend_approval_expiry(authority_files, monkeypatch):
    c, package, mp, ap, _, approval, save, _ = authority_files
    real_now = datetime.now(timezone.utc)
    approval['expires_at_utc'] = (real_now+timedelta(seconds=60)).strftime('%Y-%m-%dT%H:%M:%SZ')
    pin = save()
    now = [100.]
    monkeypatch.setattr(c.time, 'monotonic', lambda: now[0])
    original = c._check_package
    def delayed(*args):
        original(*args)
        now[0] += 20
    monkeypatch.setattr(c, '_check_package', delayed)
    context = c.verify_source_run(mp, ap, pin, package_root=package)
    assert 158 <= context.deadline_monotonic <= 160


def test_frozen_session_schedule_counts(admitted):
    from experiments.leaf_second_opinion import source_campaign as c
    specs = c._campaign_sessions(admitted)
    assert len(specs) == 16
    assert sum(len(s.keys) for s in specs) == 6389
    assert sum(len(s.keys) for s in specs if s.model == 'qwen') == 583
    assert [s.model for s in specs[:7]] == ['compact']*3+['dino']*3+['qwen']


@pytest.mark.parametrize('outcome,status', [('valid','valid'), ('invalid','invalid'),
                                         ('ordinary','failed'), ('integrity',None)])
def test_native_worker_preserves_terminal_vs_integrity(outcome, status, monkeypatch, admitted):
    from experiments.leaf_second_opinion import source_campaign as c
    from experiments.leaf_second_opinion.collector import sessions
    spec = sessions(admitted)[-1]
    key = spec.keys[0]
    class Adapter:
        def predict(self, data):
            if outcome == 'integrity': raise CollectionError('SECRET')
            if outcome == 'ordinary': raise RuntimeError('SECRET')
            return {'raw_text': 'early_blight' if outcome == 'valid' else ' early_blight\n'}
    packet = dict(data=b'generated', view={'generated': True})
    if status is None:
        with pytest.raises(CollectionError):
            c._predict(Adapter(), spec, packet)
    else:
        row = c._predict(Adapter(), spec, packet)
        assert row['status'] == status
        assert 'SECRET' not in repr(row)
        if status == 'invalid': assert row['raw_text'] == ' early_blight\n'


def test_public_native_entry_still_blocks_missing_authority(tmp_path):
    from experiments.leaf_second_opinion.native import collect_native
    with pytest.raises(CollectionError):
        collect_native(output=tmp_path/'no-output')
    assert not (tmp_path/'no-output').exists()


class FakeMonitor:
    """No device probe: actual spawned model/writer processes remain supervised."""
    def __init__(self, *args, **kwargs): self.owned = {}; self.telemetry = None
    def sample(self, processes): return self.report()
    def report(self): return {'synthetic_monitor': True}
    def drain(self, processes, *, deadline):
        from experiments.leaf_second_opinion.cuda_kit import _direct_drain
        return _direct_drain(processes, deadline)


class GeneratedAdapter:
    def __init__(self, model): self.model = model
    def predict(self, data):
        return {'raw_text': 'early_blight'} if self.model == 'qwen' else {
            'probabilities': [.8, .1, .1], 'predicted_label': 'early_blight'}
    def close(self): pass


def generated_factory(spec, bundle):
    return GeneratedAdapter(spec.model), {'synthetic_adapter': True}


def generated_image(item, root):
    import io
    from PIL import Image
    stream = io.BytesIO()
    Image.new('RGB', (448,448), (20,90,30)).save(stream, format='JPEG')
    return stream.getvalue()


def test_generated_full_campaign_real_supervisor_writer_and_analysis(authority_files, monkeypatch):
    c, package, mp, ap, manifest, _, save, admission = authority_files
    from experiments.leaf_second_opinion import admission as pins
    image_sha = sha(generated_image(None, None))
    bound = replace(admission,
        source_items=tuple(replace(item, image_sha256=image_sha) for item in admission.source_items),
        bindings=tuple(zip(('source','compact_0','compact_1','compact_2','dino_0','dino_1','dino_2',
                            'prepared','authority'), (pins.REAL_SOURCE,*pins.REAL_RECEIPTS,
                                                     pins.REAL_PREPARED,pins.REAL_AUTHORITY))),
        fold_states=tuple(replace(state, checkpoint_sha256=pins.REAL_CHECKPOINTS[i])
                          for i,state in enumerate(admission.fold_states)), admission_sha256='')
    bound = replace(bound, admission_sha256=sha(canonical_bytes(bound)))
    manifest['admission_sha256'] = bound.admission_sha256
    monkeypatch.setattr(c, '_admit_manifest', lambda _: bound)
    monkeypatch.setattr(c, 'CudaMonitor', FakeMonitor)
    original_spawn = c._spawn_model
    def fake_spawn(bundle, index, deadline, *, startup_deadline, check, register):
        return c._start_worker(c._model_worker,
            (bundle,index,deadline,generated_factory,generated_image), startup_deadline, check, register)
    monkeypatch.setattr(c, '_spawn_model', fake_spawn)
    result = c.run_source_campaign(package, mp, ap, save())
    assert result['computation_status'] == 'complete'
    assert result['writer_completion_confirmed'] is True
    assert result['counts'] == {'loads':16, 'attempts':6389, 'fits':252}
    assert result['cleanup'] == {'ok':True, 'unknown':False, 'remaining':0}
    output = Path(manifest['output_root'])
    candidate = __import__('json').loads((output/'campaign.json').read_bytes())
    assert candidate['writer_completion_confirmed'] is False
    assert (output/'analysis/manifest.json').is_file()
    assert len((output/'collection/attempts.jsonl').read_bytes().splitlines()) == 6389
    assert c.inspect_campaign(output)['writer_completion_confirmed'] is False
    with pytest.raises(CollectionError): c.run_source_campaign(package, mp, ap, sha(ap.read_bytes()))


def hanging_model(sock, bundle, index, deadline):
    import time
    try: time.sleep(30)
    finally: sock.close()


def writer_loses_reservation_ack(sock, bundle):
    from experiments.leaf_second_opinion import source_campaign as c
    channel = c.Channel(sock)
    writer = c._CampaignWriter(c._child_context(bundle))
    try:
        channel.send({'kind':'ready'},bundle['deadline'],writer.check_budget)
        command = channel.receive(bundle['deadline'],writer.check_budget)
        assert command['op'] == 'reserve_load'
        writer.request(command)  # Durable reservation, then connection loss before ACK.
    finally:
        writer.close(); sock.close()


@pytest.mark.parametrize('failure',['load_timeout','lost_writer_ack','interrupt'])
def test_real_children_failure_charges_and_never_retries(authority_files, monkeypatch, failure):
    import multiprocessing
    import time
    from experiments.leaf_second_opinion.journal import inspect_collection
    c, package, mp, ap, _, _, save, native = authority_files
    context = c.verify_source_run(mp,ap,save(),package_root=package)
    monkeypatch.setattr(c,'CudaMonitor',FakeMonitor)
    model_calls = []
    def spawn_model(bundle,index,deadline,*,startup_deadline,check,register):
        model_calls.append(index)
        if failure == 'interrupt': raise KeyboardInterrupt()
        return c._start_worker(hanging_model,(bundle,index,deadline),startup_deadline,check,register)
    monkeypatch.setattr(c,'_spawn_model',spawn_model)
    if failure == 'lost_writer_ack': monkeypatch.setattr(c,'_writer_worker',writer_loses_reservation_ack)
    c._state(context)['deadline'] = time.monotonic()+11.5
    before = {p.pid for p in multiprocessing.active_children()}
    with pytest.raises(KeyboardInterrupt if failure == 'interrupt' else CollectionError):
        c._run_authorized(context,cancel=lambda:False)
    result = inspect_collection(context.collection_root,native)
    assert result.status == 'partial' and len(result.loads) == 1
    assert result.loads[0].status == 'unknown'
    assert model_calls == ([] if failure == 'lost_writer_ack' else [0])
    assert {p.pid for p in multiprocessing.active_children()} == before


def test_source_path_refuses_before_untrusted_read(tmp_path):
    from experiments.leaf_second_opinion.source_campaign import _source_bytes
    from types import SimpleNamespace
    item = SimpleNamespace(relative_path='../untrusted',image_sha256='0'*64)
    with pytest.raises(CollectionError): _source_bytes(item,tmp_path)


def test_collection_events_share_outer_durable_cap(writer_context):
    _, _, writer = writer_context
    writer.used = Limits().output_bytes-writer.journal.used-1
    with pytest.raises(CollectionError):
        writer.request({'op':'reserve_load','session_index':0})
    assert writer.journal.load_reservations == {}


def test_approved_package_must_be_the_executing_code_root(authority_files, monkeypatch):
    c, package, mp, ap, _, _, save, _ = authority_files
    monkeypatch.setattr(c,'_executing_root',lambda:package.parent)
    with pytest.raises(CollectionError):
        c.verify_source_run(mp,ap,save(),package_root=package)


def test_supervision_observation_durable_and_bounded(writer_context):
    _, _, writer = writer_context
    writer.request({'op':'supervision','value':{'samples':10,'synthetic_monitor':True}})
    assert any(b'"kind":"supervision"' in p.read_bytes() for p in (writer.root/'control').glob('*.json'))


def test_cleanup_fallback_uses_remaining_shared_five_seconds(authority_files, monkeypatch):
    c, package, mp, ap, _, _, save, _ = authority_files
    context = c.verify_source_run(mp,ap,save(),package_root=package)
    now = [100.]
    c._state(context)['deadline'] = 200.
    monkeypatch.setattr(c.time,'monotonic',lambda:now[0])
    deadlines = []
    class SlowDrain(FakeMonitor):
        def drain(self,processes,*,deadline):
            deadlines.append(deadline)
            now[0] += 4
            return {'ok':False,'unknown':True,'remaining':None}
    monkeypatch.setattr(c,'CudaMonitor',SlowDrain)
    def failed_spawn(*args): raise OSError('generated spawn failure')
    monkeypatch.setattr(c,'_spawn',failed_spawn)
    def direct(processes,deadline):
        deadlines.append(deadline)
        return {'ok':True,'unknown':False,'remaining':0}
    monkeypatch.setattr(c,'_direct_drain',direct)
    with pytest.raises(CollectionError): c._run_authorized(context,cancel=lambda:False)
    assert deadlines == [105.,105.]


def test_small_software_observation_includes_model_and_analysis_versions(monkeypatch):
    from experiments.leaf_second_opinion import source_campaign as c
    import importlib.metadata
    monkeypatch.setattr(importlib.metadata,'version',lambda name:'generated-version')
    observation = c._software_observation()
    assert observation['python'] == platform.python_version()
    assert set(observation['packages']) == {'torch','torchvision','Pillow','transformers','tokenizers',
        'huggingface-hub','accelerate','psutil','numpy','scipy','scikit-learn'}
    assert all(value == 'generated-version' for value in observation['packages'].values())
    assert len(canonical_bytes(observation)) <= 65536


def test_partial_publication_counts_only_unwritten_headroom(writer_context, monkeypatch):
    from types import SimpleNamespace
    c, context, writer = writer_context
    raw = canonical_bytes({'generated':'split into small writes'})
    context.reserve_publication('analysis/report.json',len(raw),sha(raw))
    def space(_):
        partial = context.output_root/'analysis/report.json.partial'
        final = context.output_root/'analysis/report.json'
        written = partial.stat().st_size if partial.exists() else final.stat().st_size if final.exists() else 0
        return SimpleNamespace(free=Limits().headroom_bytes+len(raw)-written)
    monkeypatch.setattr(c.shutil,'disk_usage',space)
    ack = context.write_publication('analysis/report.json',[raw[:5],raw[5:17],raw[17:]],
                                    size=len(raw),sha256=sha(raw))
    assert ack == {'size':len(raw),'sha256':sha(raw)}
    assert writer.publications['analysis/report.json']['size'] == len(raw)
