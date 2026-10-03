"""Generated files and injected predictors; never opens retained images/models."""
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from experiments.leaf_inference.workflow import run_prediction
from experiments.leaf_inference.__main__ import main

LABELS = ['early_blight', 'late_blight', 'leaf_mold']


def image_bytes():
    stream = io.BytesIO(); Image.new('RGB', (40, 32), 'green').save(stream, 'PNG')
    return stream.getvalue()


@pytest.fixture
def runtime(monkeypatch):
    import sys
    state = {'threads': 7}
    torch = SimpleNamespace(__version__='generated', get_num_threads=lambda: state['threads'],
                            set_num_threads=lambda n: state.update(threads=n))
    monkeypatch.setitem(sys.modules, 'torch', torch)
    return state


class Backend:
    identity = dict(checkpoint_sha256='a'*64, recipe='generated', device='cpu', dtype='float32')

    def predict_bytes(self, data):
        assert data == image_bytes()
        return dict(labels=LABELS, probabilities=[0.2, 0.7, 0.1], predicted_label='late_blight')


def test_sorted_batch_error_accounting_one_load_restore(tmp_path, runtime):
    source = tmp_path/'images'; source.mkdir()
    for name in ('b.PNG', 'a.jpg'): (source/name).write_bytes(image_bytes())
    (source/'c.webp').write_bytes(b'broken')
    (source/'other.txt').write_text('skip'); (source/'sub').mkdir()
    (source/'linked.png').symlink_to(source/'a.jpg')
    loads = []
    def factory(model, root):
        assert runtime['threads'] == 2
        loads.append((model, root)); return Backend()
    output = tmp_path/'output'
    summary = run_prediction('dino', source, output, root=tmp_path, backend_factory=factory)
    assert loads == [('dino', tmp_path)] and runtime['threads'] == 7
    assert {k: summary[k] for k in ('selected', 'success', 'error', 'skipped')} == dict(
        selected=3, success=2, error=1, skipped=3)
    assert summary['complete'] and summary['scope'] == 'uncalibrated_closed_set_user_inference'
    assert summary == json.loads((output/'summary.json').read_text())
    rows = [json.loads(line) for line in (output/'predictions.jsonl').read_text().splitlines()]
    assert [r['input_path'] for r in rows] == ['a.jpg', 'b.PNG', 'c.webp']
    assert rows[0]['sha256'] == hashlib.sha256(image_bytes()).hexdigest()
    assert rows[0]['probabilities'] == [0.2, 0.7, 0.1]
    assert rows[2]['status'] == 'error' and rows[2]['sha256'] == hashlib.sha256(b'broken').hexdigest()
    assert sorted(p.name for p in output.iterdir()) == ['predictions.jsonl', 'summary.json']


@pytest.mark.parametrize('problem', ['existing', 'nested', 'symlink', 'unsupported', 'empty', 'malformed', 'oversize'])
def test_preflight_before_factory(tmp_path, runtime, problem):
    source = tmp_path/'image.png'; source.write_bytes(image_bytes()); output = tmp_path/'out'
    if problem == 'existing': output.mkdir()
    if problem in ('nested', 'empty'):
        source = tmp_path/'folder'; source.mkdir()
        if problem == 'nested':
            (source/'ok.png').write_bytes(image_bytes()); output = source/'out'
    if problem == 'symlink':
        link = tmp_path/'link.png'; link.symlink_to(source); source = link
    if problem == 'unsupported': source = tmp_path/'image.txt'; source.write_bytes(image_bytes())
    if problem == 'malformed': source.write_bytes(b'bad')
    if problem == 'oversize':
        with source.open('wb') as stream: stream.truncate(8*2**20+1)
    with pytest.raises((ValueError, OSError)):
        run_prediction('dino', source, output, root=tmp_path,
                       backend_factory=lambda *a: pytest.fail('preflight must precede model'))
    assert runtime['threads'] == 7
    assert not (output/'summary.json').exists()


@pytest.mark.parametrize('failure', [RuntimeError('model failed'), KeyboardInterrupt(), ValueError('model invalid')])
def test_fatal_not_image_error_no_summary_and_threads_restored(tmp_path, runtime, failure):
    source = tmp_path/'i.png'; source.write_bytes(image_bytes())
    class Bad(Backend):
        def predict_bytes(self, data): raise failure
    with pytest.raises(type(failure)):
        run_prediction('compact', source, tmp_path/'out', root=tmp_path, backend_factory=lambda *a: Bad())
    assert not (tmp_path/'out/summary.json').exists() and runtime['threads'] == 7


