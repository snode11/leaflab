"""Source-only queue, portability and real generated-model integration."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import runpy

import pytest


def runner():
    name = 'experiments.leaf_reference.cross_source_run'
    assert importlib.util.find_spec(name), 'cross-source runner missing'
    return importlib.import_module(name)


def fixture(tmp_path):
    factory = runpy.run_path(str(Path(__file__).with_name('test_challenger_run.py')))['source_fixture']
    return factory(tmp_path/'images')


def test_check_has_exact_queue_and_creates_no_outputs(tmp_path):
    source = fixture(tmp_path); before = set(tmp_path.rglob('*'))
    result = runner().check_study(source, None, synthetic=True)
    assert result['source_train_images'] == 18
    assert result['source_validation_images'] == 6
    assert result['fit_count'] == 16 and len(result['jobs']) == 16
    assert set(tmp_path.rglob('*')) == before
    assert result['external_images_queued'] == 0


def test_real_overrides_rejected_before_any_work(tmp_path):
    with pytest.raises(ValueError, match='recipe|fixed'):
        runner().run_study(tmp_path/'missing', None, tmp_path/'out', epochs=1)
    assert not (tmp_path/'out').exists()


def test_invalid_deadline_rejected_before_any_work(tmp_path):
    with pytest.raises(ValueError, match='seconds|deadline'):
        runner().run_study(tmp_path/'missing', None, tmp_path/'out', max_seconds=0)
    assert not (tmp_path/'out').exists()


def test_generated_full_queue_reload_and_evaluation(tmp_path):
    source = fixture(tmp_path); output = tmp_path/'run'
    result = runner().run_study(source, None, output, synthetic=True,
                                epochs=1, image_size=64, max_seconds=180)
    assert result['complete'] is True and result['completed_fits'] == 16
    assert result['synthetic'] is True and result['external_images_queued'] == 0
    for name, digest in result['outputs'].items():
        assert hashlib.sha256((output/name).read_bytes()).hexdigest() == digest
    state = json.loads((output/'queue-state.json').read_text())
    assert state['status'] == 'complete' and len(state['completed']) == 16
    assert (output/'evaluation'/'report.json').is_file()
    from experiments.leaf_reference.cross_source_train import load_cross_source
    model, metadata = load_cross_source(output/'cross_source'/'final'/'selected.pt')
    assert metadata['arm'] == 'cross_source'
    assert sum(p.numel() for p in model.parameters()) < 2_000_000
    with pytest.raises(ValueError, match='fresh|exist'):
        runner().run_study(source, None, output, synthetic=True, epochs=1, image_size=64)


def test_failure_preserves_progress_without_completion(tmp_path, monkeypatch):
    source = fixture(tmp_path); output = tmp_path/'run'
    m = runner()
    from experiments.leaf_reference import cross_source_train
    def fail(*args, **kwargs):
        assert 0 < kwargs['max_seconds'] <= 3600
        raise TimeoutError('bounded generated failure')
    monkeypatch.setattr(cross_source_train, 'fit_cross_source', fail)
    with pytest.raises(TimeoutError):
        m.run_study(source, None, output, synthetic=True, epochs=1, image_size=64)
    assert not (output/'completion.json').exists()
    assert json.loads((output/'queue-state.json').read_text())['status'] == 'failed'


def test_cli_help_does_not_load_training_or_download():
    import subprocess
    import sys
    result = subprocess.run([sys.executable, '-m',
        'experiments.leaf_reference.cross_source_run', '--help'], capture_output=True, text=True)
    assert result.returncode == 0 and 'check' in result.stdout and 'smoke' in result.stdout


def test_source_smoke_discards_models_and_reports_no_accuracy(tmp_path):
    source = fixture(tmp_path); before = set(tmp_path.rglob('*'))
    result = runner().smoke_study(source, None, synthetic=True, image_size=64)
    assert result['complete'] and result['accuracy_measured'] is False
    assert len(result['arms']) == 4 and result['source_training_images_used'] == 1
    assert result['arms']['frozen']['encoder_gradients'] == 0
    assert result['arms']['finetune']['encoder_gradients'] > 0
    assert set(tmp_path.rglob('*')) == before


def test_cuda_smoke_refuses_unavailable_device_without_fallback(tmp_path, monkeypatch):
    import torch
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: False)
    with pytest.raises(ValueError, match='CUDA unavailable'):
        runner().smoke_study(tmp_path/'missing', None, device='cuda', synthetic=True)
