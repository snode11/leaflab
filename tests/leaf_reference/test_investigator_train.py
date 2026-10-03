"""Generated-only two-stage supervision and checkpoint tests."""
import hashlib
import importlib
import importlib.util
import json

import pytest
from PIL import Image

LABELS = ('early_blight', 'late_blight', 'leaf_mold')


def mod():
    name = 'experiments.leaf_reference.investigator_train'
    assert importlib.util.find_spec(name), 'investigator trainer missing'
    return importlib.import_module(name)


def fixture(root):
    rows = []
    for split in ('train', 'validation'):
        for source in ('plantvillage', 'plantseg'):
            for label in LABELS:
                key = f'{source}-{split}-{label}'
                path = root / f'{key}.png'
                Image.new('RGB', (72, 80), (20 + len(rows)*12, 60, 100)).save(path)
                rows.append(dict(image_id=key, group_id=key, dataset_id=source, split=split,
                    label_id=label, eligibility='leaf', image_path=path.name,
                    image_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    path = root / 'source.json'
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True, workflow='automatic_leaf_whole_image_v1',
        input_kind='whole_image', image_root=str(root), labels=list(LABELS), source_cohort_sha256='a'*64, items=rows)))
    return path


def config():
    return dict(encoder_weights=None, epochs=1, policy_epochs=1, batch_size=6, image_size=64,
                threads=1, synthetic=True)


def test_utility_correct_label_cost_and_detachment():
    import torch
    t = mod()
    before = torch.tensor([[1., 0., -1.], [0., 1., -1.]], requires_grad=True)
    after = torch.tensor([[[3., 0., -1.], [-1., 3., 0.]],
                          [[0., 3., -1.], [3., -1., 0.]]], requires_grad=True)
    labels = torch.tensor([0, 1])
    target = t.utility_targets(before, after, labels)
    ce = torch.nn.functional.cross_entropy
    expected = ce(before, labels, reduction='none')[:, None] - ce(
        after.flatten(0,1), labels[:,None].expand(-1,2).reshape(-1), reduction='none').reshape(2,2) - .02
    assert torch.allclose(target, expected)
    assert not target.requires_grad and target.grad_fn is None
    assert (target[:,0] > 0).all() and (target[:,1] < -.02).all()
    assert torch.allclose(t.utility_targets(before, before[:,None,:], labels), torch.full((2,1), -.02))


def test_trajectories_deterministic_varied_and_no_repeats():
    t = mod()
    a = t.pair_trajectory('image-a', seed=3, epoch=0)
    assert a == t.pair_trajectory('image-a', seed=3, epoch=0)
    assert len(a) == len(set(a)) == 3 and all(0 <= k < 36 for k in a)
    assert len({tuple(t.pair_trajectory('image-a', seed=3, epoch=e)) for e in range(8)}) > 1


@pytest.mark.parametrize('defect', ['heldout', 'group', 'missing_cell', 'hash', 'real_without_pin'])
def test_admission_refuses_before_output(tmp_path, monkeypatch, defect):
    t = mod(); path = fixture(tmp_path)
    doc = json.loads(path.read_text())
    if defect == 'heldout': doc['items'][0]['split'] = 'test'
    if defect == 'group': doc['items'][-1]['group_id'] = doc['items'][0]['group_id']
    if defect == 'missing_cell': doc['items'].pop(0)
    if defect == 'hash': doc['items'][0]['image_sha256'] = '0'*64
    path.write_text(json.dumps(doc))
    monkeypatch.setattr(t, 'build_investigator_model', lambda **k: pytest.fail('constructed model before refusal'))
    with pytest.raises(ValueError):
        t.fit_investigator(path, tmp_path / 'fit', **dict(config(), synthetic=defect != 'real_without_pin'))
    assert not (tmp_path / 'fit').exists()


