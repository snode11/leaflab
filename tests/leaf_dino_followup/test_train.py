"""Generated tiny CPU fixtures only; no pretrained weights or scientific runs."""
import copy
import importlib
import importlib.util
import io
import json
from pathlib import Path
import pytest
import torch


def api():
    try:return importlib.import_module('experiments.leaf_dino_followup.train')
    except ModuleNotFoundError:pytest.fail('new followup trainer absent')


def job_for(stage,base,arm,fold=None):
    from experiments.leaf_dino_followup.protocol import jobs
    return next(j for j in jobs() if j['stage']==stage and j['base_seed']==base
                and j['arm']==arm and j['fold']==fold)


def setup(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('tiny_followup',Path(__file__).parents[1]/'leaf_adaptation/adaptation_fixtures.py')
    tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)
    authority,admission,images=tiny.generated_authority(tmp_path)
    admission.write_text(json.dumps(dict(synthetic_fixture=True,source_root='/generated/source',weights_path='/generated/weights')))
    from experiments.leaf_refinement import assets
    monkeypatch.setattr(assets,'load_encoder',lambda _: (tiny.encoder(),{'synthetic_fixture':True}))
    return authority,admission,images


def test_cache_bound_covers_580_but_remains_finite():
    mod=api()
    assert 512*2**20 < mod.pixel_cache_bytes(580) <= 768*2**20
    with pytest.raises(ValueError):mod.pixel_cache_bytes(1000)


def test_full_source_schedule_is_49_steps_for_all_50_epochs(tmp_path,monkeypatch):
    mod=api();a,_,_=setup(tmp_path,monkeypatch)
    from experiments.leaf_refinement.assets import digest
    rows=[]
    for i in range(580):
        row=dict(a['records'][i%18]);uid=f'generated-{i:04d}'
        row.update(image_id=uid,group_id=uid,image_sha256=digest(uid),image_path=uid+'.png')
        rows.append(row)
    a['records']=rows;a['fold_map_sha256']=digest({r['image_id']:r['fold'] for r in rows})
    fit,held,batches=mod.partitions(a,job_for('final',20260926,'B'))
    assert len(fit)==580 and not held and len(batches)==50
    assert all(len(epoch)==49 and all(len(batch)==12 for batch in epoch) for epoch in batches)


@pytest.mark.parametrize('stage',['fold','final'])
def test_fixed_terminal_paired_fit_and_portable_load(tmp_path,monkeypatch,stage):
    mod=api();authority,admission,images=setup(tmp_path,monkeypatch);receipts=[];reads=[]
    original=mod.read_image
    def capture(row,root):reads.append((row['fold'],torch.is_grad_enabled()));return original(row,root)
    monkeypatch.setattr(mod,'read_image',capture)
    base=20261026
    for arm in ('B','R'):
        job=job_for(stage,base,arm,0 if stage=='fold' else None)
        receipt=mod.fit_job(authority,admission,images,tmp_path/arm,job=job,max_seconds=60)
        receipts.append(receipt)
        assert receipt['actual_seed']==base and len(receipt['training_losses'])==50
        assert len(receipt['fit_image_ids'])==(12 if stage=='fold' else 18)
        assert len(receipt['held_image_ids'])==(6 if stage=='fold' else 0)
        assert (tmp_path/arm/'held_predictions.jsonl').exists()==(stage=='fold')
        local=tmp_path/f'{arm}-local-admission.json';record=json.loads(admission.read_text())
        record.update(source_root='/relocated/source',weights_path='/relocated/weights');local.write_text(json.dumps(record))
        model,restored=mod.load_adapted(local,tmp_path/arm)
        assert restored==receipt and not model.training
        assert model.anchor_sha256==receipt['anchor_sha256']
    for key in ('initialization_sha256','anchor_sha256','frozen_prefix_sha256','batch_schedule_sha256'):
        assert receipts[0][key]==receipts[1][key]
    if stage=='fold':assert all(f!=0 for f,grad in reads if grad)
    else:assert all(grad for _,grad in reads)  # No final held/comparison inference.


@pytest.mark.parametrize('bad',['existing','time','device','seed','fold'])
def test_invalid_job_refuses_before_fit(tmp_path,monkeypatch,bad):
    mod=api();authority,admission,images=setup(tmp_path,monkeypatch)
    job=job_for('fold',20261026,'B',0);out=tmp_path/'out'
    if bad=='existing':out.mkdir()
    if bad=='seed':job['base_seed']=20260927
    if bad=='fold':job['fold']=False
    with pytest.raises((ValueError,TimeoutError)):
        mod.fit_job(authority,admission,images,out,job=job,max_seconds=0 if bad=='time' else 60,
                    device='unknown' if bad=='device' else 'cpu')
    assert not (out/'receipt.json').exists()


