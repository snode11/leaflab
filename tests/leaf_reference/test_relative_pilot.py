"""Source-only runner guards, with generated metadata and no external dataset."""
import importlib
import json
from pathlib import Path

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.relative_pilot')


def config(tmp_path):
    rows = []
    for source in ('plantvillage', 'plantseg'):
        for split in ('train', 'validation'):
            for index, label in enumerate(('early_blight', 'late_blight', 'leaf_mold')):
                key = f'{source}-{split}-{index}'
                rows.append(dict(image_id=key, group_id=key, dataset_id=source,
                                 split=split, label_id=label, eligibility='leaf',
                                 image_sha256=key))
    base = dict(synthetic=True, schema_version=1, workflow='automatic_leaf_whole_image_v1',
                input_kind='whole_image', image_root=str(tmp_path / 'images'))
    training = tmp_path / 'source.json'
    validation = tmp_path / 'validation.json'
    training.write_text(json.dumps(dict(base, items=rows)))
    validation.write_text(json.dumps(dict(base, items=[r for r in rows if r['split']=='validation'])))
    return dict(method_id='relative_leaf_evidence_v1', phase='source_pilot',
                training_manifest=str(training), validation_manifest=str(validation),
                encoder_weights=None, output=str(tmp_path / 'results'),
                conditions=['attention', 'uniform', 'shuffled', 'learned'],
                seed=20260923, epochs=1, batch_size=2, image_size=64,
                learning_rate=.001, threads=2, device='cpu', max_seconds=7200,
                synthetic=True)


def test_plan_is_source_only_and_does_not_create_output(tmp_path):
    c = config(tmp_path)
    result = module().plan(c)
    assert result['training_images'] == 6
    assert result['validation_images'] == 6
    assert result['fits'] == 4
    assert result['external_predictions'] == 0
    assert not Path(c['output']).exists()


@pytest.mark.parametrize('defect', ['external', 'changed_label', 'duplicate', 'leak', 'fruit'])
def test_bad_population_rejected_before_output(tmp_path, defect):
    c = config(tmp_path)
    path = Path(c['validation_manifest'])
    d = json.loads(path.read_text())
    if defect == 'external': d['items'][0].update(dataset_id='plantcity', split='external')
    if defect == 'changed_label': d['items'][0]['label_id'] = 'leaf_mold'
    if defect == 'duplicate': d['items'].append(d['items'][0])
    if defect == 'fruit': d['items'][0]['eligibility'] = 'fruit'
    if defect == 'leak':
        source = json.loads(Path(c['training_manifest']).read_text())
        source['items'][0]['group_id'] = source['items'][3]['group_id']
        Path(c['training_manifest']).write_text(json.dumps(source))
    path.write_text(json.dumps(d))
    with pytest.raises(ValueError): module().plan(c)
    assert not Path(c['output']).exists()


@pytest.mark.parametrize('key,value', [('device','cuda:0'), ('conditions',['learned']),
    ('max_seconds',7201), ('epochs',True), ('seed',-1), ('synthetic','yes'), ('paid_run',True)])
def test_invalid_scope_or_recipe(tmp_path, key, value):
    c = config(tmp_path)
    c[key] = value
    with pytest.raises(ValueError): module().plan(c)
    assert not Path(c['output']).exists()


def test_output_cannot_contain_inputs(tmp_path):
    c = config(tmp_path)
    c['output'] = str(tmp_path)
    with pytest.raises(ValueError): module().plan(c)


def test_config_relative_paths_and_symlink_rejection(tmp_path):
    c = config(tmp_path)
    c['output'] = 'results'
    path = tmp_path / 'pilot.json'
    path.write_text(json.dumps(c))
    assert module().load_config(path)['output'] == str(tmp_path / 'results')
    (tmp_path / 'alias').symlink_to(tmp_path, target_is_directory=True)
    c['output'] = 'alias/new-result'
    path.write_text(json.dumps(c))
    with pytest.raises(ValueError): module().load_config(path)


