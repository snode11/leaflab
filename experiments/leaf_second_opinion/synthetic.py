"""Generated numbers/metadata only. No source pixels, model calls or real outcomes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .contracts import (LABELS, PARSER, TIMING_FIELDS, AttemptRecord, LoadRecord,
                        CollectionResult, canonical_bytes, sha, historical_profile)
from .admission import admit_metadata, expected_keys


def _hash(text):
    return sha(text.encode())


def generated_collection():
    items, fold_ids = [], []
    # 44+42+42 paired groups reduce 580 images to exactly 452 groups.
    for fold,(n,paired) in enumerate(zip((197,193,190),(44,42,42),strict=True)):
        ids = []
        for j in range(n):
            image_id = f'synthetic-f{fold}-{j:03}'
            group = j//2 if j < 2*paired else j-paired
            items.append(dict(image_id=image_id,dataset_id='plantvillage' if group%2 else 'plantseg',
                              group_id=f'synthetic-g{fold}-{group}',label_id=LABELS[j%3],
                              image_sha256=_hash(image_id),image_path=image_id+'.jpg',split='train',eligibility='leaf'))
            ids.append(image_id)
        fold_ids.append(ids)
    for j in range(138):
        image_id = f'synthetic-validation-{j}'
        items.append(dict(image_id=image_id,dataset_id='plantseg',group_id=image_id,
                          label_id=LABELS[j%3],image_sha256=_hash(image_id),image_path=image_id+'.jpg',
                          split='validation',eligibility='leaf'))
    source = dict(schema_version=1,synthetic=True,labels=list(LABELS),workflow='automatic_leaf_whole_image_v1',
                  input_kind='whole_image',items=items)
    with TemporaryDirectory(prefix='second-opinion-generated-') as directory:
        root = Path(directory).resolve()
        source_path = root/'source.json'; source_path.write_bytes(canonical_bytes(source))
        paths = []
        for model in ('compact','dino'):
            for fold in range(3):
                path = root/f'{model}-{fold}.json'
                receipt = dict(schema_version=1,synthetic=True,model=model,fold=fold,seed=20260926+fold,
                    labels=list(LABELS),complete=True,checkpoint_sha256=_hash(f'{model}-{fold}'),
                    producer_sha256s={'generated':_hash('generated-v1')},held_image_ids=fold_ids[fold],
                    fit_image_ids=[i for f in range(3) if f != fold for i in fold_ids[f]])
                path.write_bytes(canonical_bytes(receipt)); paths.append(path)
        admission = admit_metadata(source_path,tuple(paths[:3]),tuple(paths[3:]),historical_profile(),synthetic=True)
    run_id = _hash('generated-collection-v1')
    states = {(s.model,s.fold):s for s in admission.fold_states}
    items = {i.image_id:i for i in admission.source_items}
    loads, attempts, load_map = [], [], {}
    for key in expected_keys(admission,purpose='production')+expected_keys(admission,purpose='cold'):
        session = (key.purpose,key.model, key.image_id if key.purpose == 'cold' else
                   None if key.model == 'qwen' else key.fold)
        checkpoint = None if key.model == 'qwen' else states[key.model,key.fold].checkpoint_sha256
        if session not in load_map:
            load_id = _hash(str(session))
            load_map[session] = load_id
            loads.append(LoadRecord(1,run_id,load_id,key.purpose,key.model,None if key.model == 'qwen' else key.fold,
                admission.profile_sha256,checkpoint,len(loads),'loaded',None,.01,.001,True))
        item = items[key.image_id]
        j = int(key.image_id.rsplit('-',1)[1])
        truth_index = LABELS.index(item.label_id)
        predicted = (truth_index+(j%2))%3 if key.model != 'qwen' else (truth_index+(j%4 == 0))%3
        if key.view in ('darker','mild_blur') and j%5 == 0:
            predicted = (predicted+1)%3
        probabilities = tuple(.8 if n == predicted else .1 for n in range(3))
        parameters = {'factor':.85} if key.view == 'darker' else {'factor':1.15} if key.view == 'brighter' else {'radius':448/384} if key.view == 'mild_blur' else {}
        view = dict(view_id=key.view,original_sha256=item.image_sha256,
                    encoded_sha256=item.image_sha256 if key.view == 'original' else _hash(item.image_id+key.view),
                    rgb_sha256=_hash(item.image_id+('rgb' if key.view in ('original','encoding_control') else key.view)),
                    width=448,height=448,parameters=parameters,pillow_version='generated-no-pixels')
        attempt_id = _hash(str(key))
        attempts.append(AttemptRecord(1,run_id,admission.admission_sha256,True,key,attempt_id,
            _hash('reservation'+attempt_id),load_map[session],item.dataset_id,item.group_id,item.label_id,LABELS,
            item.image_sha256,view,checkpoint,admission.profile_sha256,'valid',None,
            None if key.model == 'qwen' else probabilities,LABELS[predicted],
            LABELS[predicted] if key.model == 'qwen' else None,PARSER if key.model == 'qwen' else None,
            {name:None if name == 'write' else .001 for name in TIMING_FIELDS},True))
    return admission,CollectionResult('complete',tuple(attempts),tuple(loads),admission.bindings,1.,())
