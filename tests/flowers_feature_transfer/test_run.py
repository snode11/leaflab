"""Generated queue/cache/gradient mechanics; not native admission or real fits."""
import importlib
import json
from pathlib import Path
import socket
import subprocess

import pytest
import torch


def api():
    assert Path('experiments/flowers_feature_transfer/run.py').is_file(), 'bounded runner is missing'
    return importlib.import_module('experiments.flowers_feature_transfer.run')


def test_generated_queue_is_twelve_once_only_and_a_failure_is_terminal(tmp_path):
    run = api()
    calls = []
    def fit(seed, condition, path):
        calls.append((seed, condition))
        return dict(seed=seed, condition=condition, evidence_status='generated_test_only')
    records = run.run_queue(tmp_path / 'complete', fit)
    assert len(records) == 12 and len(set(calls)) == 12
    result = json.loads((tmp_path / 'complete/exit.json').read_text())
    assert result['native_verified'] is False
    calls.clear()
    def fail(seed, condition, path):
        calls.append((seed, condition))
        raise RuntimeError('generated terminal failure')
    with pytest.raises(RuntimeError):
        run.run_queue(tmp_path / 'failed', fail)
    assert calls == [(17, 'B')]
    assert json.loads((tmp_path / 'failed/exit.json').read_text())['completed_fits'] == 0


def test_generated_targets_shuffle_only_features_and_refuse_nontraining_ids():
    run = api()
    global_t = torch.arange(2 * 102, dtype=torch.float32).reshape(2, 102)
    views = torch.arange(2 * 10 * 102, dtype=torch.float32).reshape(2, 10, 102)
    features = torch.arange(2 * 10 * 768, dtype=torch.float32).reshape(2, 10, 768)
    targets = run.TargetTables([1, 2], {1: 0, 2: 0}, global_t, views, features)
    a, b, c = targets.get([1, 2], 'cpu', feature_ids=[2, 1])
    assert torch.equal(a, global_t) and torch.equal(b, views)
    assert torch.equal(c[0], features[1]) and torch.equal(c[1], features[0])
    assert torch.equal(c[:, 7], features[[1, 0], 7]), 'view index is never shuffled'
    with pytest.raises(ValueError):
        targets.get([3], 'cpu')
    with pytest.raises(ValueError):
        targets.get([1, 1], 'cpu')
    assert targets.get([1, 2], 'cpu', with_features=False)[2] is None


def test_generated_component_gradients_are_diagnostic_only_and_once_reduced():
    run = api()
    encoder = torch.nn.Linear(2, 2, bias=False)
    projector = torch.nn.Linear(2, 2, bias=False)
    x = torch.tensor([[1., -2.]])
    feature = encoder(x)
    base_loss = feature.square().mean()
    auxiliary = projector(feature).square().mean()
    before = {k: v.detach().clone() for k, v in encoder.state_dict().items()}
    result = run.component_gradients(base_loss, auxiliary, list(encoder.parameters()), list(projector.parameters()))
    assert result['encoder_base_norm'] > 0 and result['encoder_feature_norm'] > 0
    assert result['projector_feature_norm'] > 0 and -1 <= result['encoder_cosine'] <= 1
    assert all(p.grad is None for p in encoder.parameters())
    assert all(torch.equal(encoder.state_dict()[k], v) for k, v in before.items())


def test_native_authority_refuses_preparation_and_wrong_platform_before_data_reads(monkeypatch):
    run = api()
    monkeypatch.setattr(run.platform, 'system', lambda: 'Darwin')
    with pytest.raises(RuntimeError, match='Linux'):
        run.execute('/never-read-config', '/never-read-authority', '/never-created')


def test_generated_final_identity_failure_cannot_leave_a_complete_queue_receipt(tmp_path):
    run = api()
    def fit(seed, condition, path):
        return dict(seed=seed, condition=condition)
    def refuse(_records):
        raise ValueError('generated matched-order failure')
    with pytest.raises(ValueError, match='matched-order'):
        run.run_queue(tmp_path / 'mismatch', fit, final_check=refuse)
    assert json.loads((tmp_path / 'mismatch/exit.json').read_text())['status'] == 'failed'