def test_cli_help_has_no_model_import():
    import subprocess, sys
    result = subprocess.run([sys.executable, '-c',
        "from experiments.leaf_reference.relative_pilot import main; import sys; "
        "assert 'torch' not in sys.modules; main(['--help'])"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_failure_is_recorded_and_deadline_is_not_reset(tmp_path, monkeypatch):
    p = module()
    c = config(tmp_path)
    def failed(*args):
        raise RuntimeError('generated stage failure')
    monkeypatch.setattr(p, '_perform', failed, raising=False)
    with pytest.raises(RuntimeError, match='generated stage failure'):
        p.run(c)
    state_path = Path(c['output']) / 'state.json'
    state = json.loads(state_path.read_text())
    assert state['status'] == 'failed'
    assert state['completed'] == {}
    monkeypatch.setattr(p.time, 'time', lambda: state['deadline'] + 1)
    with pytest.raises(TimeoutError): p.run(c)
    after = json.loads(state_path.read_text())
    assert after['started_at'] == state['started_at']
    assert after['deadline'] == state['deadline']
    assert after['status'] == 'incomplete'


def test_existing_unrelated_output_not_adopted(tmp_path):
    c = config(tmp_path)
    root = Path(c['output'])
    root.mkdir()
    sentinel = root / 'keep.txt'
    sentinel.write_text('unrelated')
    with pytest.raises(ValueError): module().run(c)
    assert sentinel.read_text() == 'unrelated'
    assert not (root / 'state.json').exists()


def test_producer_retains_evaluator_read_helper(tmp_path):
    producer = module()._producer(config(tmp_path))
    assert 'student_evaluate.py' in producer['source_files']


def test_timed_out_fit_is_incomplete_not_generic_failure(tmp_path, monkeypatch):
    from experiments.leaf_reference import relative_train
    monkeypatch.setattr(relative_train, 'fit_relative',
                        lambda *a, **k: {'complete':False, 'epochs_done':0})
    with pytest.raises(TimeoutError):
        module()._perform(config(tmp_path), 'attention', 'fit', 0)


def test_duplicate_run_lock_refused(tmp_path):
    import fcntl
    c = config(tmp_path)
    root = Path(c['output'])
    root.mkdir()
    with (root / '.pilot.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match='active'):
            module().run(c)
    assert not (root / 'state.json').exists()


def test_generated_actual_network_pilot_and_exact_completed_resume(tmp_path, monkeypatch):
    import hashlib
    from PIL import Image
    p = module()
    c = config(tmp_path)
    image_root = tmp_path / 'images'
    image_root.mkdir()
    source_path = Path(c['training_manifest'])
    source = json.loads(source_path.read_text())
    source['labels'] = ['early_blight', 'late_blight', 'leaf_mold']
    source['source_cohort_sha256'] = 'c' * 64
    for index, row in enumerate(source['items']):
        path = image_root / f'{index}.png'
        Image.new('RGB', (64,64), (index*15,40,100)).save(path)
        row.update(image_path=path.name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    source_path.write_text(json.dumps(source))
    validation = dict(source, items=[r for r in source['items'] if r['split']=='validation'])
    Path(c['validation_manifest']).write_text(json.dumps(validation))
    result = p.run(c)
    assert result['status'] == 'complete'
    assert len(result['completed']) == 12
    root = Path(c['output'])
    decision = json.loads((root/'decision.json').read_text())
    assert decision['external_evaluation_authorized'] is False
    assert decision['qwen8b_training_authorized'] is False
    before = {str(path.relative_to(root)):path.read_bytes() for path in root.rglob('*') if path.is_file()}
    monkeypatch.setattr(p, '_perform', lambda *a: pytest.fail('completed pilot ran work'))
    assert p.run(c) == result
    after = {str(path.relative_to(root)):path.read_bytes() for path in root.rglob('*') if path.is_file()}
    assert before == after
    with (root/'decision.json').open('a') as stream:
        stream.write(' ')
    with pytest.raises(ValueError, match='changed'):
        p.run(c)
