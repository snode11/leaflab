"""Generated final-campaign metadata only; no real model, image or cache access."""
import hashlib
import importlib
import json
from pathlib import Path

import pytest


def api():
    try: return importlib.import_module('experiments.leaf_refinement.deployment')
    except ModuleNotFoundError as exc: pytest.fail(f'deployment contract missing: {exc}')


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, separators=(',',':')))
    return sha(path)


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def setup(tmp_path, monkeypatch, outcome='M'):
    mod = api()
    from experiments.leaf_refinement import assets, cache, runtime, train, readiness
    from experiments.leaf_refinement.evaluate import identity_digest
    from experiments.leaf_refinement.campaign import planned_work
    rows = []
    for i in range(580):
        label = runtime.LABELS[i%3]; source = ('plantseg','plantvillage')[(i//3)%2]
        rows.append(dict(image_id=f'image-{i:04}',group_id=f'group-{i:04}',dataset_id=source,
            label_id=label,image_sha256=hashlib.sha256(str(i).encode()).hexdigest(),
            image_path=f'{i}.png',split='train',eligibility='leaf'))
    source = tmp_path/'source.json'
    save(source,dict(schema_version=1,synthetic=False,labels=list(runtime.LABELS),
        items=rows+[dict(rows[0],image_id=f'validation-{i}',split='validation') for i in range(138)]))
    monkeypatch.setattr(mod,'SOURCE_MANIFEST_SHA256',sha(source),raising=False)
    encoder = {'weights_sha256':assets.ENCODER_SHA256}
    admission = tmp_path/'admission.json'; save(admission,{'fixture':'not a real admission'})
    root = tmp_path/'campaign'; root.mkdir()
    campaign = dict(schema_version=1,identity=dict(schema_version=1,synthetic=False,
        source_sha256=sha(source),encoder_sha256=assets.ENCODER_SHA256),budget={})
    save(root/'campaign.json',campaign); cid=identity_digest(campaign)
    authority = dict(schema_version=1,synthetic=False,source_manifest_sha256=sha(source),
        records=[dict(r,fold=i%3) for i,r in enumerate(rows)])
    provenance = dict(authority=authority)
    artifacts = {'provenance.json':save(root/'provenance.json',provenance)}
    receipts = {}
    def job(name, phase, result, **fields):
        context = dict(campaign_id=cid)
        if phase=='decision': context['source_receipts_sha256']=identity_digest(receipts)
        if phase=='final_fit': context['source_decision_sha256']=receipts['decision']
        if phase=='target_predict': context['final_seal_sha256']=sha(root/'final_seal.json')
        bound=dict(job=dict(id=name,phase=phase,**fields),context=context)
        receipts[name]=save(root/'jobs'/name/'receipt.json',dict(binding=bound,result=result))
    for arm in ('P','A','M'):
        for fold in range(3):
            name=f'source-{arm}-{fold}'
            result=dict(schema_version=1,complete=True,outputs={'held.json':save(root/'jobs'/name/'held.json',{})})
            job(name,'source_fit',result,arm=arm,fold=fold,base_seed=20260926,actual_seed=20260926+fold,epochs=50)
    decision=dict(schema_version=1,complete=True,valid=True,synthetic=False,outcome=outcome,
        primary_seed=20260926,authority_sha256=identity_digest(authority),input_sha256='a'*64)
    decision.update(gates={key:dict(passed=True) for key in ('P_vs_I','M_vs_I','M_vs_P','M_vs_A')},
                    cpu_pass={'P':True,'A':True,'M':True})
    decision_sha=save(root/'jobs/decision/source_decision.json',decision)
    job('decision','decision',dict(decision,evaluation_input_sha256=decision['input_sha256'],
        input_sha256=identity_digest(receipts),outputs={'source_decision.json':decision_sha}))
    arms=('P',) if outcome=='P' else ('P','M')
    fits={}; finals={}
    for arm in arms:
        for seed in (20260926,20260927,20260928):
            name=f'final-{arm}-{seed}'; folder=root/'jobs'/name/'fit';folder.mkdir(parents=True)
            (folder/'head.pt').write_bytes(name.encode())
            receipt=dict(schema_version=1,arm=arm,fold=None,base_seed=seed,actual_seed=seed+3,
                epochs=50,engineering=False,encoder_identity=encoder,preprocess_identity=runtime.PREPROCESS_IDENTITY,
                labels=list(runtime.LABELS),head_sha256=sha(folder/'head.pt'))
            save(folder/'receipt.json',receipt);fits[str(folder)]=receipt
            job(name,'final_fit',dict(schema_version=1,complete=True,outputs={
                'fit/head.pt':sha(folder/'head.pt'),'fit/receipt.json':sha(folder/'receipt.json')}),
                arm=arm,fold=None,base_seed=seed,actual_seed=seed+3,epochs=50)
            finals[name]=receipts[name]
    save(root/'final_seal.json',dict(campaign_id=cid,source_decision_sha256=receipts['decision'],final_receipts=finals))
    for arm in arms:
        for seed in (20260926,20260927,20260928):
            name=f'target-{arm}-{seed}'
            result=dict(schema_version=1,complete=True,count=940,outputs={
                'prediction_identity.json':save(root/'jobs'/name/'prediction_identity.json',{})})
            job(name,'target_predict',result,arm=arm,base_seed=seed,expected_rows=940)
    save(root/'complete.json',dict(schema_version=1,complete=True,campaign_id=cid,outcome=outcome,
        workload=planned_work(outcome),receipts=receipts,artifacts=artifacts))
    calls={'loads':0,'cache':0,'predict':0}
    def load(_): calls['loads']+=1; return object(),encoder
    monkeypatch.setattr(assets,'load_encoder',load)
    monkeypatch.setattr(train,'load_head',lambda p,expected_identity=None:(object(),fits[str(p)]))
    class Cache:
        def __init__(self,root,identity): self.identity=identity
        def get(self,row):
            import torch
            calls['cache']+=1
            assert row['split']=='train'
            return torch.ones(384),torch.ones(400,384)
    monkeypatch.setattr(cache,'FeatureCache',Cache)
    class Predictor:
        def __init__(self,e,h,ei,hi,*,engineering_only):
            assert not engineering_only
            self.identity=dict(schema_version=1,method='leaf_spatial_moments_v1',encoder=ei,head=hi,
                               labels=list(runtime.LABELS),preprocess_sha256=identity_digest(runtime.PREPROCESS_IDENTITY))
        def describe(self): return dict(model_identity=self.identity,engineering_only=False)
        def predict(self,image,*,mode='automatic',focus_box=None):
            return dict(predicted_label='early_blight',scores=[1.,0.,0.])
        def reference_features(self,image):
            calls['reference_forward']=calls.get('reference_forward',0)+1
            return [1.]*768
    monkeypatch.setattr(runtime,'Predictor',Predictor)
    def image_call(predictor,bank,row,root,mode):
        def call():
            calls['predict']+=1
            result=predictor.predict(None,mode=mode,focus_box=None)
            if mode=='automatic':
                bank.query(predictor.reference_features(None),result['predicted_label'],
                           query_group=row['group_id'],query_sha256=row['image_sha256'])
            return result
        return call
    monkeypatch.setattr(mod,'_session_call',image_call)
    monkeypatch.setattr(readiness,'_measure',lambda call:.01)
    monkeypatch.setattr(readiness,'_peak_rss',lambda:10_000)
    images=tmp_path/'images';images.mkdir()
    return root,source,images,admission,tmp_path/'cache',tmp_path/'deployment',calls


@pytest.mark.parametrize('outcome,arms',[('P',{'P'}),('M',{'P','M'})])
def test_prepare_preserves_primary_heads_indexes580_and_trained_measurements(tmp_path,monkeypatch,outcome,arms):
    args=setup(tmp_path,monkeypatch,outcome)
    result=api().prepare_deployment(*args[:6])
    manifest=api().validate_deployment(result['manifest_path'],expected_sha256=result['manifest_sha256'])
    assert manifest['selected_arm']==outcome and set(manifest['heads'])==arms
    assert args[-1]['loads']==1 and args[-1]['cache']==580
    assert args[-1]['reference_forward']==36*len(arms)  # 12 automatic cases ×3 warmups
    assert len(list(args[5].iterdir()))==3  # index, final CPU receipt, manifest: no model copies
    index=json.loads(Path(manifest['reference_index']['path']).read_text())
    assert len(index['embeddings'])==580
    cpu=json.loads(Path(manifest['final_cpu']['path']).read_text())
    assert cpu['stage']=='trained-final' and cpu['reference_query_only'] is True
    assert set(cpu['graphs'])==arms and cpu['passed'] is True
    for value in manifest['heads'].values(): assert value['directory'].startswith(str(args[0]))


@pytest.mark.parametrize('mutation',['incomplete','synthetic','decision','seal','head','source','primary'])
def test_invalid_chain_refuses_before_model_or_output(tmp_path,monkeypatch,mutation):
    args=setup(tmp_path,monkeypatch)
    root,source=args[:2]
    if mutation=='source': source.write_text('{}')
    elif mutation=='head': (root/'jobs/final-P-20260926/fit/head.pt').write_bytes(b'changed')
    else:
        path={'incomplete':'complete.json','synthetic':'campaign.json','decision':'jobs/decision/source_decision.json',
              'seal':'final_seal.json','primary':'jobs/decision/source_decision.json'}[mutation]
        file=root/path; value=json.loads(file.read_text())
        if mutation=='incomplete': value['complete']=False
        if mutation=='synthetic': value['identity']['synthetic']=True
        if mutation=='decision': value['outcome']='no_go'
        if mutation=='seal': value['final_receipts']={}
        if mutation=='primary': value['primary_seed']=20260928
        save(file,value)
    with pytest.raises(ValueError): api().prepare_deployment(*args[:6])
    assert args[-1]['loads']==0 and not args[5].exists()


def test_failed_trained_benchmark_publishes_no_manifest(tmp_path,monkeypatch):
    args=setup(tmp_path,monkeypatch,'P')
    from experiments.leaf_refinement import readiness
    monkeypatch.setattr(readiness,'_measure',lambda call:6.)
    with pytest.raises(ValueError,match='CPU'): api().prepare_deployment(*args[:6])
    assert not (args[5]/'manifest.json').exists()


def test_outer_digest_and_recomputed_cpu_gate(tmp_path,monkeypatch):
    args=setup(tmp_path,monkeypatch,'P'); result=api().prepare_deployment(*args[:6])
    with pytest.raises(ValueError,match='digest'):
        api().validate_deployment(result['manifest_path'],expected_sha256='f'*64)
    path=Path(result['manifest_path']); manifest=json.loads(path.read_text())
    cpu_path=Path(manifest['final_cpu']['path']);cpu=json.loads(cpu_path.read_text())
    cpu['graphs']['P']['cases'][0]['latency_seconds']=[8.]*20
    manifest['final_cpu']['sha256']=save(cpu_path,cpu)
    save(path,manifest)
    with pytest.raises(ValueError,match='CPU'):
        api().validate_deployment(path,expected_sha256=sha(path))


def test_none_outer_digest_is_not_an_admission_bypass(tmp_path,monkeypatch):
    args=setup(tmp_path,monkeypatch,'P');result=api().prepare_deployment(*args[:6])
    with pytest.raises(ValueError,match='digest'):
        api().validate_deployment(result['manifest_path'],expected_sha256=None)


def test_failed_source_gate_refuses_even_with_consistent_updated_hashes(tmp_path,monkeypatch):
    args=setup(tmp_path,monkeypatch,'M');root=args[0]
    path=root/'jobs/decision/source_decision.json';decision=json.loads(path.read_text())
    decision['gates']['M_vs_A']['passed']=False
    decision_sha=save(path,decision)
    receipt_path=root/'jobs/decision/receipt.json';receipt=json.loads(receipt_path.read_text())
    receipt['result']['gates']=decision['gates'];receipt['result']['outputs']['source_decision.json']=decision_sha
    old=sha(receipt_path);new=save(receipt_path,receipt)
    # Rebind every downstream metadata reference to isolate semantic gate checks.
    for file in root.rglob('*.json'):
        if file==receipt_path: continue
        raw=file.read_text().replace(old,new);file.write_text(raw)
    complete=json.loads((root/'complete.json').read_text())
    for name in complete['receipts']:
        complete['receipts'][name]=sha(root/'jobs'/name/'receipt.json')
    seal=json.loads((root/'final_seal.json').read_text())
    seal['final_receipts']={k:v for k,v in complete['receipts'].items() if k.startswith('final-')}
    seal_sha=save(root/'final_seal.json',seal)
    for name in complete['receipts']:
        if name.startswith('target-'):
            file=root/'jobs'/name/'receipt.json';r=json.loads(file.read_text())
            r['binding']['context']['final_seal_sha256']=seal_sha
            complete['receipts'][name]=save(file,r)
    save(root/'complete.json',complete)
    with pytest.raises(ValueError,match='gate'): api().prepare_deployment(*args[:6])
    assert args[-1]['loads']==0


def test_cpu_validator_refuses_initialized_memory_retrieval_identity_and_missing_cases(tmp_path,monkeypatch):
    import copy
    args=setup(tmp_path,monkeypatch,'P'); result=api().prepare_deployment(*args[:6])
    path=Path(result['manifest_path']); manifest=json.loads(path.read_text())
    cpu_path=Path(manifest['final_cpu']['path']); original=json.loads(cpu_path.read_text())
    for mutation in ('initialized','memory','retrieval','identity','missing','scope','bank','producer'):
        cpu=copy.deepcopy(original)
        if mutation=='initialized': cpu['stage']='initialized_engineering'
        if mutation=='memory': cpu['peak_rss_bytes']=2*2**30+1
        if mutation=='retrieval': cpu['reference_cases'][0]['latency_seconds']=[.251]*20
        if mutation=='identity': cpu['graphs']['P']['model_identity']['head']['head_sha256']='c'*64
        if mutation=='missing': cpu['graphs']['P']['cases'].pop()
        if mutation=='scope': cpu['automatic_scope']='predict-only'
        if mutation=='bank': cpu['reference_index_sha256']='c'*64
        if mutation=='producer': cpu['product_producer_sha256']={'session.py':'c'*64}
        manifest['final_cpu']['sha256']=save(cpu_path,cpu); save(path,manifest)
        with pytest.raises(ValueError,match='CPU'):
            api().validate_deployment(path,expected_sha256=sha(path))


def test_final_timing_uses_real_session_preview_hash_and_retrieval_flow(tmp_path):
    import io
    from PIL import Image
    from experiments.leaf_refinement import runtime
    mod=api();buffer=io.BytesIO();Image.new('RGB',(40,48),'green').save(buffer,format='PNG')
    path=tmp_path/'case.png';path.write_bytes(buffer.getvalue())
    row=dict(image_path='case.png',image_sha256=sha(path),group_id='known',image_id='query')
    class Predictor:
        calls=[]
        def describe(self):
            return dict(schema_version=1,engineering_only=False,labels=list(runtime.LABELS),device='cpu',dtype='float32',
                model_identity=dict(schema_version=1,labels=list(runtime.LABELS)),preprocess_identity=runtime.PREPROCESS_IDENTITY)
        def predict(self,image,*,mode,focus_box):
            self.calls.append(mode)
            return dict(self.describe(),scores=[1.,0.,0.],predicted_label='early_blight',mode=mode,timing_ms=.01)
        def reference_features(self,image): self.calls.append('reference');return [1.]*768
    class Bank:
        identity={'fixture':True}
        def query(self,values,label,**kwargs):
            assert kwargs['query_group']=='known' and kwargs['query_sha256']==row['image_sha256']
            return [{'image_id':str(i)} for i in range(4)]
    predictor=Predictor()
    call=mod._session_call(predictor,Bank(),row,tmp_path,'automatic')
    result=call()
    assert result['status']=='complete' and len(result['model_input_pixel_sha256'])==64
    assert predictor.calls==['automatic','reference']
    focus=mod._session_call(predictor,Bank(),row,tmp_path,'focus')
    focus.prepare()
    before=list(predictor.calls);result=focus()
    assert predictor.calls==before+['focus']
    assert result['crop_bounds']==[10,12,30,36] and len(result['crop_pixel_sha256'])==64
