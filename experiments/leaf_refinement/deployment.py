"""Explicit final-trained deployment preparation; no implicit model or data work.

The outer manifest digest is supplied by the operator, not trusted from its own
contents. Preparation is a post-campaign action, never a source-screen launcher.
"""
import hashlib
import json
import math
from pathlib import Path
import time

from .assets import digest, json_bytes, local_path, read_bytes, valid_sha, write_new
from .campaign import file_sha256, planned_work
from .evaluate import LABELS, identity_digest, require
from . import readiness

SOURCE_MANIFEST_SHA256 = '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f'
PRIMARY_SEED = 20260926
EMBEDDING_RECIPE = 'normalized-cls-and-mean-patch-v1'
AUTOMATIC_SCOPE = 'Session.upload+predict_baseline:integrity-decode-previews-pixelhashes-predict-reference_features-bank.query'
FOCUS_SCOPE = 'Session.predict_focus:integrity-crop-pixelhashes-preview-predict;baseline-prepared-untimed'


def _product_hashes():
    """Bind latency evidence to the measured product, without importing models."""
    root = Path(__file__).resolve().parent.parent
    names = ('leaf_refinement/deployment.py', 'leaf_refinement/readiness.py',
             'leaf_refinement/runtime.py', 'leaf_refinement/model.py',
             'leaf_refinement/assets.py', 'leaf_interactive/session.py',
             'leaf_interactive/adapter.py', 'leaf_interactive/references.py')
    return {name: file_sha256(root / name) for name in names}


def _json(path, expected=None):
    raw = read_bytes(local_path(path), maximum=32*2**20)
    actual = hashlib.sha256(raw).hexdigest()
    require(expected is None or expected == actual, 'artifact digest mismatch')
    try: value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc: raise ValueError('invalid deployment JSON') from exc
    require(type(value) is dict, 'JSON object required')
    return value, actual


def _member(root, name):
    require(type(name) is str and name and '\\' not in name and not Path(name).is_absolute()
            and all(p not in ('', '.', '..') for p in name.split('/')), 'unsafe artifact member')
    return local_path(root/name)


