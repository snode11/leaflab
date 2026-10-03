"""Compact archives made only from generated source/artifact bytes."""
import hashlib
import importlib
import json
from pathlib import Path
import tarfile

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.blindfold_export')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kit(tmp_path, monkeypatch):
    m = module()
    code = tmp_path / 'code'; code.mkdir()
    for name in m.SOURCE_FILES: (code / name).write_text('generated source fixture ' + name)
    monkeypatch.setattr(m, '__file__', str(code / 'blindfold_export.py'))
    return m, code


def finished(tmp_path, monkeypatch):
    m, code = kit(tmp_path, monkeypatch)
    root = tmp_path / 'run'; (root/'producer').mkdir(parents=True); (root/'state').mkdir()
    jobs = []
    for kind in ('train', 'predict', 'evaluate'):
        for condition in m.CONDITIONS:
            name = condition + '-seed-20260921'
            paths = ([root/'fits'/name/'selected.pt', root/'fits'/name/'history.json'] if kind == 'train'
                     else [root/'predictions'/(name+'.jsonl'),root/'predictions'/(name+'.jsonl.binding.json')] if kind == 'predict'
                     else [root/'evaluation'/(name+'.json')])
            for path in paths: path.parent.mkdir(parents=True, exist_ok=True); path.write_text('generated '+path.name)
            jobs.append(dict(id=kind+'-'+name, outputs=[str(p) for p in paths]))
    producer = dict(method_id='blindfold_leaf_v1', config={'seeds':[20260921]}, jobs=jobs,
                    source={name:sha(code/name) for name in m.SOURCE_FILES})
    (root/'producer/run-inputs.json').write_text(json.dumps(producer))
    m.package_source(root/'producer/source.tar.gz')
    ids = [j['id'] for j in jobs]
    state = dict(identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(),
                 status='complete', jobs=ids, completed=ids,
                 output_hashes={j['id']:{p:sha(Path(p)) for p in j['outputs']} for j in jobs})
    (root/'state/queue-state.json').write_text(json.dumps(state))
    (root/'fits'/'last.pt').write_text('do not export')
    return m, root


def test_source_allowlist_and_exact_authenticated_reuse(tmp_path, monkeypatch):
    m, code = kit(tmp_path, monkeypatch)
    prepared = tmp_path/'prepared'; prepared.mkdir()
    for name in ('source.json','validation.json','receipt.json','heldout.json'):
        (prepared/name).write_text('{}')
    destination = tmp_path/'kit.tar.gz'
    receipt = m.package_source(destination, prepared_dir=prepared)
    original = destination.read_bytes()
    assert not any('heldout' in p or 'test_' in p or 'ANNOTATION' in p for p in receipt['members'])
    assert m.package_source(destination, prepared_dir=prepared) == receipt
    assert destination.read_bytes() == original
    (code/'blindfold_evaluate.py').write_text('changed source')
    with pytest.raises(ValueError): m.package_source(destination, prepared_dir=prepared)
    assert destination.read_bytes() == original


def test_complete_five_arm_export_and_no_rolling_state(tmp_path, monkeypatch):
    m, root = finished(tmp_path, monkeypatch)
    out = tmp_path/'results.tar.gz'
    receipt = m.export_results(root,out)
    assert len(receipt['members']) == 28
    assert not any('last.pt' in name for name in receipt['members'])
    raw = out.read_bytes()
    assert m.export_results(root,out) == receipt and out.read_bytes() == raw
    (root/'evaluation'/'whole_ce-seed-20260921.json').write_text('tamper')
    with pytest.raises(ValueError): m.export_results(root,out)
    assert out.read_bytes() == raw


@pytest.mark.parametrize('fault', ['missing_job','rolling','wrong_method','source_tamper'])
def test_forged_completed_queue_refuses(tmp_path, monkeypatch, fault):
    m, root = finished(tmp_path, monkeypatch)
    pp = root/'producer/run-inputs.json'; producer = json.loads(pp.read_text())
    sp = root/'state/queue-state.json'; state = json.loads(sp.read_text())
    if fault == 'missing_job':
        producer['jobs'].pop(); state['jobs'].pop(); state['completed'].pop()
    if fault == 'rolling':
        producer['jobs'][0]['outputs'][0] = str(root/'fits/last.pt')
    if fault == 'wrong_method': producer['method_id'] = 'automatic_leaf_consistency_v1'
    if fault == 'source_tamper': producer['source']['blindfold_evaluate.py'] = '0'*64
    pp.write_text(json.dumps(producer))
    state['identity'] = hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    sp.write_text(json.dumps(state))
    with pytest.raises(ValueError): m.export_results(root,tmp_path/'results.tar.gz')


def test_missing_source_dependency_refuses(tmp_path, monkeypatch):
    m, code = kit(tmp_path,monkeypatch)
    (code/'blindfold_queue.py').unlink()
    with pytest.raises(ValueError): m.package_source(tmp_path/'kit.tar.gz')


def test_duplicate_archive_member_refuses(tmp_path, monkeypatch):
    m, code = kit(tmp_path,monkeypatch)
    path = tmp_path/'bad.tar.gz'
    with tarfile.open(path,'w:gz') as archive:
        for name in m.SOURCE_FILES:
            archive.add(code/name,arcname='experiments/leaf_reference/'+name)
        archive.add(code/m.SOURCE_FILES[0],arcname='experiments/leaf_reference/'+m.SOURCE_FILES[0])
    with pytest.raises(ValueError): m.validate_source_archive(path,{name:sha(code/name) for name in m.SOURCE_FILES})
