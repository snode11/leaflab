import importlib
import json
import shutil

from .cross_source_evaluate import LABELS, fixture, save, sha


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