def test_rebound_artifact_still_refuses_recipe_or_frozen_tamper(tmp_path,monkeypatch):
    mod=api();authority,admission,images=setup(tmp_path,monkeypatch);out=tmp_path/'fit'
    mod.fit_job(authority,admission,images,out,job=job_for('final',20260926,'R'),max_seconds=60)
    import hashlib
    original=(out/'adapted.pt').read_bytes();receipt=json.loads((out/'receipt.json').read_text())
    for bad in ('recipe','frozen','anchor','extra','admission'):
        payload=torch.load(io.BytesIO(original),weights_only=True)
        altered=copy.deepcopy(receipt)
        if bad=='recipe':payload['metadata']['recipe']['epochs']=1;altered['recipe']['epochs']=1
        if bad=='frozen':payload['state_dict']['encoder.cls_token'].add_(1)
        if bad=='anchor':payload['metadata']['anchor_sha256']='0'*64;altered['anchor_sha256']='0'*64
        if bad=='extra':payload['state_dict']['foreign']=torch.ones(1)
        if bad=='admission':payload['metadata']['admission_sha256']='0'*64;altered['admission_sha256']='0'*64
        stream=io.BytesIO();torch.save(payload,stream);raw=stream.getvalue()
        (out/'adapted.pt').write_bytes(raw);altered['outputs']['adapted.pt']=hashlib.sha256(raw).hexdigest();altered['adapted_bytes']=len(raw)
        (out/'receipt.json').write_text(json.dumps(altered))
        with pytest.raises(ValueError):mod.load_adapted(admission,out)


def comparison_fixture(images):
    from PIL import Image
    import hashlib
    rows=[]
    for source,split in [('plantseg','test'),('plantcity','external'),('imtiaz','external')]:
        for i,label in enumerate(('early_blight','late_blight','leaf_mold')):
            key=f'target-{source}-{label}';path=images/(key+'.png')
            Image.new('RGB',(21+len(rows),20),(100+i,120,130)).save(path)
            rows.append(dict(image_id=key,dataset_id=source,label_id=label,group_id=key,split=split,
                image_path=path.name,image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),eligibility='leaf'))
    return dict(schema_version=1,synthetic=True,labels=['early_blight','late_blight','leaf_mold'],items=rows,
        source_cohort_sha256='a'*64,input_kind='whole_image',workflow='automatic_leaf_whole_image_v1')


def test_prediction_requires_seal_before_model_or_pixel_access(tmp_path,monkeypatch):
    mod=api();a,admission,images=setup(tmp_path,monkeypatch);comparison=comparison_fixture(images)
    assert callable(getattr(mod,'predict_job',None)), 'sealed comparison prediction absent'
    calls=[]
    def refused(*a,**k):raise ValueError('unsealed final states')
    monkeypatch.setattr(mod,'_authenticate_seal',refused)
    monkeypatch.setattr(mod,'load_adapted',lambda *a:calls.append('model'))
    monkeypatch.setattr(mod,'read_image',lambda *a:calls.append('pixels'))
    with pytest.raises(ValueError,match='unsealed'):
        mod.predict_job(a,comparison,admission,images,tmp_path/'jobs'/'final-20260926-R',tmp_path/'prediction',
            job=job_for('predict',20260926,'R'),max_seconds=60,device='cpu',
            final_seal_path=tmp_path/'final_seal.json',final_root=tmp_path/'jobs')
    assert not calls and not (tmp_path/'prediction').exists()


def test_held_stream_requires_exact_integer_seed_types(tmp_path,monkeypatch):
    import hashlib
    mod=api();a,admission,images=setup(tmp_path,monkeypatch);out=tmp_path/'fit'
    receipt=mod.fit_job(a,admission,images,out,job=job_for('fold',20261026,'B',0),max_seconds=60)
    rows=[json.loads(line) for line in (out/'held_predictions.jsonl').read_text().splitlines()]
    rows[0]['actual_seed']=float(rows[0]['actual_seed'])
    raw=b''.join(json.dumps(row).encode()+b'\n' for row in rows)
    (out/'held_predictions.jsonl').write_bytes(raw);receipt['outputs']['held_predictions.jsonl']=hashlib.sha256(raw).hexdigest()
    (out/'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError):mod.load_adapted(admission,out)


def test_sealed_prediction_exact_comparison_rows_and_loaded_identity(tmp_path,monkeypatch):
    mod=api();a,admission,images=setup(tmp_path,monkeypatch);comparison=comparison_fixture(images)
    assert callable(getattr(mod,'predict_job',None)), 'sealed comparison prediction absent'
    import hashlib
    final_root=tmp_path/'jobs';fit=final_root/'final-20260926-R'
    receipt=mod.fit_job(a,admission,images,fit,job=job_for('final',20260926,'R'),max_seconds=60)
    seal=dict(finals={fit.name:dict(receipt_sha256=hashlib.sha256((fit/'receipt.json').read_bytes()).hexdigest(),outputs=receipt['outputs'])})
    events=[];original=mod.read_image
    def authenticate(*a,**k):events.append('seal');return seal
    def read(row,root):events.append(row['image_id']);return original(row,root)
    monkeypatch.setattr(mod,'_authenticate_seal',authenticate);monkeypatch.setattr(mod,'read_image',read)
    out=tmp_path/'prediction'
    result=mod.predict_job(a,comparison,admission,images,fit,out,job=job_for('predict',20260926,'R'),
        max_seconds=60,device='cpu',final_seal_path=tmp_path/'final_seal.json',final_root=final_root)
    rows=[json.loads(line) for line in (out/'predictions.jsonl').read_text().splitlines()]
    assert events[0]=='seal' and len(rows)==9 and all(r['fold'] is None for r in rows)
    assert result['checkpoint_sha256']==receipt['outputs']['adapted.pt']
    assert {r['image_id'] for r in rows}=={r['image_id'] for r in comparison['items']}