def _authenticate(campaign_root, source_manifest):
    root = local_path(campaign_root)
    source, source_sha = _json(source_manifest, SOURCE_MANIFEST_SHA256)
    require(source.get('schema_version') == 1 and source.get('synthetic') is False
            and source.get('labels') == list(LABELS), 'real ordered source manifest required')
    items = source.get('items')
    require(type(items) is list and len(items) == 718, 'original source population required')
    training = [r for r in items if r.get('split') == 'train']
    require(len(training) == 580 and len({r['image_id'] for r in items}) == 718,
            'exact source identities required')
    readiness.select_examples(training)
    binding, binding_sha = _json(root/'campaign.json')
    complete, complete_sha = _json(root/'complete.json')
    campaign_id = identity_digest(binding)
    require(binding.get('identity',{}).get('synthetic') is False
            and binding['identity'].get('source_sha256') == source_sha
            and complete.get('schema_version') == 1 and complete.get('complete') is True
            and complete.get('campaign_id') == campaign_id and complete.get('outcome') in ('P','M'),
            'completed real promotable campaign required')
    outcome = complete['outcome']; arms = ('P',) if outcome == 'P' else ('P','M')
    require(complete.get('workload') == planned_work(outcome), 'campaign workload conflict')
    expected_jobs = {}
    for arm in ('P','A','M'):
        for fold in range(3):
            name=f'source-{arm}-{fold}'
            expected_jobs[name]=dict(id=name,phase='source_fit',arm=arm,fold=fold,
                base_seed=PRIMARY_SEED,actual_seed=PRIMARY_SEED+fold,epochs=50)
    expected_jobs['decision']=dict(id='decision',phase='decision')
    for arm in arms:
        for seed in (20260926,20260927,20260928):
            name=f'final-{arm}-{seed}'
            expected_jobs[name]=dict(id=name,phase='final_fit',arm=arm,fold=None,
                                     base_seed=seed,actual_seed=seed+3,epochs=50)
            name=f'target-{arm}-{seed}'
            expected_jobs[name]=dict(id=name,phase='target_predict',arm=arm,base_seed=seed,expected_rows=940)
    hashes = complete.get('receipts')
    require(type(hashes) is dict and set(hashes) == set(expected_jobs), 'complete finite receipt set required')
    receipts = {}
    for name, expected_job in expected_jobs.items():
        directory = root/'jobs'/name
        receipt, _ = _json(directory/'receipt.json', hashes[name])
        require(receipt.get('binding',{}).get('job') == expected_job
                and receipt['binding'].get('context',{}).get('campaign_id') == campaign_id,
                'job/campaign identity mismatch')
        result = receipt.get('result',{})
        require(result.get('schema_version') == 1 and result.get('complete') is True
                and type(result.get('outputs')) is dict and result['outputs'], 'completed job outputs required')
        for member, sha in result['outputs'].items():
            require(file_sha256(_member(directory,member)) == sha, 'job output integrity mismatch')
        receipts[name] = receipt
    artifacts = complete.get('artifacts')
    require(type(artifacts) is dict and 'provenance.json' in artifacts, 'campaign provenance required')
    for name, sha in artifacts.items():
        require(file_sha256(_member(root,name)) == sha, 'campaign artifact integrity mismatch')
    provenance, provenance_sha = _json(root/'provenance.json',artifacts['provenance.json'])
    authority = provenance.get('authority',{})
    require(authority.get('synthetic') is False and authority.get('source_manifest_sha256') == source_sha,
            'source authority differs')
    canonical_fields=('image_id','dataset_id','group_id','image_sha256','label_id','split')
    source_rows={r['image_id']:{k:r[k] for k in canonical_fields} for r in training}
    authority_rows=authority.get('records',[])
    require(len(authority_rows)==580 and
            {r['image_id']:{k:r[k] for k in canonical_fields} for r in authority_rows} == source_rows,
            'campaign/source training population differs')
    result = receipts['decision']['result']
    decision, decision_sha = _json(root/'jobs/decision/source_decision.json',
                                    result['outputs'].get('source_decision.json'))
    source_digest=identity_digest({k:v for k,v in hashes.items() if k.startswith('source-')})
    require(receipts['decision']['binding']['context'].get('source_receipts_sha256') == source_digest
            and result.get('input_sha256') == source_digest
            and result.get('evaluation_input_sha256') == decision.get('input_sha256')
            and all(result.get(k)==v for k,v in decision.items() if k!='input_sha256')
            and decision.get('complete') is True and decision.get('valid') is True
            and decision.get('synthetic') is False and decision.get('outcome') == outcome
            and decision.get('primary_seed') == PRIMARY_SEED
            and decision.get('authority_sha256') == identity_digest(authority), 'source decision binding conflict')
    required_gates=('P_vs_I',) if outcome=='P' else ('M_vs_I','M_vs_P','M_vs_A')
    require(decision.get('cpu_pass',{}).get(outcome) is True
            and all(decision.get('gates',{}).get(k,{}).get('passed') is True for k in required_gates),
            'selected source gate failed')
    seal, seal_sha = _json(root/'final_seal.json')
    final_hashes={k:v for k,v in hashes.items() if k.startswith('final-')}
    require(seal == dict(campaign_id=campaign_id,source_decision_sha256=hashes['decision'],
                         final_receipts=final_hashes), 'final seal conflict')
    heads = {}
    for name, receipt in receipts.items():
        context=receipt['binding']['context']; phase=receipt['binding']['job']['phase']
        if phase=='final_fit':
            require(context.get('source_decision_sha256')==hashes['decision'], 'final decision mismatch')
        if phase=='target_predict':
            require(context.get('final_seal_sha256')==seal_sha, 'target predates/differs from final seal')
    for arm in arms:
        directory=root/'jobs'/f'final-{arm}-{PRIMARY_SEED}'/'fit'
        outputs=receipts[f'final-{arm}-{PRIMARY_SEED}']['result']['outputs']
        require(set(('fit/head.pt','fit/receipt.json')) <= outputs.keys(), 'primary state absent')
        fit, fit_sha=_json(directory/'receipt.json',outputs['fit/receipt.json'])
        require(fit.get('arm')==arm and fit.get('fold') is None and fit.get('base_seed')==PRIMARY_SEED
                and fit.get('actual_seed')==PRIMARY_SEED+3 and fit.get('engineering') is False
                and fit.get('epochs')==50 and fit.get('labels')==list(LABELS)
                and fit.get('head_sha256')==outputs['fit/head.pt'], 'primary trained head identity conflict')
        heads[arm]=dict(directory=str(directory),head_sha256=outputs['fit/head.pt'],receipt_sha256=fit_sha)
    return dict(root=root,source_sha=source_sha,training=training,arms=arms,outcome=outcome,heads=heads,
        encoder_sha256=binding['identity'].get('encoder_sha256'),
        campaign=dict(root=str(root),campaign_sha256=binding_sha,complete_sha256=complete_sha,
            decision_sha256=decision_sha,final_seal_sha256=seal_sha,provenance_sha256=provenance_sha))


