"""Real two-stage generated checkpoint through prediction, metrics and HTTP."""
import base64
import importlib
import json
from http.client import HTTPConnection
import runpy
import threading

import pytest


@pytest.fixture(scope='module')
def checkpoint(tmp_path_factory):
    from experiments.leaf_reference.investigator_train import fit_investigator
    root = tmp_path_factory.mktemp('investigator-integration')
    helpers = runpy.run_path('tests/leaf_reference/test_investigator_train.py')
    source = helpers['fixture'](root)
    fit_investigator(source, root/'fit', **helpers['config']())
    doc = json.loads(source.read_text())
    doc['items'] = [r for r in doc['items'] if r['split']=='validation']
    validation = root/'validation.json'
    validation.write_text(json.dumps(doc))
    return root, root/'fit/selected.pt', validation


@pytest.mark.parametrize('policy', ['learned', 'random', 'fixed', 'preview_contrast'])
def test_generated_fit_to_full_coverage_metrics(checkpoint, tmp_path, policy):
    from experiments.leaf_reference.investigator_evaluate import evaluate_investigator
    predict = importlib.import_module('experiments.leaf_reference.investigator_predict')
    _, weights, validation = checkpoint
    result = predict.predict_investigator(validation, weights, tmp_path/policy,
                                         policy=policy, synthetic=True)
    rows = [json.loads(s) for s in (tmp_path/policy/'predictions.jsonl').read_text().splitlines()]
    assert result['records']==len(rows)==6
    assert all(r['status']=='valid' and r['trace']['image_size']==64 for r in rows)
    assert all('label_id' not in r and len(r['trace']['steps'])==4 for r in rows)
    report = evaluate_investigator(validation, tmp_path/policy/'predictions.jsonl',
                                  tmp_path/policy/'metrics.json', synthetic=True)
    assert report['complete'] and report['population_count']==6
    assert report['comparison_mode']=='fixed_budget'
    assert sum(report['pooled']['paired'].values())==6
    with pytest.raises(ValueError, match='existing'):
        predict.predict_investigator(validation, weights, tmp_path/policy, policy=policy, synthetic=True)


def test_changed_population_refused_before_creating_output(checkpoint, tmp_path):
    predict = importlib.import_module('experiments.leaf_reference.investigator_predict')
    _, weights, validation = checkpoint
    doc = json.loads(validation.read_text())
    doc['items'][0]['group_id'] += '-changed'
    wrong = tmp_path/'wrong.json'; wrong.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match='validation'):
        predict.predict_investigator(wrong, weights, tmp_path/'out', synthetic=True)
    assert not (tmp_path/'out').exists()


def test_model_errors_retained_in_denominator(checkpoint, tmp_path, monkeypatch):
    from experiments.leaf_reference.investigator_evaluate import evaluate_investigator
    predict = importlib.import_module('experiments.leaf_reference.investigator_predict')
    _, weights, validation = checkpoint
    def fail(*a, **kw): raise RuntimeError('generated failure')
    monkeypatch.setattr(predict, 'investigate', fail)
    predict.predict_investigator(validation, weights, tmp_path/'out', synthetic=True)
    report = evaluate_investigator(validation, tmp_path/'out/predictions.jsonl', tmp_path/'report.json', synthetic=True)
    assert report['complete'] and report['pooled']['final']['accuracy']==0
    assert report['pooled']['effort']['unobserved_count']==6


def test_checkpoint_http_uses_bound_resolution_and_actual_trace(checkpoint):
    from experiments.leaf_reference.investigator_train import load_investigator_checkpoint
    from experiments.leaf_reference.investigator_app import make_server
    from experiments.leaf_reference.investigator_evaluate import validate_trace
    root, weights, validation = checkpoint
    model, meta = load_investigator_checkpoint(weights)
    server = make_server(model,meta,port=0)
    thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    conn = HTTPConnection('127.0.0.1',server.server_port,timeout=10)
    try:
        conn.request('GET','/api/info');info=json.loads(conn.getresponse().read())
        assert info['mode']=='engineering_only' and info['checkpoint']['image_size']==64
        doc=json.loads(validation.read_text())
        raw=(root/doc['items'][0]['image_path']).read_bytes()
        body=json.dumps(dict(image_base64=base64.b64encode(raw).decode(),policy='fixed',max_steps=3,
                             stop_on_nonpositive=False))
        conn.request('POST','/api/investigate',body,{'Content-Type':'application/json',
                                                  'X-Investigator-Token':info['token']})
        response=conn.getresponse();result=json.loads(response.read())
        assert response.status==200 and result['engineering_only'] is True
        assert result['trace']['image_size']==64 and len(result['trace']['steps'])==4
        validate_trace(result['trace'])
    finally:
        conn.close();server.shutdown();server.server_close();thread.join(2)
