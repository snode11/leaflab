"""Campaign metadata/metrics fixtures; no models, images or training."""
import copy
import importlib
import json
import shutil
import subprocess
import sys

import pytest

from test_cross_source_evaluate import fixture, save, sha, LABELS


def mod():
    return importlib.import_module('experiments.leaf_reference.cross_source_campaign_evaluate')


def authority(tmp_path, monkeypatch):
    source, study, source_items = fixture(tmp_path, monkeypatch, image_mode='missing_root')
    doc = json.loads(source.read_text())
    rows = []
    for dataset, split in [('plantseg', 'test'), ('plantcity', 'external'), ('imtiaz', 'external')]:
        for index, label in enumerate(LABELS):
            key = f'target-{dataset}-{index}'
            rows.append(dict(image_id=key, dataset_id=dataset, group_id=key,
                image_sha256=sha(key.encode()), image_path=f'{key}.png',
                label_id=label, split=split, eligibility='leaf'))
    doc['items'] = rows
    target = tmp_path/'heldout.json'
    save(target, doc)
    return source, target, study, source_items, rows


def test_original_metadata_admission_without_images(tmp_path, monkeypatch):
    source, target, _, source_items, rows = authority(tmp_path, monkeypatch)
    bundle = mod().admit_campaign(source, target, synthetic=True)
    assert bundle['items'] == sorted(rows, key=lambda row: row['image_id'])
    assert bundle['source_items'] == source_items
    assert bundle['source_manifest_sha256'] == sha(source.read_bytes())
    assert bundle['target_manifest_sha256'] == sha(target.read_bytes())
    assert bundle['labels'] == LABELS
    assert bundle['cohort_sha256'] == 'a'*64


@pytest.mark.parametrize('fault', ['duplicate', 'organ', 'role', 'path', 'cohort', 'label', 'overlap', 'hash'])
def test_target_metadata_refuses_mutation(tmp_path, monkeypatch, fault):
    source, target, _, source_items, _ = authority(tmp_path, monkeypatch)
    doc = json.loads(target.read_text())
    row = doc['items'][0]
    if fault == 'duplicate': doc['items'].append(copy.deepcopy(row))
    if fault == 'organ': row['eligibility'] = 'fruit'
    if fault == 'role': row['split'] = 'train'
    if fault == 'path': row['image_path'] = '../escape.png'
    if fault == 'cohort': doc['source_cohort_sha256'] = 'b'*64
    if fault == 'label': row['label_id'] = 'unapproved'
    if fault == 'overlap': row['group_id'] = source_items[0]['group_id']
    if fault == 'hash': row['image_sha256'] = 'bad'
    save(target, doc)
    with pytest.raises(ValueError): mod().admit_campaign(source, target, synthetic=True)


def test_base_evaluator_accepts_explicit_fixed_fold_seed(tmp_path, monkeypatch):
    from experiments.leaf_reference.cross_source_evaluate import evaluate_cross_source
    source, study, _ = fixture(tmp_path, monkeypatch, image_mode='missing_root')
    for path in study.rglob('receipt.json'):
        receipt = json.loads(path.read_text())
        receipt['config']['fold_seed'] = 20260926
        save(path, receipt)
    assert evaluate_cross_source(source, study, tmp_path/'out', synthetic=True)['complete']


@pytest.mark.parametrize('fault', ['digest', 'extra', 'boolean', 'row', 'real', 'source_overlap'])
def test_constructed_bundle_is_not_trusted(tmp_path, monkeypatch, fault):
    source, target, _, _, _ = authority(tmp_path, monkeypatch)
    bundle = mod().admit_campaign(source, target, synthetic=True)
    assert mod().validate_campaign_bundle(bundle) == bundle
    if fault == 'digest': bundle['target_items_sha256'] = 'c'*64
    if fault == 'extra': bundle['admitted'] = True
    if fault == 'boolean': bundle['synthetic'] = 1
    if fault == 'row': bundle['items'][0]['image_path'] = '../unsafe'
    if fault == 'real': bundle['synthetic'] = False
    if fault == 'source_overlap': bundle['source_items'][0]['image_id'] = bundle['items'][0]['image_id']
    with pytest.raises(ValueError): mod().validate_campaign_bundle(bundle)


@pytest.mark.parametrize('seed', [20260927, 20260928])
def test_repeated_final_fit_explicit_seed(tmp_path, monkeypatch, seed):
    from experiments.leaf_reference.cross_source_evaluate import _fit
    from experiments.leaf_reference.challenger_train import make_folds
    source, study, rows = fixture(tmp_path, monkeypatch, image_mode='missing_root')
    root = study/'cross_source/final'
    receipt = json.loads((root/'receipt.json').read_text())
    receipt['config'].update(seed=seed, fold_seed=20260926)
    receipt['model_seed'] = seed+3
    save(root/'receipt.json', receipt)
    predictions, binding = _fit(root, 'cross_source', None, rows,
        make_folds(rows, seed=20260926), sha(source.read_bytes()), True, seed=seed)
    assert len(predictions) == 12
    assert binding['config']['seed'] == seed
    with pytest.raises(ValueError):
        _fit(root, 'cross_source', 0, rows, make_folds(rows, seed=20260926),
             sha(source.read_bytes()), True, seed=seed)


