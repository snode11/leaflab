"""Generated six-cell trainer tests; never fit disease images."""
import hashlib
import importlib
import importlib.util
import json

import pytest
from PIL import Image

LABELS = ('early_blight', 'late_blight', 'leaf_mold')


def mod():
    name = 'experiments.leaf_reference.relative_train'
    assert importlib.util.find_spec(name) is not None, 'relative trainer is not implemented'
    return importlib.import_module(name)


def items():
    rows = []
    for source in ('plantvillage', 'plantseg'):
        for label in LABELS:
            for group, count in ((0, 1), (1, 2)):
                for n in range(count):
                    key = f'{source}-{label}-{group}-{n}'
                    rows.append(dict(image_id=key, dataset_id=source, label_id=label,
                                     group_id=f'{source}-{label}-{group}', split='train'))
    return rows


def fixture(root):
    rows = items()
    for source in ('plantvillage', 'plantseg'):
        for label in LABELS:
            key = f'val-{source}-{label}'
            rows.append(dict(image_id=key, dataset_id=source, label_id=label, group_id=key, split='validation'))
    for n, row in enumerate(rows):
        path = root / f'{n}.png'
        Image.new('RGB', (32, 32), (n * 7, 60, 90)).save(path)
        row.update(image_path=path.name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), eligibility='leaf')
    document = dict(schema_version=1, synthetic=True, workflow='automatic_leaf_whole_image_v1',
                    input_kind='whole_image', image_root=str(root), labels=list(LABELS), items=rows,
                    source_cohort='generated', source_cohort_sha256='a' * 64)
    source = root / 'source.json'
    source.write_text(json.dumps(document))
    validation = root / 'validation.json'
    validation.write_text(json.dumps(dict(document, items=[r for r in rows if r['split'] == 'validation'])))
    return source, validation


def tiny(condition, *, encoder_weights=None):
    import torch
    return torch.nn.Sequential(torch.nn.AdaptiveAvgPool2d(1), torch.nn.Flatten(),
                               torch.nn.Dropout(.2), torch.nn.Linear(3, 3))


def args(**kwargs):
    return dict(condition='learned', encoder_weights=None, epochs=2, image_size=64,
                batch_size=6, threads=1, synthetic=True, **kwargs)


def test_six_cell_group_weights():
    rows = items()
    weights = mod().training_weights(rows)
    assert sum(weights.values()) == pytest.approx(len(rows))
    for source in ('plantvillage', 'plantseg'):
        for label in LABELS:
            cell = [r for r in rows if (r['dataset_id'], r['label_id']) == (source, label)]
            assert sum(weights[r['image_id']] for r in cell) == pytest.approx(len(rows) / 6)
            for group in {r['group_id'] for r in cell}:
                assert sum(weights[r['image_id']] for r in cell if r['group_id'] == group) == pytest.approx(len(rows) / 12)
    assert weights == mod().training_weights(list(reversed(rows)))


@pytest.mark.parametrize('defect', ['missing_cell', 'duplicate', 'blank', 'group_label', 'role', 'source'])
def test_bad_weight_inputs(defect):
    rows = items()
    if defect == 'missing_cell': rows = rows[3:]
    if defect == 'duplicate': rows[1]['image_id'] = rows[0]['image_id']
    if defect == 'blank': rows[0]['image_id'] = ' '
    if defect == 'group_label': rows[3]['group_id'] = rows[0]['group_id']
    if defect == 'role': rows[0]['split'] = 'validation'
    if defect == 'source': rows[0]['dataset_id'] = 'plantcity'
    with pytest.raises(ValueError): mod().training_weights(rows)


@pytest.mark.parametrize('defect', ['missing_cell', 'cross_split', 'contradiction', 'heldout', 'hash'])
def test_fit_rejects_before_model_or_output(tmp_path, monkeypatch, defect):
    t = mod()
    source, _ = fixture(tmp_path)
    doc = json.loads(source.read_text())
    if defect == 'missing_cell': doc['items'] = doc['items'][3:]
    if defect == 'cross_split': doc['items'][-1]['group_id'] = doc['items'][0]['group_id']
    if defect == 'contradiction': doc['items'][3]['group_id'] = doc['items'][0]['group_id']
    if defect == 'heldout': doc['items'][0]['split'] = 'test'
    if defect == 'hash': doc['items'][0]['image_sha256'] = '0' * 64
    source.write_text(json.dumps(doc))
    monkeypatch.setattr(t, 'build_relative_model', lambda *a, **k: pytest.fail('constructed model'))
    with pytest.raises(ValueError): t.fit_relative(source, tmp_path / 'fit', **args())
    assert not (tmp_path / 'fit').exists()