@pytest.mark.parametrize('change', [dict(probabilities=[float('nan'), .7, .3]),
    dict(probabilities=[.1, .1, .1]), dict(labels=list(reversed(LABELS))),
    dict(predicted_label='leaf_mold')])
def test_invalid_scores_fail_without_complete_export(tmp_path, runtime, change):
    source = tmp_path/'i.png'; source.write_bytes(image_bytes())
    class Bad(Backend):
        def predict_bytes(self, data): return dict(super().predict_bytes(data), **change)
    with pytest.raises(ValueError):
        run_prediction('dino', source, tmp_path/'out', root=tmp_path, backend_factory=lambda *a: Bad())
    assert not (tmp_path/'out/summary.json').exists()


@pytest.mark.parametrize('kind,exitcode', [('good', 0), ('batch', 1), ('fatal', 2), ('interrupt', 130)])
def test_cli_exit_codes(tmp_path, runtime, kind, exitcode):
    source = tmp_path/'i.png'; source.write_bytes(image_bytes())
    if kind == 'batch':
        source = tmp_path/'folder'; source.mkdir(); (source/'bad.png').write_bytes(b'bad')
    def factory(*a):
        if kind == 'fatal': raise RuntimeError('failed runtime')
        if kind == 'interrupt': raise KeyboardInterrupt
        return Backend()
    assert main(['--model', 'compact', '--input', str(source), '--output', str(tmp_path/'out')],
                root=tmp_path, backend_factory=factory) == exitcode


def test_pixel_limit_before_decode_or_factory(tmp_path, runtime, monkeypatch):
    source = tmp_path/'i.png'; source.write_bytes(image_bytes())
    class Oversized:
        format = 'PNG'; width = 20_000_001; height = 1
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def load(self): pytest.fail('oversized image must not be decoded')
    monkeypatch.setattr(Image, 'open', lambda *a, **k: Oversized())
    with pytest.raises(ValueError):
        run_prediction('dino', source, tmp_path/'out', root=tmp_path,
                       backend_factory=lambda *a: pytest.fail('must not construct model'))
    assert not (tmp_path/'out').exists()


def test_runbook_documents_actual_contract():
    text = (Path(__file__).resolve().parents[2]/'docs/PREDICT.md').read_text()
    for token in ('project.py predict --model dino', 'project.py predict --model compact',
                  'predictions.jsonl', 'summary.json', '8 MiB', '20 million',
                  '130', 'uncalibrated_closed_set_user_inference', 'not calibrated',
                  'working directory', 'no automatic resume'):
        assert token in text


@pytest.mark.parametrize('kind', ['tiny', 'animated'])
@pytest.mark.parametrize('batch', [False, True])
def test_original_compact_image_boundary_not_a_model_failure(tmp_path, runtime, kind, batch):
    stream = io.BytesIO()
    image = Image.new('RGB', (8, 8) if kind == 'tiny' else (40, 32), 'green')
    if kind == 'animated':
        image.save(stream, 'PNG', save_all=True,
                   append_images=[Image.new('RGB', (40, 32), 'red')], duration=20)
    else: image.save(stream, 'PNG')
    folder = tmp_path/'input'; folder.mkdir(); bad = folder/'bad.png'; bad.write_bytes(stream.getvalue())
    calls = []
    class NeverPredict(Backend):
        def predict_bytes(self, data): pytest.fail('bad compact image reached model')
    def factory(*a): calls.append(1); return NeverPredict()
    if batch:
        summary = run_prediction('compact', folder, tmp_path/'out', root=tmp_path, backend_factory=factory)
        assert summary['error'] == 1 and summary['success'] == 0 and calls == [1]
        row = json.loads((tmp_path/'out/predictions.jsonl').read_text())
        assert row['status'] == 'error' and row['error']['category'] == 'invalid_image'
    else:
        with pytest.raises(ValueError):
            run_prediction('compact', bad, tmp_path/'out', root=tmp_path, backend_factory=factory)
        assert calls == [] and not (tmp_path/'out').exists()