def test_generated_C_analysis_is_inside_terminal_boundary_and_receives_every_endpoint(tmp_path):
    run = api()
    root = tmp_path / 'analysis-failure'
    def fit(seed, condition, dest):
        dest.mkdir()
        for endpoint in ('selected', 'last'):
            (dest / (endpoint + '-predictions.json')).write_text(json.dumps(dict(
                seed=seed, condition=condition, rows=[dict(image_id=1, label=0, probabilities=[1.] + [0.] * 101)])))
        return dict(seed=seed, condition=condition, initial_shared_sha256='generated-initial',
                    projector_initial_sha256='generated-P' if condition in ('F', 'F_shuffle') else None,
                    history=[dict(train_order_sha256='generated-' + str(e)) for e in range(20)])
    calls = []
    def refuse(rows, **kwargs):
        calls.append((rows, kwargs))
        assert len(rows) == 24 and {r.endpoint for r in rows} == {'selected', 'last'}
        assert {r.condition for r in rows} == {'B', 'C', 'F', 'F_shuffle'}
        assert kwargs['native_export_parity'] is False
        raise ValueError('generated terminal C analysis failure')
    with pytest.raises(ValueError, match='terminal C analysis'):
        run.run_queue(root, fit, final_check=lambda records: run.finalize_run(
            root, records, validation_labels={1: 0}, duplicate_groups=None, analyzer=refuse, native=False))
    assert len(calls) == 1
    assert json.loads((root / 'exit.json').read_text())['status'] == 'failed'
    assert not (root / 'analysis.json').exists()


def test_future_authority_is_finite_time_and_host_bound_but_generated_checks_are_not_authority():
    run = api()
    doc = dict(task_id=run.TASK, human_training_authorized=True, human_gpu_authorized=True,
               config_sha256='a' * 64, start_epoch=900., research_deadline=2000., stop_deadline=3200.,
               hourly_rate_usd=.5, max_usage_usd=1., preservation_destination='generated-only',
               hostname='generated-host', boot_id='generated-boot', gpu_uuid='generated-gpu')
    run.require_authority(doc, 'a' * 64, now=1000., identity=('generated-host', 'generated-boot', 'generated-gpu'))
    for change in (dict(human_training_authorized=False), dict(max_usage_usd=.01),
                   dict(research_deadline=float('nan')), dict(config_sha256='b' * 64)):
        with pytest.raises(ValueError):
            run.require_authority(dict(doc, **change), 'a' * 64, now=1000.)
    with pytest.raises(ValueError, match='identity'):
        run.require_authority(doc, 'a' * 64, now=1000., identity=('other', 'generated-boot', 'generated-gpu'))


def test_modified_implementation_refuses_before_runtime_import_or_scientific_inputs(tmp_path, monkeypatch):
    import builtins
    run = api()
    config = tmp_path / 'generated-inputs.json'
    config.write_text(json.dumps(dict(schema='flowers_feature_transfer_inputs_v1',
        root=str(tmp_path / 'unread-assets'), source_root=str(tmp_path / 'unread-source'))))
    now = run.time.time()
    authority = tmp_path / 'generated-not-real-authority.json'
    authority.write_text(json.dumps(dict(task_id=run.TASK, human_training_authorized=True,
        human_gpu_authorized=True, config_sha256=run.sha(config), start_epoch=now-1,
        research_deadline=now+60, stop_deadline=now+1260, hourly_rate_usd=.5,
        max_usage_usd=1., preservation_destination='generated-only', implementation_sha256={})))
    monkeypatch.setattr(run.platform, 'system', lambda: 'Linux')
    monkeypatch.setattr(run, 'authenticate_source', lambda _path: dict(evidence_status='generated_test_only'))
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split('.')[0] not in {'torch', 'numpy', 'PIL', 'torchvision'}
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    with pytest.raises(ValueError, match='implementation'):
        run.execute(config, authority, tmp_path / 'never-created')
    assert not (tmp_path / 'never-created').exists()


def generated_identity_io(monkeypatch, *, hostname='generated-host',
                          boot_id='00112233-4455-6677-8899-aabbccddeeff'):
    """Replace only local identity I/O; never query real hardware or /proc."""
    monkeypatch.setattr(socket, 'gethostname', lambda: hostname)
    read_text = Path.read_text
    def read(path, *args, **kwargs):
        if str(path) == '/proc/sys/kernel/random/boot_id':
            return boot_id
        return read_text(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'read_text', read)


@pytest.mark.parametrize('remaining, expected_timeout', [(60., 5.), (1.25, 1.25)])
def test_generated_identity_query_has_a_short_remaining_deadline_bound(monkeypatch, remaining, expected_timeout):
    run = api()
    generated_identity_io(monkeypatch)
    monkeypatch.setattr(run.time, 'time', lambda: 1000.)
    calls = []
    def query(command, **kwargs):
        calls.append((command, kwargs))
        return 'GPU-01234567-89ab-cdef-0123-456789abcdef\n'
    monkeypatch.setattr(subprocess, 'check_output', query)
    assert callable(getattr(run, 'worker_identity', None)), 'missing bounded worker identity helper'
    assert run.worker_identity(1000. + remaining) == (
        'generated-host', '00112233-4455-6677-8899-aabbccddeeff',
        'GPU-01234567-89ab-cdef-0123-456789abcdef')
    assert len(calls) == 1
    assert calls[0][0] == ['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader']
    assert calls[0][1]['text'] is True and calls[0][1]['timeout'] == expected_timeout