def _validate_cpu(cpu, heads, examples, source_sha, index_sha):
    require(cpu.get('schema_version')==1 and cpu.get('kind')=='leaf_refinement_final_cpu'
            and cpu.get('stage')=='trained-final' and cpu.get('complete') is True
            and cpu.get('device')=='cpu' and cpu.get('threads')==2 and cpu.get('precision')=='float32'
            and cpu.get('source_manifest_sha256')==source_sha and cpu.get('warmups')==3
            and cpu.get('repetitions')==20 and cpu.get('reference_query_only') is True
            and cpu.get('reference_index_sha256')==index_sha
            and cpu.get('product_producer_sha256')==_product_hashes()
            and cpu.get('automatic_scope')==AUTOMATIC_SCOPE and cpu.get('focus_scope')==FOCUS_SCOPE,
            'final CPU receipt is not trained acceptance')
    require(type(cpu.get('peak_rss_bytes')) is int and 0<cpu['peak_rss_bytes']<=2*2**30,
            'final CPU memory gate failed')
    expected={(r['image_id'],mode) for r in examples for mode in ('automatic','focus')}
    fields=('image_id','dataset_id','group_id','label_id','image_sha256')
    require(cpu.get('examples')==[{k:r[k] for k in fields} for r in examples], 'final CPU examples differ')
    require(set(cpu.get('graphs',{}))==set(heads), 'final CPU graph set differs')
    for arm, head in heads.items():
        graph=cpu['graphs'][arm]
        require(graph.get('model_identity')==head['model_identity'] and graph.get('engineering_only') is False,
                'final CPU trained model identity differs')
        cases=graph.get('cases',[])
        require(len(cases)==24 and {(c['image_id'],c['mode']) for c in cases}==expected,
                'final CPU case denominator differs')
        for case in cases:
            values=case.get('latency_seconds',[])
            require(len(values)==20, 'final CPU requires20 samples')
            p95=readiness.nearest_rank_p95(values)
            require(case.get('p95_seconds')==p95 and p95<=5., 'final CPU latency gate failed')
    queries=cpu.get('reference_cases',[])
    require(len(queries)==12 and {q['image_id'] for q in queries}=={r['image_id'] for r in examples},
            'final CPU reference denominator differs')
    for case in queries:
        values=case.get('latency_seconds',[])
        require(len(values)==20, 'final CPU reference samples differ')
        p95=readiness.nearest_rank_p95(values)
        require(case.get('p95_seconds')==p95 and p95<=.250, 'final CPU reference latency failed')
    require(cpu.get('passed') is True, 'final CPU did not pass')


