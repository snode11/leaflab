"""Generated source evidence only; no images or model imports."""
import copy
import importlib
from fractions import Fraction

import pytest


def api():
    return importlib.import_module('experiments.leaf_refinement.evaluate')


def fixture():
    records = []
    for fold in range(3):
        for source in ('plantvillage', 'plantseg'):
            for label in ('early_blight', 'late_blight', 'leaf_mold'):
                for group in range(4):
                    key = f'{fold}-{source}-{label}-{group}'
                    records.append(dict(image_id=key, dataset_id=source, label_id=label,
                                        group_id=key, image_sha256='a'*64, split='train', fold=fold))
    identities = {arm:dict(producer_sha256=char*64, model_recipe_sha256=char*64)
                  for arm,char in zip(('I','P','A','M'),'bcde')}
    for arm in ('P','A','M'):
        identities[arm]['runtime_identity']=dict(arm=arm,encoder_sha256='7'*64,preprocess_sha256='8'*64,engineering_only=True)
    authority = dict(schema_version=1, synthetic=True, labels=['early_blight','late_blight','leaf_mold'],
                     source_manifest_sha256='f'*64, fold_map_sha256='1'*64, records=records)
    streams = {}
    for arm in identities:
        rows = []
        for item in records:
            row = dict(item)
            correct = arm=='M' or (arm in ('P','A') and not item['image_id'].endswith('-0')) or (arm=='I' and item['image_id'].endswith(('-2','-3')))
            label = item['label_id'] if correct else authority['labels'][(authority['labels'].index(item['label_id'])+1)%3]
            row.update(labels=authority['labels'], probabilities=[float(x==label) for x in authority['labels']], predicted_label=label)
            rows.append(row)
        streams[arm] = dict(schema_version=1, synthetic=True, identity=identities[arm],
                            source_manifest_sha256='f'*64, fold_map_sha256='1'*64, rows=rows)
    examples=[{k:r[k] for k in ('image_id','group_id','dataset_id','label_id','image_sha256')}
              for r in records if r['fold']==0 and r['image_id'].endswith(('-0','-1'))]
    cpu=dict(schema_version=1,kind='leaf_refinement_cpu_feasibility',stage='initialized_engineering',complete=True,
             device='cpu',threads=2,precision='float32',source_manifest_sha256='f'*64,warmups=3,repetitions=20,
             p95_limit_seconds=5.,rss_limit_bytes=2147483648,peak_rss_bytes=1000,examples=examples,passed=True,
             graphs={arm:dict(model_identity=identities[arm]['runtime_identity'],cold_load_seconds=.1,passed=True,
                              cases=[dict(image_id=r['image_id'],mode=mode,latency_seconds=[.01]*20,p95_seconds=.01,passed=True)
                                     for r in examples for mode in ('automatic','focus')]) for arm in ('P','A','M')})
    return authority, streams, identities, cpu


def evaluate(a=None, streams=None, identities=None, cpu=None):
    defaults=fixture()
    return api().evaluate_source(a or defaults[0], streams or defaults[1], expected_identities=identities or defaults[2], cpu_feasibility=cpu or defaults[3])


def test_complete_m_p_and_no_go_branches():
    a,s,i,c=fixture()
    assert evaluate(a,s,i,c)['outcome']=='M'
    s['M']['rows']=copy.deepcopy(s['A']['rows'])
    assert evaluate(a,s,i,c)['outcome']=='P'
    s['P']['rows']=copy.deepcopy(s['I']['rows']);s['M']['rows']=copy.deepcopy(s['I']['rows'])
    out=evaluate(a,s,i,c)
    assert out['outcome']=='no_go' and out['valid'] and out['complete']
    assert out['metrics']['I']['sample_count']==72