@pytest.mark.parametrize('response', ['', 'N/A\n', 'GPU-not-a-uuid\n',
    'GPU-01234567-89ab-cdef-0123-456789abcdef\nGPU-01234567-89ab-cdef-0123-456789abcdee\n'])
def test_generated_identity_rejects_malformed_or_multiple_gpu_responses_once(monkeypatch, response):
    run = api()
    generated_identity_io(monkeypatch)
    calls = []
    def query(*_args, **_kwargs):
        calls.append(1)
        return response
    monkeypatch.setattr(subprocess, 'check_output', query)
    assert callable(getattr(run, 'worker_identity', None)), 'missing bounded worker identity helper'
    with pytest.raises(RuntimeError, match='identity'):
        run.worker_identity(run.time.time() + 60)
    assert calls == [1]


@pytest.mark.parametrize('hostname, boot_id', [('', '00112233-4455-6677-8899-aabbccddeeff'),
    ('generated\nhost', '00112233-4455-6677-8899-aabbccddeeff'), ('generated-host', 'not-a-boot-uuid')])
def test_generated_invalid_local_identity_never_starts_query(monkeypatch, hostname, boot_id):
    run = api()
    generated_identity_io(monkeypatch, hostname=hostname, boot_id=boot_id)
    def forbidden(*_args, **_kwargs):
        raise AssertionError('no query for malformed local identity')
    monkeypatch.setattr(subprocess, 'check_output', forbidden)
    assert callable(getattr(run, 'worker_identity', None)), 'missing bounded worker identity helper'
    with pytest.raises(RuntimeError, match='identity'):
        run.worker_identity(run.time.time() + 60)


def test_generated_expired_or_elapsed_query_budget_refuses_without_retry(monkeypatch):
    run = api()
    generated_identity_io(monkeypatch)
    clock = [1000.]
    monkeypatch.setattr(run.time, 'time', lambda: clock[0])
    calls = []
    def query(*_args, **_kwargs):
        calls.append(1)
        clock[0] = 1002.
        return 'GPU-01234567-89ab-cdef-0123-456789abcdef\n'
    monkeypatch.setattr(subprocess, 'check_output', query)
    assert callable(getattr(run, 'worker_identity', None)), 'missing bounded worker identity helper'
    with pytest.raises(TimeoutError):
        run.worker_identity(1000.)
    assert not calls
    with pytest.raises(TimeoutError):
        run.worker_identity(1001.)
    assert calls == [1]


@pytest.mark.parametrize('failure', ['timeout', 'malformed'])
def test_execute_refuses_identity_failure_before_source_loading_or_asset_native_reads(tmp_path, monkeypatch, failure):
    """Exercise the real entry gate with fake process/host metadata only."""
    from importlib import metadata
    from types import SimpleNamespace
    run = api()
    generated_identity_io(monkeypatch)
    config = tmp_path / 'generated-inputs.json'
    config.write_text(json.dumps(dict(schema='flowers_feature_transfer_inputs_v1',
        root=str(tmp_path / 'unread-assets'), source_root=str(tmp_path / 'unread-source'))))
    now = run.time.time()
    authority = tmp_path / 'generated-not-real-authority.json'
    authority.write_text(json.dumps(dict(task_id=run.TASK, human_training_authorized=True,
        human_gpu_authorized=True, config_sha256=run.sha(config), start_epoch=now-1,
        research_deadline=now+60, stop_deadline=now+1260, hourly_rate_usd=.5, max_usage_usd=1.,
        preservation_destination='generated-only', implementation_sha256={name: run.sha(Path(run.__file__).parent / name)
            for name in ('protocol.py', 'model.py', 'objective.py', 'run.py', 'assets.py', 'analysis.py')})))
    monkeypatch.setattr(run.platform, 'system', lambda: 'Linux')
    monkeypatch.setattr(run, 'authenticate_source', lambda _p: dict(evidence_status='generated_test_only'))
    versions = dict(torch='2.11.0', torchvision='0.26.0', numpy='1.26.4', Pillow='12.2.0', scipy='1.17.1')
    monkeypatch.setattr(metadata, 'version', lambda name: versions[name])
    calls, loaded = [], []
    def query(command, **kwargs):
        calls.append(kwargs)
        assert 0 < kwargs.get('timeout', 0) <= 5, 'GPU query must have a short explicit bound'
        if failure == 'timeout':
            raise subprocess.TimeoutExpired(command, kwargs['timeout'])
        return 'N/A\n'
    monkeypatch.setattr(subprocess, 'check_output', query)
    # Reproduce the inherited unbounded path without importing or running it.
    def inherited_identity():
        return (socket.gethostname(), Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                subprocess.check_output(['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'], text=True).strip())
    def original_source(_root):
        loaded.append(1)
        return SimpleNamespace(base=SimpleNamespace(actual_identity=inherited_identity))
    monkeypatch.setattr(run, 'load_original_source', original_source)
    def forbidden(*_args, **_kwargs):
        raise AssertionError('identity failure must precede asset/native reads')
    monkeypatch.setattr(run, '_inputs', forbidden)
    monkeypatch.setattr(run, '_load_targets', forbidden)
    with pytest.raises(RuntimeError, match='identity'):
        run.execute(config, authority, tmp_path / 'never-created')
    assert len(calls) == 1 and not loaded
    assert not (tmp_path / 'never-created').exists()