def _session_call(predictor, bank, row, image_root, mode):
    """Time actual product work, including Session's preview/provenance costs."""
    import base64
    from ..leaf_interactive.adapter import ModelAdapter
    from ..leaf_interactive.session import Session
    require(mode in ('automatic','focus'),'known product mode required')
    adapter=ModelAdapter(predictor)
    path=_member(local_path(image_root),row['image_path'])
    def content():
        raw=read_bytes(path,maximum=8*2**20)
        require(hashlib.sha256(raw).hexdigest()==row['image_sha256'],'source engineering image changed')
        return raw
    def baseline():
        session=Session(adapter,bank)
        uploaded=session.upload(base64.b64encode(content()).decode('ascii'),known_group=row['group_id'])
        event=session.predict_baseline(uploaded['upload_id'])
        require(event.get('status')=='complete' and session.export_record()['reference_status']=='ready',
                'incomplete trained baseline workflow')
        return session,uploaded,event
    if mode=='automatic':
        def automatic(): return baseline()[2]
        return automatic
    state=[]
    def prepare():
        state[:]=baseline()  # Prior user upload/baseline, outside focus-action timing.
    def focus():
        require(len(state)==3,'focus baseline must be prepared')
        content()  # Reauthenticate fixed source bytes for each measurement.
        session,uploaded,event=state
        result=session.predict_focus(uploaded['upload_id'],event['event_id'],list(readiness.CENTRAL_FOCUS))
        require(result.get('status')=='complete','incomplete trained focus workflow')
        return result
    focus.prepare=prepare
    return focus


def _benchmark(predictors, bank, embeddings, training, image_root, source_sha, index_sha):
    examples=readiness.select_examples(training); graphs={}; queries=[]
    deadline=time.monotonic()+1800
    def measure(call):
        values=[]
        for repeat in range(23):
            require(time.monotonic()<deadline,'final CPU deadline exhausted')
            if hasattr(call,'prepare'): call.prepare()
            require(time.monotonic()<deadline,'final CPU deadline exhausted')
            if repeat<3: call()
            else: values.append(readiness._measure(call))
        return values
    for arm,predictor in predictors.items():
        description=predictor.describe()
        require(description.get('engineering_only') is False,'trained predictor required')
        cases=[]
        for row in examples:
            for mode in ('automatic','focus'):
                samples=measure(_session_call(predictor,bank,row,image_root,mode))
                cases.append(dict(image_id=row['image_id'],mode=mode,latency_seconds=samples,
                                  p95_seconds=readiness.nearest_rank_p95(samples)))
        graphs[arm]=dict(model_identity=description['model_identity'],engineering_only=False,cases=cases)
    for row in examples:
        def query():
            # Fixed cyclic requested class, no disease correctness interpretation.
            cards=bank.query(embeddings[row['image_id']],LABELS[examples.index(row)%3],
                             query_group=row['group_id'],query_sha256=row['image_sha256'])
            require(len(cards)==4,'incomplete reference workflow')
        samples=measure(query)
        queries.append(dict(image_id=row['image_id'],latency_seconds=samples,
                            p95_seconds=readiness.nearest_rank_p95(samples)))
    return dict(schema_version=1,kind='leaf_refinement_final_cpu',stage='trained-final',complete=True,
        device='cpu',threads=2,precision='float32',source_manifest_sha256=source_sha,
        warmups=3,repetitions=20,reference_query_only=True,peak_rss_bytes=readiness._peak_rss(),
        graphs=graphs,reference_cases=queries,passed=True,reference_index_sha256=index_sha,
        automatic_scope=AUTOMATIC_SCOPE,focus_scope=FOCUS_SCOPE,
        product_producer_sha256=_product_hashes(),
        examples=[{k:r[k] for k in ('image_id','dataset_id','group_id','label_id','image_sha256')} for r in examples],
        limitation='Final trained-state engineering latency only; no accuracy or human-assisted efficacy claim.')


