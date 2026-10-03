import importlib.util
import hashlib
import json
import tarfile
from pathlib import Path
import pytest


def exporter():
    assert importlib.util.find_spec('experiments.leaf_reference.export') is not None, 'compact export missing'
    from experiments.leaf_reference import export
    return export


def test_package_contains_source_not_app_models_or_environment(tmp_path):
    ex=exporter(); package=tmp_path/'kit.tar.gz'
    ex.package_source(package)
    with tarfile.open(package) as archive:
        names=archive.getnames()
    assert 'experiments/leaf_reference/queue.py' in names
    assert 'experiments/leaf_reference/requirements.txt' in names
    assert 'experiments/leaf_reference/benchmark.py' in names
    assert not any('/web/' in n or n.endswith('/app.py') or '/tests/' in n or '/.venv/' in n for n in names)
    with pytest.raises(FileExistsError): ex.package_source(package)


def test_unfinished_results_cannot_be_exported(tmp_path):
    ex=exporter(); output=tmp_path/'run'; (output/'state').mkdir(parents=True)
    (output/'state/queue-state.json').write_text(json.dumps({'status':'running'}))
    with pytest.raises(ValueError,match='complete'): ex.export_results(output,tmp_path/'results.tar.gz')
    assert not (tmp_path/'results.tar.gz').exists()


def completed_run(tmp_path):
    root=tmp_path/'run'
    (root/'state').mkdir(parents=True);(root/'fits/one').mkdir(parents=True);(root/'predictions').mkdir()
    (root/'fits/one/selected.pt').write_bytes(b'fixture selected')
    (root/'fits/one/last.pt').write_bytes(b'fixture rolling')
    (root/'fits/one/history.json').write_text('{}')
    (root/'predictions/one.jsonl').write_text('{}\n')
    (root/'predictions/one.jsonl.binding.json').write_text('{}')
    (root/'producer').mkdir()
    (root/'producer/run-inputs.json').write_text('{}')
    (root/'producer/source.tar.gz').write_bytes(b'fixture source archive')
    state={'status':'complete','jobs':['train-one','predict-one'], 'completed':['train-one','predict-one']}
    state['output_hashes']={}
    for job, names in {'train-one':['fits/one/selected.pt','fits/one/history.json'],
                       'predict-one':['predictions/one.jsonl','predictions/one.jsonl.binding.json']}.items():
        state['output_hashes'][job]={str(root/name):hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names}
    (root/'state/queue-state.json').write_text(json.dumps(state))
    return root


def test_finished_export_retains_each_selected_fit_not_rolling_state(tmp_path):
    ex=exporter(); root=completed_run(tmp_path)
    dest=tmp_path/'results.tar.gz'
    ex.export_results(root,dest)
    with tarfile.open(dest) as archive:names=archive.getnames()
    assert 'results/fits/one/selected.pt' in names
    assert 'results/predictions/one.jsonl' in names
    assert 'results/predictions/one.jsonl.binding.json' in names
    assert 'results/producer/run-inputs.json' in names
    assert not any(n.endswith('last.pt') for n in names)


def test_missing_selected_fit_blocks_export(tmp_path):
    ex=exporter(); root=tmp_path/'run';(root/'state').mkdir(parents=True)
    (root/'state/queue-state.json').write_text(json.dumps({'status':'complete','jobs':['train-x'],'completed':['train-x']}))
    with pytest.raises(ValueError,match='selected|missing'):ex.export_results(root,tmp_path/'results.tar.gz')


def test_changed_final_predictions_cannot_be_exported(tmp_path):
    ex=exporter(); root=completed_run(tmp_path)
    (root/'predictions/one.jsonl').write_text('changed\n')
    with pytest.raises(ValueError,match='changed|identity'):ex.export_results(root,tmp_path/'results.tar.gz')
    assert not (tmp_path/'results.tar.gz').exists()


def test_missing_producer_records_blocks_export(tmp_path):
    ex=exporter(); root=completed_run(tmp_path)
    (root/'producer/run-inputs.json').unlink()
    with pytest.raises(ValueError,match='producer'):ex.export_results(root,tmp_path/'results.tar.gz')