def test_selector_frozen_backbone_varied_prefixes_and_weights():
    import torch
    from experiments.leaf_reference.investigator import build_investigator_model
    t = mod()
    model = build_investigator_model()
    t.freeze_for_selector(model)
    before = {k:v.clone() for k,v in model.state_dict().items()}
    state = torch.randn(2,64)
    cache = dict(state=state, tokens=torch.randn(2,9,64), logits=torch.randn(2,3), regions=torch.randn(2,9,64))
    seen = []
    original = model.score_actions
    def track(state, tokens, logits):
        assert not state.requires_grad and not tokens.requires_grad and not logits.requires_grad
        seen.append(state.clone())
        return original(state,tokens,logits)
    model.score_actions = track
    losses = t.selector_losses(model, cache, torch.tensor([0,1]), [[0,1,2],[3,4,5]])
    assert losses.shape == (2,) and torch.isfinite(losses).all()
    assert len(seen) == 3 and not torch.equal(seen[0],seen[1]) and not torch.equal(seen[1],seen[2])
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=.01)
    optimizer.zero_grad(); losses.mean().backward(); optimizer.step()
    changed = [k for k,v in model.state_dict().items() if not torch.equal(v,before[k])]
    assert changed and all(k.startswith('action_head.') for k in changed)
    assert not model.training
    rows = json.loads(json.dumps([dict(image_id=f'{s}{c}',group_id=f'{s}{c}',dataset_id=s,label_id=c,split='train')
            for s in ('plantvillage','plantseg') for c in LABELS]))
    assert t.training_weights(rows) == {r['image_id']:1. for r in rows}