def prepare_deployment(campaign_root,source_manifest,image_root,admission_path,cache_root,output_root):
    """Explicit post-campaign preparation. Never extracts features or fits heads."""
    chain=_authenticate(campaign_root,source_manifest)
    output=local_path(output_root); image_root=local_path(image_root); admission_path=local_path(admission_path)
    require(not output.exists() and image_root.is_dir(),'fresh output/existing image root required')
    admission_sha=file_sha256(admission_path)
    from . import assets, cache, train, runtime, model
    from ..leaf_interactive.references import load_reference_bank
    import torch
    previous_threads=torch.get_num_threads(); torch.set_num_threads(2)
    try:
        started=time.perf_counter(); encoder,identity=assets.load_encoder(admission_path)
        encoder_seconds=time.perf_counter()-started
        require(identity.get('weights_sha256')==chain['encoder_sha256'],'campaign encoder differs')
        features=cache.FeatureCache(cache_root,dict(schema_version=1,encoder_identity=identity,
                                                   preprocess_identity=runtime.PREPROCESS_IDENTITY))
        embeddings={}
        with torch.inference_mode():
            for row in sorted(chain['training'],key=lambda r:r['image_id']):
                cls,patches=features.get(row)
                embeddings[row['image_id']]=model.reference_features(cls[None],patches[None])[0].tolist()
        predictors={}; heads={}
        for arm, stored in chain['heads'].items():
            head,receipt=train.load_head(stored['directory'],expected_identity=dict(arm=arm,fold=None,
                base_seed=PRIMARY_SEED,engineering=False,encoder_identity=identity))
            require(receipt['encoder_identity']==identity,'loaded encoder/head mismatch')
            head_identity=dict(arm=arm,head_sha256=receipt['head_sha256'],receipt_sha256=digest(receipt),
                               base_seed=PRIMARY_SEED,status='trained-final')
            predictor=runtime.Predictor(encoder,head,identity,head_identity,engineering_only=False)
            predictors[arm]=predictor
            heads[arm]=dict(stored,model_identity=predictor.describe()['model_identity'])
        output.mkdir(parents=True,exist_ok=False)
        index=dict(schema_version=1,source_manifest_sha256=chain['source_sha'],encoder_identity=identity,
            preprocess_identity=runtime.PREPROCESS_IDENTITY,embedding_recipe=EMBEDDING_RECIPE,embeddings=embeddings)
        index_path=output/'reference_index.json'; write_new(index_path,json_bytes(index))
        index_sha=file_sha256(index_path)
        bank=load_reference_bank(source_manifest,index_path,source_sha256=chain['source_sha'],index_sha256=index_sha,
                                  encoder_identity=identity,preprocess_identity=runtime.PREPROCESS_IDENTITY)
        cpu=_benchmark(predictors,bank,embeddings,chain['training'],image_root,chain['source_sha'],index_sha)
        cpu['encoder_load_seconds']=encoder_seconds
        cpu_path=output/'final_cpu.json'
        try: _validate_cpu(cpu,heads,readiness.select_examples(chain['training']),chain['source_sha'],index_sha)
        except ValueError:
            cpu['passed']=False; write_new(cpu_path,json_bytes(cpu)); raise
        write_new(cpu_path,json_bytes(cpu))
        # Publication is the sole admission point: recheck upstream bytes after work.
        again=_authenticate(campaign_root,source_manifest)
        require(again==chain and file_sha256(admission_path)==admission_sha,'deployment inputs changed')
        manifest=dict(schema_version=1,kind='leaf_refinement_deployment',complete=True,passed=True,
            synthetic=False,stage='trained-final',labels=list(LABELS),selected_arm=chain['outcome'],
            primary_seed=PRIMARY_SEED,campaign=chain['campaign'],
            source_manifest=dict(path=str(local_path(source_manifest)),sha256=chain['source_sha']),
            image_root=str(image_root),admission=dict(path=str(admission_path),sha256=admission_sha,encoder_identity=identity),
            heads=heads,reference_index=dict(path=str(index_path),sha256=index_sha,embedding_recipe=EMBEDDING_RECIPE),
            final_cpu=dict(path=str(cpu_path),sha256=file_sha256(cpu_path)))
        path=output/'manifest.json'; write_new(path,json_bytes(manifest))
        return dict(manifest_path=str(path),manifest_sha256=file_sha256(path),selected_arm=chain['outcome'])
    finally:
        torch.set_num_threads(previous_threads)