def test_generated_orchestration_keeps_earliest_tie_full_state_and_both_base_only_exports(tmp_path, monkeypatch):
    """All fitting/evaluation/CUDA are fakes; only generated CPU states are saved."""
    from types import SimpleNamespace
    from experiments.flowers_feature_transfer import model as adapter
    run = api()
    class FakeCompact(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = torch.nn.Linear(2, 576)
            self.head = torch.nn.Linear(576, 102)
        def to(self, *_args, **_kwargs):
            return super().to('cpu')
        def optimizer_groups(self):
            return [dict(params=list(self.head.parameters()), lr=.001),
                    dict(params=list(self.encoder.parameters()), lr=.0001)]
    attach = adapter.attach_projector
    def fake_attach(base, *, seed):
        wrapped = attach(base, seed=seed)
        # This test checks orchestration/state, not the separately tested 768-D
        # method. Keep its serialized generated fixture under a megabyte.
        wrapped.projector = torch.nn.Linear(576, 2, bias=False)
        original_to = wrapped.to
        wrapped.to = lambda *_a, **_kw: original_to('cpu')
        return wrapped
    monkeypatch.setattr(adapter, 'attach_projector', fake_attach)
    monkeypatch.setattr(run.platform, 'system', lambda: 'Linux')
    for name in ('manual_seed_all', 'reset_peak_memory_stats', 'synchronize', 'empty_cache'):
        monkeypatch.setattr(torch.cuda, name, lambda *_a, **_kw: None)
    monkeypatch.setattr(torch.cuda, 'get_rng_state_all', lambda: [])
    monkeypatch.setattr(torch.cuda, 'max_memory_allocated', lambda: 0)
    monkeypatch.setattr(run, '_loaders', lambda *_a: {
        key: SimpleNamespace(generator=torch.Generator().manual_seed(17)) for key in ('train', 'val')})
    epochs = []
    def fake_epoch(*args, **kwargs):
        epoch = kwargs['epoch']; epochs.append(epoch)
        if epoch in (1, 5, 10, 20):
            kwargs['diagnostics'].extend(dict(epoch=epoch, batch=b, generated=True) for b in range(1, 6))
        return dict(train_order_sha256='generated-order-' + str(epoch), updates=85)
    monkeypatch.setattr(run, 'train_epoch', fake_epoch)
    monkeypatch.setattr(run, 'measure_deployment', lambda *_a, **_kw: dict(evidence_status='generated_test_only'))
    predictions = [dict(image_id=1, label=0, predicted=0, probabilities=[1.] + [0.] * 101)]
    source = SimpleNamespace(model=SimpleNamespace(build_model=lambda *_a, **_kw: FakeCompact()),
        base=SimpleNamespace(evaluate_model=lambda *_a: [dict(row) for row in predictions],
            metrics=lambda _rows: dict(accuracy=.5, macro_recall=.5),
            save_tensors=lambda path, payload: torch.save(payload, path)))
    result = run.fit_native(source, dict(root=str(tmp_path), initializer='unused', images='unused'),
        dict(rows=[]), object(), seed=17, condition='F', out=tmp_path / 'generated-fit',
        deadline=run.time.time() + 120, binding=dict(evidence_status='generated_test_only'))
    assert epochs == list(range(1, 21)) and result['selected_epoch'] == 1
    selected = torch.load(tmp_path / 'generated-fit/selected.pt', weights_only=True)
    last = torch.load(tmp_path / 'generated-fit/last.pt', weights_only=True)
    assert selected['epoch'] == 1 and last['epoch'] == 20
    assert all(key in selected for key in ('optimizer_state', 'torch_rng', 'cuda_rng', 'loader_rng', 'python_rng', 'numpy_rng'))
    for endpoint in ('selected', 'last'):
        deployed = torch.load(tmp_path / 'generated-fit' / (endpoint + '-deployment.pt'), weights_only=True)
        assert not deployed['projector_at_deployment']
        assert not any('projector' in key or key.startswith('base.') for key in deployed['model_state'])