def test_actual_generated_two_stage_fit_save_load(tmp_path):
    import torch
    t = mod(); path = fixture(tmp_path); out = tmp_path/'fit'
    result = t.fit_investigator(path,out,**config())
    assert result['complete'] and result['stage'] == 'selector'
    assert {p.name for p in out.iterdir()} == {'last.pt','selected.pt','history.json'}
    model, meta = t.load_investigator_checkpoint(out/'selected.pt')
    assert meta['synthetic'] is True and meta['labels'] == list(LABELS)
    assert meta['source_manifest_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert meta['checkpoint_sha256'] == hashlib.sha256((out/'selected.pt').read_bytes()).hexdigest()
    assert meta['stage'] == 'selector' and meta['complete']
    assert meta['config']['acquisition_cost'] == .02 and not meta['config']['selection_stop_on_nonpositive']
    model.eval()
    with torch.inference_mode():
        first = model.preview(torch.zeros(2,3,64,64))
    other, same = t.load_investigator_checkpoint(out/'selected.pt')
    with torch.inference_mode():
        second = other.preview(torch.zeros(2,3,64,64))
    assert torch.equal(first['logits'],second['logits']) and meta == same
    history = json.loads((out/'history.json').read_text())['history']
    assert [h['stage'] for h in history] == ['classifier','selector']
    before = {p.name:p.read_bytes() for p in out.iterdir()}
    with pytest.raises(ValueError, match='resume|nonempty|existing'):
        t.fit_investigator(path,out,**config())
    assert before == {p.name:p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize('defect', ['labels','method','stage','complete','config','source','code','unknown','initializer'])
def test_checkpoint_metadata_refusal(tmp_path, monkeypatch, defect):
    import torch
    t=mod(); path=fixture(tmp_path); out=tmp_path/'fit'
    t.fit_investigator(path,out,**config())
    saved=torch.load(out/'selected.pt',weights_only=True); m=saved['metadata']
    if defect=='labels': m['labels'].reverse()
    if defect=='method': m['method_id']='relative_leaf_evidence_v1'
    if defect=='stage': m['stage']='classifier'
    if defect=='complete': m['complete']=False
    if defect=='config': m['config']['acquisition_cost']=0
    if defect=='source': m['source_manifest_sha256']='bad'
    if defect=='code': m['code_sha256s']['investigator_train.py']='0'*64
    if defect=='unknown': m['unexpected']='extra'
    if defect=='initializer': m['encoder_sha256']='0'*64
    dest=tmp_path/'wrong.pt'; torch.save(saved,dest)
    monkeypatch.setattr(t,'build_investigator_model',lambda **k:pytest.fail('invalid metadata constructed model'))
    with pytest.raises(ValueError): t.load_investigator_checkpoint(dest)


def test_deadline_is_incomplete_not_resumed(tmp_path):
    t=mod(); path=fixture(tmp_path); out=tmp_path/'fit'
    result=t.fit_investigator(path,out,deadline=0.,**config())
    assert not result['complete']
    assert (out/'last.pt').exists() and not (out/'selected.pt').exists()
    with pytest.raises(ValueError): t.fit_investigator(path,out,**config())


def test_classifier_selection_does_not_call_untrained_selector(tmp_path, monkeypatch):
    import torch
    from experiments.leaf_reference.investigator import build_investigator_model
    t=mod(); source=fixture(tmp_path)
    _,records=t.load_automatic_inputs(source,purpose='train',synthetic=True)
    records=[r for r in records if r['item']['split']=='validation']
    model=build_investigator_model()
    monkeypatch.setattr(model,'score_actions',lambda *a:pytest.fail('untrained selector used for classifier selection'))
    previous=torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        settings=dict(image_size=64,seed=20260924)
        first=t._validate(model,records,settings,torch.device('cpu'),None,stage='classifier')
        second=t._validate(model,records,settings,torch.device('cpu'),None,stage='classifier')
    finally:
        torch.set_num_threads(previous)
    assert first==second


def test_real_non224_rejected_before_source_read(tmp_path, monkeypatch):
    t=mod()
    monkeypatch.setattr(t,'load_automatic_inputs',lambda *a,**k:pytest.fail('source read before bad recipe refused'))
    with pytest.raises(ValueError,match='224'):
        t.fit_investigator(tmp_path/'unread.json',tmp_path/'fit',**dict(config(),synthetic=False))
    assert not (tmp_path/'fit').exists()


def test_low_disk_rejected_before_output(tmp_path, monkeypatch):
    import shutil
    t=mod(); path=fixture(tmp_path)
    monkeypatch.setattr(shutil,'disk_usage',lambda p:type('Usage',(),{'free':14*2**30})())
    with pytest.raises(ValueError,match='15'):
        t.fit_investigator(path,tmp_path/'fit',**config())
    assert not (tmp_path/'fit').exists()


def test_actual_policy_stage_uses_train_cache_and_preserves_classifier(tmp_path, monkeypatch):
    import torch
    t=mod(); source=fixture(tmp_path); out=tmp_path/'fit'
    before={}; cache_roles=[]
    original_freeze=t.freeze_for_selector
    def freeze(model):
        before.update({k:v.clone() for k,v in model.state_dict().items()})
        original_freeze(model)
    original_encode=t._encode
    def encode(model,records,*a,**k):
        assert all(r['item']['split']=='train' for r in records)
        if not torch.is_grad_enabled(): cache_roles.extend(r['item']['image_id'] for r in records)
        return original_encode(model,records,*a,**k)
    monkeypatch.setattr(t,'freeze_for_selector',freeze)
    monkeypatch.setattr(t,'_encode',encode)
    t.fit_investigator(source,out,**config())
    saved=torch.load(out/'selected.pt',weights_only=True)
    after=saved['model_state']
    changed=[k for k in after if not torch.equal(before[k],after[k])]
    assert changed and all(k.startswith('action_head.') for k in changed)
    expected=[r['image_id'] for r in json.loads(source.read_text())['items'] if r['split']=='train']
    assert sorted(cache_roles)==sorted(expected)
    history=json.loads((out/'history.json').read_text())['history']
    assert [(h['stage'],h['selection_policy']) for h in history]==[('classifier','random'),('selector','learned')]