def validate_deployment(manifest_path,*,expected_sha256):
    """Metadata-only chain authentication; returns the exact admitted document."""
    require(valid_sha(expected_sha256),'external manifest digest required')
    manifest,_=_json(manifest_path,expected_sha256)
    require(manifest.get('schema_version')==1 and manifest.get('kind')=='leaf_refinement_deployment'
            and manifest.get('complete') is True and manifest.get('passed') is True
            and manifest.get('synthetic') is False and manifest.get('stage')=='trained-final'
            and manifest.get('labels')==list(LABELS) and manifest.get('primary_seed')==PRIMARY_SEED,
            'trained deployment manifest required')
    chain=_authenticate(manifest['campaign']['root'],manifest['source_manifest']['path'])
    require(manifest['campaign']==chain['campaign'] and manifest['source_manifest']['sha256']==chain['source_sha']
            and manifest.get('selected_arm')==chain['outcome'] and set(manifest['heads'])==set(chain['arms']),
            'deployment campaign binding mismatch')
    require(file_sha256(local_path(manifest['admission']['path']))==manifest['admission']['sha256'],
            'encoder admission digest differs')
    require(manifest['admission']['encoder_identity'].get('weights_sha256')==chain['encoder_sha256'],
            'campaign encoder differs')
    local_path(manifest['image_root'])
    from .runtime import PREPROCESS_IDENTITY
    from ..leaf_interactive.references import load_reference_bank
    for arm,head in manifest['heads'].items():
        require(all(head.get(k)==v for k,v in chain['heads'][arm].items()),'primary head binding differs')
        fit,_=_json(Path(head['directory'])/'receipt.json',head['receipt_sha256'])
        identity=head['model_identity']
        require(identity.get('schema_version')==1 and identity.get('method')=='leaf_spatial_moments_v1'
                and identity.get('labels')==list(LABELS) and identity.get('preprocess_sha256')==digest(PREPROCESS_IDENTITY)
                and identity.get('encoder')==manifest['admission']['encoder_identity']
                and fit['encoder_identity']==identity['encoder']
                and identity.get('head')==dict(arm=arm,head_sha256=head['head_sha256'],receipt_sha256=digest(fit),
                    base_seed=PRIMARY_SEED,status='trained-final'), 'trained identity differs')
    bank=manifest['reference_index']
    require(bank.get('embedding_recipe')==EMBEDDING_RECIPE,'reference recipe differs')
    load_reference_bank(manifest['source_manifest']['path'],bank['path'],source_sha256=chain['source_sha'],
        index_sha256=bank['sha256'],encoder_identity=manifest['admission']['encoder_identity'],
        preprocess_identity=PREPROCESS_IDENTITY)
    cpu,_=_json(manifest['final_cpu']['path'],manifest['final_cpu']['sha256'])
    _validate_cpu(cpu,manifest['heads'],readiness.select_examples(chain['training']),chain['source_sha'],bank['sha256'])
    return manifest


def main(argv=None):
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('campaign-root','source-manifest','image-root','admission-path','cache-root','output-root'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args(argv)
    print(json.dumps(prepare_deployment(**vars(args)),sort_keys=True))


if __name__=='__main__':
    main()
