import hashlib
import json

ARMS=('frozen','finetune','supcon','cross_source')
LABELS=['early_blight','late_blight','leaf_mold']


def sha(raw):return hashlib.sha256(raw).hexdigest()


def digest(value):return sha(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode())


def save(path,value):path.write_text(json.dumps(value,sort_keys=True,allow_nan=False)+'\n')


def items_digest(items):return digest(sorted(items,key=lambda r:r['image_id']))


def fixture(tmp_path,monkeypatch,*,image_mode='present'):
    from .challenger_train import items as make_items
    from experiments.leaf_reference.challenger_train import make_folds
    items=sorted(make_items(),key=lambda r:r['image_id'])
    if image_mode=='present':
        for item in items:(tmp_path/item['image_path']).write_bytes(b'not decoded')
    original_root=tmp_path/'historical-host-missing' if image_mode=='missing_root' else tmp_path
    source=tmp_path/'source.json';save(source,dict(schema_version=1,items=items,labels=LABELS,synthetic=True,
        workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',image_root=str(original_root),
        source_cohort='generated',source_cohort_sha256='a'*64))
    folds=make_folds(items,seed=20260926);study=tmp_path/'study';study.mkdir()
    config=dict(epochs=1,image_size=64,batch_size=12,seed=20260926,head_lr=.001,encoder_lr=.0001,
        weight_decay=.0001,temperature=.1,contrastive_coefficient=.1,threads=2,device='cpu')
    for arm in ARMS:
        for fold in (0,1,2,None):
            root=study/arm/(f'fold-{fold}' if fold is not None else 'final');root.mkdir(parents=True)
            held=[r for r in items if (r['split']=='validation' if fold is None else r['split']=='train' and folds[r['image_id']]==fold)]
            fit=[r for r in items if r['split']=='train' and (fold is None or folds[r['image_id']]!=fold)]
            rows=[]
            for r in held:
                p=[.1]*3;p[LABELS.index(r['label_id'])]=.8
                rows.append(dict(schema_version=1,method_id='leaf_cross_source_prediction_v1',synthetic=True,
                    arm=arm,fold=fold,labels=LABELS,**{k:r[k] for k in ('image_id','dataset_id','group_id','image_sha256','label_id','split')},
                    probabilities=p,predicted_label=r['label_id']))
            (root/'held_predictions.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
            (root/'selected.pt').write_bytes(f'generated-{arm}-{fold}'.encode());save(root/'history.json',[])
            receipt=dict(schema_version=1,method_id='leaf_cross_source_fit_v1',complete=True,synthetic=True,
                arm=arm,fold=fold,source_manifest_sha256=sha(source.read_bytes()),source_items_sha256=items_digest(items),
                fit_items_sha256=items_digest(fit),held_items_sha256=items_digest(held),
                fold_assignments_sha256=sha((json.dumps(folds,sort_keys=True,indent=2)+'\n').encode()),
                encoder_sha256=None,labels=LABELS,config=config,code_sha256s={'fixture.py':'d'*64},
                fit_image_ids=[r['image_id'] for r in fit],held_image_ids=[r['image_id'] for r in held],
                parameter_count=10,total_parameters=20,
                model_seed=20260926+(3 if fold is None else fold),batch_schedule_sha256=digest({'fold':fold}),
                selected_checkpoint_sha256=sha((root/'selected.pt').read_bytes()),
                outputs={p.name:sha(p.read_bytes()) for p in root.iterdir()})
            save(root/'receipt.json',receipt)
    return source,study,items