def test_roundtrip_completed_resume_and_bindings(tmp_path, monkeypatch):
    t = mod()
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    source, validation = fixture(tmp_path)
    out = tmp_path / 'fit'
    result = t.fit_relative(source, out, **args())
    assert result['complete'] and result['epochs_done'] == 2
    assert {p.name for p in out.iterdir()} == {'last.pt', 'selected.pt', 'history.json'}
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    monkeypatch.setattr(t, 'build_relative_model', lambda *a, **k: pytest.fail('complete resume built model'))
    assert t.fit_relative(source, out, resume=True, **args()) == result
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}
    with pytest.raises(ValueError): t.fit_relative(source, out, **args())
    with pytest.raises(ValueError): t.fit_relative(source, out, resume=True, **dict(args(), seed=9))
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    output = tmp_path / 'predictions.jsonl'
    prediction = t.predict_relative(out / 'selected.pt', validation, output, synthetic=True, threads=1)
    assert prediction['count'] == 6
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert all(r['status'] == 'valid' and r['labels'] == list(LABELS) for r in rows)
    assert all(not {'label_id', 'true_label'} & r.keys() for r in rows)
    side = json.loads(output.with_suffix('.jsonl.binding.json').read_text())
    assert side['training_manifest_sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert side['output_sha256'] == hashlib.sha256(output.read_bytes()).hexdigest()
    monkeypatch.setattr(t, 'build_relative_model', lambda *a, **k: pytest.fail('complete prediction built model'))
    t.predict_relative(out / 'selected.pt', validation, output, synthetic=True, threads=1)
    with pytest.raises(ValueError): t.predict_relative(out / 'selected.pt', source, tmp_path / 'wrong.jsonl', synthetic=True)
    output.write_text(output.read_text() + '\n')
    with pytest.raises(ValueError): t.predict_relative(out / 'selected.pt', validation, output, synthetic=True)


def test_deadline_partial_batch_resume_is_exact(tmp_path, monkeypatch):
    import torch
    t = mod()
    source, _ = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    t.fit_relative(source, tmp_path / 'full', **args())
    clock = [0.]
    def interrupting(*a, **k):
        model = tiny(*a, **k)
        model.register_forward_hook(lambda *unused: clock.__setitem__(0, 2.))
        return model
    monkeypatch.setattr(t, 'build_relative_model', interrupting)
    monkeypatch.setattr(t.time, 'time', lambda: clock[0])
    result = t.fit_relative(source, tmp_path / 'partial', deadline=1., **args())
    assert result['complete'] is False and result['epochs_done'] == 0
    assert not (tmp_path / 'partial/selected.pt').exists()
    state = torch.load(tmp_path / 'partial/last.pt', weights_only=True)
    assert state['cursor'] == 6
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    t.fit_relative(source, tmp_path / 'partial', resume=True, **args())
    a = torch.load(tmp_path / 'full/last.pt', weights_only=True)
    b = torch.load(tmp_path / 'partial/last.pt', weights_only=True)
    assert a['history'] == b['history']
    assert all(torch.equal(v, b['model_state'][k]) for k, v in a['model_state'].items())


def test_invalid_predictions_retained_old_method_refused(tmp_path, monkeypatch):
    import torch
    t = mod()
    source, validation = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    out = tmp_path / 'fit'
    t.fit_relative(source, out, **args())
    def invalid(*a, **k):
        model = tiny(*a, **k)
        model.register_forward_hook(lambda m, x, y: torch.full_like(y, float('nan')))
        return model
    monkeypatch.setattr(t, 'build_relative_model', invalid)
    output = tmp_path / 'invalid.jsonl'
    t.predict_relative(out / 'selected.pt', validation, output, synthetic=True, threads=1)
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(rows) == 6 and all(r['status'] == 'error' and r['probabilities'] is None for r in rows)
    saved = torch.load(out / 'selected.pt', weights_only=True)
    saved['method_id'] = 'blindfold_leaf_v1'
    torch.save(saved, tmp_path / 'old.pt')
    with pytest.raises(ValueError): t.predict_relative(tmp_path / 'old.pt', validation, tmp_path / 'old.jsonl', synthetic=True)


def test_actual_network_generated_fit_predict(tmp_path):
    t = mod()
    source, validation = fixture(tmp_path)
    out = tmp_path / 'actual'
    result = t.fit_relative(source, out, **dict(args(), epochs=1, image_size=64))
    assert result['complete']
    result = t.predict_relative(out / 'selected.pt', validation, tmp_path / 'actual.jsonl', synthetic=True, threads=1)
    assert result['count'] == 6


def test_unsupported_image_size_fails_before_output(tmp_path, monkeypatch):
    t = mod()
    source, _ = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', lambda *a, **k: pytest.fail('constructed model'))
    with pytest.raises(ValueError):
        t.fit_relative(source, tmp_path / 'fit', **dict(args(), image_size=32))
    assert not (tmp_path / 'fit').exists()


def test_weighted_loss_is_global_not_batch_renormalized(tmp_path, monkeypatch):
    import torch
    t = mod()
    source, _ = fixture(tmp_path)
    def constant(*a, **k):
        class Constant(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.anchor = torch.nn.Parameter(torch.zeros(1))
            def forward(self, rgb):
                return self.anchor.mul(0).expand(len(rgb), 3)
        return Constant()
    monkeypatch.setattr(t, 'build_relative_model', constant)
    # A nonuniform cell/group arrangement means batch sums need not equal size.
    losses = []
    original = torch.Tensor.backward
    def capture(self, *a, **k):
        losses.append(float(self.detach()))
        return original(self, *a, **k)
    monkeypatch.setattr(torch.Tensor, 'backward', capture)
    t.fit_relative(source, tmp_path / 'fit', **dict(args(), epochs=1, batch_size=4))
    generator = torch.Generator().manual_seed(20260923)
    order = torch.randperm(18, generator=generator).tolist()
    records = json.loads(source.read_text())['items'][:18]
    weights = t.training_weights(records)
    expected = [sum(weights[records[j]['image_id']] for j in order[i:i+4]) / len(order[i:i+4])
                * float(torch.log(torch.tensor(3.))) for i in range(0,18,4)]
    assert losses == pytest.approx(expected)
    assert len(set(round(v, 4) for v in losses)) > 1


def test_selection_f1_then_accuracy_then_earliest(tmp_path, monkeypatch):
    import torch
    t = mod()
    source, _ = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    scores = iter([(.4,.5), (.4,.7), (.4,.7), (.3,.9)])
    monkeypatch.setattr(t, '_validation', lambda *a: next(scores))
    t.fit_relative(source, tmp_path / 'fit', **dict(args(), epochs=4))
    selected = torch.load(tmp_path / 'fit/selected.pt', weights_only=True)
    assert selected['selected_epoch'] == 2
    assert selected['validation_accuracy'] == .7


def test_atomic_export_interruption_resume(tmp_path, monkeypatch):
    import torch
    t = mod()
    source, _ = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    t.fit_relative(source, tmp_path / 'full', **args())
    original = t._atomic
    writes = [0]
    def interrupted(path, writer):
        original(path, writer)
        if path.name == 'last.pt':
            writes[0] += 1
            if writes[0] == 2: raise OSError('synthetic crash before export')
    monkeypatch.setattr(t, '_atomic', interrupted)
    with pytest.raises(OSError): t.fit_relative(source, tmp_path / 'resume', **args())
    monkeypatch.setattr(t, '_atomic', original)
    t.fit_relative(source, tmp_path / 'resume', resume=True, **args())
    a = torch.load(tmp_path / 'full/last.pt', weights_only=True)
    b = torch.load(tmp_path / 'resume/last.pt', weights_only=True)
    assert a['history'] == b['history']
    assert all(torch.equal(v,b['model_state'][k]) for k,v in a['model_state'].items())
    selected = tmp_path / 'resume/selected.pt'
    selected.write_bytes(b'foreign')
    with pytest.raises(ValueError): t.fit_relative(source, tmp_path / 'resume', resume=True, **args())
    assert selected.read_bytes() == b'foreign'


def test_history_collision_is_not_overwritten(tmp_path, monkeypatch):
    t = mod()
    source, _ = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    out = tmp_path / 'fit'
    t.fit_relative(source, out, **args())
    history = out / 'history.json'
    history.write_bytes(b'foreign history')
    with pytest.raises(ValueError): t.fit_relative(source, out, resume=True, **args())
    assert history.read_bytes() == b'foreign history'


def test_partial_prediction_prefix_recovers_without_resend(tmp_path, monkeypatch):
    t = mod()
    source, validation = fixture(tmp_path)
    monkeypatch.setattr(t, 'build_relative_model', tiny)
    out = tmp_path / 'fit'
    t.fit_relative(source, out, **args())
    dest = tmp_path / 'predictions.jsonl'
    t.predict_relative(out / 'selected.pt', validation, dest, synthetic=True, threads=1)
    full = dest.read_bytes()
    dest.write_bytes(full.splitlines(keepends=True)[0])
    side = dest.with_suffix('.jsonl.binding.json')
    bound = json.loads(side.read_text()); bound.pop('output_sha256')
    side.write_text(json.dumps(bound))
    counts = []
    def tracked(*a, **k):
        model = tiny(*a, **k)
        model.register_forward_hook(lambda m, x, y: counts.append(len(x[0])))
        return model
    monkeypatch.setattr(t, 'build_relative_model', tracked)
    t.predict_relative(out / 'selected.pt', validation, dest, synthetic=True, threads=1)
    assert sum(counts) == 5
    assert dest.read_bytes() == full


def test_nonfinite_training_and_foreign_output_fail_closed(tmp_path, monkeypatch):
    import torch
    t = mod()
    source, _ = fixture(tmp_path)
    def invalid(*a, **k):
        model = tiny(*a, **k)
        model.register_forward_hook(lambda m, x, y: y * float('nan'))
        return model
    monkeypatch.setattr(t, 'build_relative_model', invalid)
    with pytest.raises(ValueError, match='invalid model output'):
        t.fit_relative(source, tmp_path / 'badfit', **args())
    assert not (tmp_path / 'badfit/selected.pt').exists()
    foreign = tmp_path / 'foreign'
    foreign.mkdir(); (foreign / 'keep.txt').write_text('owned elsewhere')
    with pytest.raises(ValueError): t.fit_relative(source, foreign, **args())
    assert (foreign / 'keep.txt').read_text() == 'owned elsewhere'


@pytest.mark.parametrize('case', ['nan_classifier', 'nan_mixed', 'runtime', 'input'])
def test_actual_network_invalid_output_retention_and_failures(tmp_path, monkeypatch, case):
    import torch
    from experiments.leaf_reference.relative import build_relative_model
    t = mod()
    source, validation = fixture(tmp_path)
    out = tmp_path / 'actual'
    t.fit_relative(source, out, **dict(args(), epochs=1))
    def hooked(*a, **k):
        model = build_relative_model(*a, **k)
        if case == 'nan_classifier':
            model.classifier.register_forward_hook(lambda m, x, y: torch.full_like(y, float('nan')))
        if case == 'nan_mixed':
            def mixed(m, x, y):
                output = y.clone()
                output[0] = float('nan')
                return output
            model.classifier.register_forward_hook(mixed)
        if case == 'runtime':
            def failure(*unused):
                raise RuntimeError('synthetic runtime failure')
            model.classifier.register_forward_hook(failure)
        return model
    monkeypatch.setattr(t, 'build_relative_model', hooked)
    if case == 'input':
        original = t._images
        monkeypatch.setattr(t, '_images', lambda *a, **k: original(*a, **k) * float('nan'))
    dest = tmp_path / 'actual-errors.jsonl'
    if case in ('runtime', 'input'):
        exception = RuntimeError if case == 'runtime' else ValueError
        with pytest.raises(exception):
            t.predict_relative(out / 'selected.pt', validation, dest, synthetic=True, threads=1)
        assert not dest.exists()
        assert 'output_sha256' not in json.loads(dest.with_suffix('.jsonl.binding.json').read_text())
        return
    t.predict_relative(out / 'selected.pt', validation, dest, synthetic=True, threads=1)
    rows = [json.loads(line) for line in dest.read_text().splitlines()]
    assert len(rows) == 6
    errors = rows if case == 'nan_classifier' else rows[:1]
    assert all(row['status'] == 'error' and row['predicted_label'] is None
               and row['probabilities'] is None and row['reason'] == 'invalid_model_output' for row in errors)
    if case == 'nan_mixed':
        assert all(row['status'] == 'valid' and row['predicted_label'] in LABELS
                   and len(row['probabilities']) == 3 for row in rows[1:])
    from experiments.leaf_reference.relative_evaluate import evaluate_relative
    report = evaluate_relative(validation, dest, tmp_path / 'errors-report.json', synthetic=True)
    assert report['population_count'] == report['pooled']['n_images'] == 6
    assert report['complete']
    assert report['pooled']['status_counts'] == ({'error': 6} if case == 'nan_classifier' else {'error': 1, 'valid': 5})
    if case == 'nan_classifier':
        assert report['pooled']['accuracy'] == 0
    before = dest.read_bytes()
    side = dest.with_suffix('.jsonl.binding.json')
    side_before = side.read_bytes()
    monkeypatch.setattr(t, 'build_relative_model', lambda *a, **k: pytest.fail('completed errors rebuilt model'))
    t.predict_relative(out / 'selected.pt', validation, dest, synthetic=True, threads=1)
    assert dest.read_bytes() == before and side.read_bytes() == side_before


def test_actual_network_near_tie_selected_roundtrip_resume_evaluate(tmp_path, monkeypatch):
    import torch
    from experiments.leaf_reference.relative import build_relative_model
    from experiments.leaf_reference import evaluate as metric_module
    from experiments.leaf_reference.relative_evaluate import evaluate_relative
    t = mod()
    source, validation = fixture(tmp_path)
    out = tmp_path / 'actual'
    t.fit_relative(source, out, **dict(args(), epochs=1))
    checkpoint = out / 'selected.pt'
    saved = torch.load(checkpoint, weights_only=True)
    # Generated checkpoint fixture: real architecture, strict state round trip,
    # controlled output layer. No production model or recipe is changed.
    saved['model_state']['classifier.weight'].zero_()
    saved['model_state']['classifier.bias'] = torch.tensor([0., 1e-8, -1.])
    torch.save(saved, checkpoint)
    model = build_relative_model('learned')
    model.load_state_dict(torch.load(checkpoint, weights_only=True)['model_state'], strict=True)
    _, records = t.load_automatic_inputs(validation, purpose='predict', synthetic=True)
    validation_rows = []
    original = metric_module._measure
    def capture(items, predictions):
        validation_rows.extend(predictions.values())
        return original(items, predictions)
    monkeypatch.setattr(metric_module, '_measure', capture)
    previous_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        t._validation(model, records, saved['binding']['config'], torch.device('cpu'), None)
    finally:
        torch.set_num_threads(previous_threads)
    assert len(validation_rows) == 6 and all(r['predicted_label'] == 'late_blight' for r in validation_rows)
    dest = tmp_path / 'near-tie.jsonl'
    t.predict_relative(checkpoint, validation, dest, synthetic=True, threads=1)
    rows = [json.loads(line) for line in dest.read_text().splitlines()]
    assert all(r['probabilities'][0] == r['probabilities'][1] for r in rows)
    assert all(r['predicted_label'] == 'late_blight' for r in rows)
    before = dest.read_bytes()
    monkeypatch.setattr(t, 'build_relative_model', lambda *a, **k: pytest.fail('completed prediction rebuilt model'))
    t.predict_relative(checkpoint, validation, dest, synthetic=True, threads=1)
    assert dest.read_bytes() == before
    report = evaluate_relative(validation, dest, tmp_path / 'near-tie-report.json', synthetic=True)
    assert report['complete'] and report['pooled']['confusion_matrix'] == [[0,2,0,0]] * 3
    binding = json.loads(dest.with_suffix('.jsonl.binding.json').read_text())
    # A merely close nonmaximal probability never authorizes the stored class.
    rows[0]['probabilities'] = [.40000001, .4, .19999999]
    with pytest.raises(ValueError): t._validate_rows(rows, records, binding)