@pytest.mark.parametrize('mutation',['missing','duplicate','truth','group','labels','split','fold','nan','argmax','identity','source','bool_fold'])
def test_invalid_evidence_refuses(mutation):
    a,s,i,c=fixture();r=s['M']['rows'][0]
    if mutation=='missing':s['M']['rows'].pop()
    elif mutation=='duplicate':s['M']['rows'].append(copy.deepcopy(r))
    elif mutation=='truth':r['label_id']='late_blight'
    elif mutation=='group':r['group_id']='other'
    elif mutation=='labels':r['labels']=list(reversed(r['labels']))
    elif mutation=='split':r['split']='test'
    elif mutation=='fold':r['fold']=2
    elif mutation=='bool_fold':r['fold']=False
    elif mutation=='nan':r['probabilities']=[float('nan'),0.,1.]
    elif mutation=='argmax':r['predicted_label']='late_blight'
    elif mutation=='identity':s['M']['identity']['producer_sha256']='9'*64;i=fixture()[2]
    elif mutation=='source':s['M']['source_manifest_sha256']='9'*64
    with pytest.raises(ValueError):evaluate(a,s,i,c)


def test_group_then_cell_pools_groups_not_fold_percentages():
    a,s,i,c=fixture()
    # Add three copies within an existing incorrect I group: image weighting changes,
    # but group-balanced E must not.
    before=evaluate(a,s,i,c)['metrics']['I']['equal_cell_mean']
    for n in range(3):
        row=dict(a['records'][0],image_id=f'copy-{n}')
        a['records'].append(row)
        for arm in s:
            s[arm]['rows'].append(dict(s[arm]['rows'][0],image_id=f'copy-{n}'))
    assert evaluate(a,s,i,c)['metrics']['I']['equal_cell_mean']==before


@pytest.mark.parametrize('gain,expected',[(Fraction(2,100),True),(Fraction(199,10000),False)])
def test_exact_gain_boundary(gain,expected):
    result=api().comparison_gates([Fraction(1,2)+gain]*6,[Fraction(1,2)]*6,
                                 [Fraction(3,4)]*3,[Fraction(1,2)]*3,1.,1.)
    assert result['gain'] is expected


def test_ablation_one_point_and_harm_boundary():
    f=api().comparison_gates
    assert f([Fraction(51,100)]*6,[Fraction(1,2)]*6,[1]*3,[0]*3,1.,1.,ablation=True)['passed']
    assert not f([Fraction(5099,10000)]*6,[Fraction(1,2)]*6,[1]*3,[0]*3,1.,1.,ablation=True)['passed']
    candidate=[Fraction(48,100)]+[Fraction(8,10)]*5
    assert f(candidate,[Fraction(1,2)]*6,[1]*3,[0]*3,1.,1.)['cell_harm']
    candidate[0]-=Fraction(1,10000)
    assert not f(candidate,[Fraction(1,2)]*6,[1]*3,[0]*3,1.,1.)['cell_harm']


def test_macro_f1_only_tolerance_and_fold_strictness():
    f=api().comparison_gates
    args=([Fraction(3,4)]*6,[Fraction(1,2)]*6,[Fraction(1,2)]*3,[Fraction(1,2)]*3)
    assert f(*args,.8-5e-13,.8)['macro_f1']
    assert not f(*args,.8-2e-12,.8)['macro_f1']
    assert not f(*args,.8,.8)['two_folds']


@pytest.mark.parametrize('mutation',['slow','rss','recipe','missing','warmups','threads','forged_pass','duplicate_case','source','stage'])
def test_cpu_contract_invalid_or_fails_gate(mutation):
    a,s,i,c=fixture()
    if mutation=='slow':
        case=c['graphs']['M']['cases'][0];case.update(latency_seconds=[5.001]*20,p95_seconds=5.001,passed=False)
        c['graphs']['M']['passed']=False;c['passed']=False
    elif mutation=='rss':c['peak_rss_bytes']=2*1024**3+1;c['passed']=False
    elif mutation=='recipe':c['graphs']['M']['model_identity']=dict(arm='other')
    elif mutation=='missing':c['examples'].pop()
    elif mutation=='warmups':c['warmups']=0
    elif mutation=='threads':c['threads']=1
    elif mutation=='forged_pass':c['graphs']['M']['cases'][0]['latency_seconds']=[10.]*20
    elif mutation=='duplicate_case':c['graphs']['M']['cases'][1]=copy.deepcopy(c['graphs']['M']['cases'][0])
    elif mutation=='source':c['source_manifest_sha256']='2'*64
    elif mutation=='stage':c['stage']='final_deployment'
    if mutation in ('slow','rss'):
        assert evaluate(a,s,i,c)['outcome']==('P' if mutation=='slow' else 'no_go')
    else:
        with pytest.raises(ValueError):evaluate(a,s,i,c)