def campaign(tmp_path, monkeypatch):
    from experiments.leaf_reference import cross_source_runtime
    from experiments.leaf_reference.cross_source_train import code_hashes
    source, target, study, _, rows = authority(tmp_path, monkeypatch)
    bundle = mod().admit_campaign(source, target, synthetic=True)
    for path in study.rglob('receipt.json'):
        receipt=json.loads(path.read_text())
        receipt['code_sha256s']=code_hashes()
        receipt['config']['fold_seed']=20260926
        save(path,receipt)
    (study/'predictions').mkdir()
    for seed in (20260926,20260927,20260928):
        for arm in ('frozen','finetune','supcon','cross_source'):
            root = study/arm/'final'
            if seed != 20260926:
                repeated = study/f'repeats/seed-{seed}'/arm/'final'
                shutil.copytree(root, repeated)
                root = repeated
            fit = json.loads((root/'receipt.json').read_text())
            fit['config'].update(seed=seed,fold_seed=20260926)
            fit['model_seed'] = seed+3
            save(root/'receipt.json',fit)
            output = study/f'predictions/{arm}.seed-{seed}.jsonl'
            predictions=[]
            for row in bundle['items']:
                index=LABELS.index(row['label_id'])
                if arm=='cross_source' and row['dataset_id']=='plantcity' and index<seed-20260926:
                    index=(index+1)%3
                p=[.1]*3;p[index]=.8
                predictions.append(dict(schema_version=1,method_id='leaf_cross_source_runtime_prediction_v1',
                    synthetic=True,arm=arm,seed=seed,checkpoint_sha256=fit['selected_checkpoint_sha256'],
                    labels=LABELS,**{k:row[k] for k in ('image_id','dataset_id','group_id','image_sha256','label_id','split')},
                    probabilities=p,predicted_label=LABELS[index]))
            output.write_text(''.join(json.dumps(row)+'\n' for row in predictions))
            receipt={k:v for k,v in bundle.items() if k not in ('items','source_items')}
            receipt.update(schema_version=1,method_id='leaf_cross_source_runtime_prediction_v1',complete=True,arm=arm,seed=seed,
                checkpoint_sha256=fit['selected_checkpoint_sha256'],output_sha256=sha(output.read_bytes()),
                config=fit['config'],code_sha256s=cross_source_runtime.code_hashes(),images=len(predictions),elapsed_seconds=1.)
            save(output.with_suffix('.jsonl.receipt.json'),receipt)
    # Real native metadata verifier, inert checkpoint bytes: no torch load or fit.
    return source,target,study


def test_complete_campaign_dataset_seed_sd_and_paired_metrics(tmp_path,monkeypatch):
    source,target,study=campaign(tmp_path,monkeypatch)
    report=mod().evaluate_campaign(source,target,study,tmp_path/'evaluation',synthetic=True)
    assert report['complete'] is True
    assert report['population_count']==9
    assert set(report['datasets'])=={'plantseg','plantcity','imtiaz'}
    result=report['datasets']['plantcity']['conditions']['cross_source']
    assert result['accuracy_mean']==pytest.approx(2/3)
    assert result['accuracy_sample_sd']==pytest.approx(1/3)
    assert result['seeds']['20260928']['paired_vs_finetune']['harmed']==2
    assert result['seeds']['20260928']['paired_vs_supcon']['harmed']==2
    assert 'pooled' not in report
    assert report['references']['status']=='not_supplied'
    binding=json.loads((tmp_path/'evaluation/binding.json').read_text())
    assert binding['complete'] is True
    for name,digest in binding['outputs'].items():
        assert digest==sha((tmp_path/'evaluation'/name).read_bytes())


@pytest.mark.parametrize('fault',['missing','duplicate','truth','seed','checkpoint','recipe','rows_digest','missing_repeat'])
def test_campaign_tamper_refuses_before_publication(tmp_path,monkeypatch,fault):
    source,target,study=campaign(tmp_path,monkeypatch)
    output=study/'predictions/cross_source.seed-20260928.jsonl'
    path=output.with_suffix('.jsonl.receipt.json')
    receipt=json.loads(path.read_text());rows=[json.loads(line) for line in output.read_text().splitlines()]
    if fault=='missing':rows.pop()
    if fault=='duplicate':rows.append(copy.deepcopy(rows[0]))
    if fault=='truth':rows[0]['label_id']=LABELS[(LABELS.index(rows[0]['label_id'])+1)%3]
    if fault=='seed':rows[0]['seed']=20260927
    if fault=='checkpoint':receipt['checkpoint_sha256']='a'*64
    if fault=='recipe':receipt['config']['temperature']=.2
    if fault in ('missing','duplicate','truth','seed'):
        output.write_text(''.join(json.dumps(row)+'\n' for row in rows))
        receipt['output_sha256']=sha(output.read_bytes())
    if fault=='rows_digest':receipt['output_sha256']='b'*64
    save(path,receipt)
    if fault=='missing_repeat':(study/'repeats/seed-20260927/frozen/final/receipt.json').unlink()
    with pytest.raises((ValueError,OSError)):
        mod().evaluate_campaign(source,target,study,tmp_path/'refused',synthetic=True)
    assert not (tmp_path/'refused').exists()


def test_complete_metadata_evaluation_imports_no_models_or_network():
    script='''
import builtins,socket,sys,tempfile
from pathlib import Path
original=builtins.__import__
def guard(name,*args,**kwargs):
    if name.split('.')[0] in {'torch','torchvision','transformers','peft','open_clip'}:
        raise AssertionError('optional model import: '+name)
    return original(name,*args,**kwargs)
builtins.__import__=guard
socket.socket=lambda *args,**kwargs: (_ for _ in ()).throw(AssertionError('socket'))
sys.path.insert(0,'tests/leaf_reference')
from test_cross_source_campaign_evaluate import campaign,mod
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory).resolve()
    source,target,study=campaign(root,None)
    assert mod().evaluate_campaign(source,target,study,root/'evaluation',synthetic=True)['complete']
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