def test_real_authority_cannot_use_small_synthetic_fixture():
    a,s,i,c=fixture();a['synthetic']=False
    for stream in s.values():stream['synthetic']=False
    with pytest.raises(ValueError):evaluate(a,s,i,c)
def test_retained_incumbent_conversion_authenticates_every_member():
    import hashlib
    import json
    authority, streams, identities, cpu = fixture()
    rows = authority['records']
    source = dict(schema_version=1, synthetic=True, labels=list(api().LABELS),
                  items=[{k:v for k,v in r.items() if k != 'fold'} for r in rows])
    encode = lambda x: json.dumps(x, sort_keys=True).encode()
    members = {'inputs/source.json': encode(source)}
    source_hash = hashlib.sha256(members['inputs/source.json']).hexdigest()
    for fold in range(3):
        prefix = f'results/cross_source/fold-{fold}/'
        held = [dict(r, arm='cross_source', synthetic=True) for r in streams['I']['rows'] if r['fold']==fold]
        raw = b'\n'.join(encode(r) for r in held)+b'\n'
        members[prefix+'held_predictions.jsonl'] = raw
        members[prefix+'receipt.json'] = encode(dict(complete=True, arm='cross_source', fold=fold,
            synthetic=True, labels=list(api().LABELS), source_manifest_sha256=source_hash,
            held_image_ids=[r['image_id'] for r in held],
            fit_image_ids=[r['image_id'] for r in rows if r['fold']!=fold],
            config={'seed':20260926}, model_seed=20260926+fold,
            code_sha256s={'producer.py':'a'*64},
            outputs={'held_predictions.jsonl':hashlib.sha256(raw).hexdigest()}))
    hashes={name:hashlib.sha256(raw).hexdigest() for name,raw in members.items()}
    prepared=api().prepare_incumbent(members, expected_member_hashes=hashes)
    assert len(prepared['authority']['records'])==len(rows)
    assert prepared['authority']['source_manifest_sha256']==source_hash
    assert len(prepared['incumbent']['rows'])==len(rows)
    members['inputs/source.json']+=b' '
    with pytest.raises(ValueError): api().prepare_incumbent(members, expected_member_hashes=hashes)


def test_target_summary_separates_domains_seeds_and_paired_counts():
    rows=[]
    for dataset in ('plantseg','plantcity','imtiaz'):
        for label in api().LABELS:
            key=dataset+'-'+label
            rows.append(dict(image_id=key,group_id=key,dataset_id=dataset,label_id=label,
                             image_sha256='a'*64,split='test' if dataset=='plantseg' else 'external',eligibility='leaf'))
    streams={}
    for arm in ('P','M'):
        for seed in (20260926,20260927,20260928):
            predictions=[]
            for row in rows:
                label='late_blight' if arm=='M' and row['label_id']=='early_blight' else row['label_id']
                predictions.append(dict(row,arm=arm,base_seed=seed,labels=list(api().LABELS),predicted_label=label,
                                        probabilities=[float(x==label) for x in api().LABELS]))
            streams[f'{arm}-{seed}']=predictions
    result=api().summarize_targets(rows,streams)
    assert set(result['datasets'])=={'plantseg','plantcity','imtiaz'}
    for value in result['datasets'].values():
        assert value['P']['accuracy_mean']==1 and value['M']['accuracy_mean']==pytest.approx(2/3)
        assert value['M']['accuracy_sample_sd']==0
        assert value['M']['seeds']['20260926']['paired']['harmed']==1
        assert value['M']['seeds']['20260926']['per_class']['early_blight']['support']==1
    streams['M-20260926'][0]['group_id']='changed'
    with pytest.raises(ValueError):api().summarize_targets(rows,streams)
