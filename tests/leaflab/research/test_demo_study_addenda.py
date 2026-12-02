"""Complete generated bridge/case metadata; no ML, inference or decoded images."""
import copy
import csv
import hashlib
import importlib
import io
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def module(name):
    return importlib.import_module('leaflab.studies.' + name)


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def put(root, path, value):
    data = value if isinstance(value, bytes) else raw(value)
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def interval(point, *, pp=False, primary=False):
    width = 2 if pp else .01
    result = dict(point=point, nominal95=[point-width, point+width], replicates=10000,
                  seed=20261020, coverage='Nominal 95% conditional exposed-validation interval')
    if primary:
        result.update(primary975=[point-3, point+3], coverage='97.5% for each primary; approximately 95% family coverage')
    return result


def analysis():
    methods = ('adaptive:R', 'adaptive:A', 'adaptive:N', 'adaptive:C_cubic', 'bridge:VM', 'bridge:REL')
    scores = dict(zip(methods, (.5, .6, .7, .6, .65, .75)))
    rows = [dict(method=m, seed=s, support=1020, correct=round(scores[m]*1020), accuracy=scores[m],
                 macro_recall=scores[m], nll=1.-scores[m]) for m in methods for s in (17,29,43)]
    summary = [dict(method=m, accuracy=interval(scores[m]), macro_recall=interval(scores[m]),
                    nll=interval(1.-scores[m])) for m in methods]
    pairs = [('adaptive:N','bridge:VM'),('adaptive:N','bridge:REL')]
    pairs += [(b,c) for b in methods[4:] for c in (methods[0],methods[1],methods[3])]+[('bridge:REL','bridge:VM')]
    contrasts = []
    for i,(left,right) in enumerate(pairs):
        l,r = round(scores[left]*1020),round(scores[right]*1020)
        delta = interval((scores[left]-scores[right])*100, pp=True, primary=i<2)
        contrasts.append(dict(left=left,right=right,role='primary' if i<2 else 'exploratory',
            macro_recall_delta_pp=delta,accuracy_delta_pp=copy.deepcopy(delta),
            nll_delta=interval(scores[right]-scores[left]),paired_counts_by_seed=[dict(seed=s,
                both_correct=min(l,r),both_wrong=1020-max(l,r),left_only_correct=max(0,l-r),
                right_only_correct=max(0,r-l)) for s in (17,29,43)]))
    return dict(schema='bridge-analysis-v1',generated=False,sample_count=1020,prediction_count=18360,
        input_sha256='a'*64,method_metrics=summary,per_seed_metrics=rows,contrasts=contrasts,
        costs=dict(new_shared_seconds=2.123456789,new_measured_execution_seconds=60.,new_physical_seconds=62.123456789,
            historical_retained_physical_seconds=120.,standalone_counterfactual_seconds={m:45. for m in methods},
            actual_billed_wall_seconds=None,actual_billed_currency=None,interpretation='Separate physical and counterfactual costs'),
        bootstrap_unit='Within-class photograph carrying the complete three-seed vector',
        claim_boundary='Conditional supplementary exposed-validation evidence; original gates unchanged',
        runs=[{'private_path':'/private/never-public','predictions':['not projected']}])


def bridge_fixture(tmp_path, document=None):
    b=module('bridge');document=analysis() if document is None else document
    source_pin=put(tmp_path,b.ANALYSIS_PATH,document)
    put(tmp_path,b.MANIFEST_PATH,dict(schema='bridge-analysis-complete-v1',input_sha256=document['input_sha256'],
                                   output_hashes={'analysis.json':source_pin}))
    projection=b.build_bridge_projection(tmp_path,expected_analysis_sha256=source_pin)
    projection_pin=put(tmp_path,b.PROJECTION_PATH,projection)
    return b.BridgeStudiesService(tmp_path,test_pin=projection_pin),projection,source_pin


def test_bridge_copies_full_precision_shapes_and_never_reads_large_source_per_request(tmp_path,monkeypatch):
    service,projection,source_pin=bridge_fixture(tmp_path)
    before=copy.deepcopy(projection)
    b=module('bridge');original=b.read_bytes
    def guarded(path,*args,**kwargs):
        assert str(path).endswith(b.PROJECTION_PATH), 'HTTP reparsed the large analysis'
        return original(path,*args,**kwargs)
    monkeypatch.setattr(b,'read_bytes',guarded)
    public=service.read()
    assert public['status']=='complete' and public['evidence_kind']=='generated'
    assert public['method_metrics']==analysis()['method_metrics'] and public['contrasts']==analysis()['contrasts']
    assert public['per_seed_metrics']==analysis()['per_seed_metrics'] and public['costs']==analysis()['costs']
    assert public['source_analysis']['sha256']==source_pin and public['source']['sha256']==service.expected_sha256
    assert public['new_fits']==6 and public['reused_endpoints']==12 and public['endpoint_count']==18
    assert public['original_adaptive_hurdles_unchanged'] is True and projection==before
    assert '/private' not in json.dumps(public) and 'predictions' not in public
    assert len(raw(public))<1024**2


@pytest.mark.parametrize('change',['scalar','seed','contrast','missing_method','nan','primary_level'])
def test_bridge_semantic_mutations_refuse_even_when_fixture_source_is_repinned(tmp_path,change):
    document=analysis()
    if change=='scalar':document['per_seed_metrics'][0]['accuracy']=.123
    elif change=='seed':document['per_seed_metrics'][0]['seed']=43
    elif change=='contrast':document['contrasts'][0]['macro_recall_delta_pp']['point']=99.
    elif change=='missing_method':document['method_metrics'].pop()
    elif change=='nan':document['costs']['new_shared_seconds']=float('nan')
    else:document['contrasts'][0]['macro_recall_delta_pp'].pop('primary975')
    with pytest.raises((ValueError,TypeError)):
        bridge_fixture(tmp_path,document)


def test_missing_or_changed_bridge_is_explicitly_unavailable(tmp_path):
    b=module('bridge')
    assert b.BridgeStudiesService(tmp_path).read()['status']=='unavailable'
    service,_,_=bridge_fixture(tmp_path)
    path=tmp_path/b.PROJECTION_PATH;path.write_bytes(path.read_bytes()+b' ')
    result=service.read()
    assert result['status']=='unavailable' and 'costs' not in result and 'method_metrics' not in result
    assert str(tmp_path) not in json.dumps(result)


def test_bridge_csv_model_seed_context_excludes_bootstrap_seed(tmp_path):
    service,_,_=bridge_fixture(tmp_path)
    rows=list(module('bridge').csv_rows(service.read()))
    point=next(r for r in rows if r['field_path'].endswith('method_metrics.4.accuracy.point'))
    assert 'seed' not in point
    assert point['metric']=='accuracy' and point['unit']=='fraction'
    for collection in ('per_seed_metrics','paired_counts_by_seed'):
        model_rows=[r for r in rows if collection in r['field_path']]
        assert {r['seed'] for r in model_rows}=={17,29,43}
    bounds=[r for r in rows if '.accuracy.nominal95.' in r['field_path']]
    assert bounds and all(r['unit']=='fraction' and r['row_type']=='supplement_uncertainty' for r in bounds)


@pytest.mark.parametrize('field,metric,unit',[
    ('seed','bootstrap_seed','rng_seed'),('replicates','replicates','count'),
    ('coverage','coverage','source_native')])
def test_bridge_csv_interval_metadata_has_no_inherited_metric_context(tmp_path,field,metric,unit):
    service,_,_=bridge_fixture(tmp_path)
    rows=list(module('bridge').csv_rows(service.read()))
    metadata=[r for r in rows if r['field_path'].endswith('.accuracy.'+field)]
    assert metadata
    for row in metadata:
        assert 'seed' not in row
        assert row['metric']==metric and row['unit']==unit
        assert row['row_type']=='supplement_metadata'
        assert not any(k in row for k in ('confidence','lower','upper'))


def case_fixture(tmp_path):
    c=module('cases');population=[];rows_a=[];rows_b=[]
    for split in ('train','val'):
        for label in range(102):
            for k in range(10):
                i=label*10+k+1+(1020 if split=='train' else 0)
                data=b'generated opaque image '+str(i).encode()
                population.append(dict(image_id=i,label=label,split=split,path=f'jpg/image_{i:05d}.jpg',
                                       bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
                if split=='val':
                    category=(i-1)%4
                    pa=label if category in (1,2) else (label+1)%102
                    pb=label if category in (0,2) else (label+1)%102
                    def prediction(predicted):
                        return dict(image_id=i,label=label,predicted=predicted,
                                    probabilities=[1. if j==predicted else 0. for j in range(102)])
                    rows_a.append(prediction(pa));rows_b.append(prediction(pb))
                    if i<=4:put(tmp_path,c.IMAGE_ROOT+'/'+f'jpg/image_{i:05d}.jpg',data)
    pins={}
    for key,rows in (('baseline',rows_a),('candidate',rows_b)):
        spec=c.PAIR[key]
        pins[key]=put(tmp_path,c.INPUTS[key]['path'],dict(task_id=c.TASK,condition=spec['condition'],seed=17,
                     selected_epoch=spec['selected_epoch'],checkpoint_sha256=spec['checkpoint_sha256'],rows=rows))
    pins['population']=put(tmp_path,c.INPUTS['population']['path'],dict(num_classes=102,rows=population))
    manifest=c.build_case_manifest(tmp_path,source_pins=pins)
    pin_value=put(tmp_path,c.MANIFEST_PATH,manifest)
    return c.DemoCasesService(tmp_path,test_pin=pin_value),manifest,pins


def test_saved_cases_join_four_categories_strip_paths_and_serve_only_bound_bytes(tmp_path):
    service,manifest,_=case_fixture(tmp_path)
    status,public,_,_=service.handle('GET','/api/demo/cases',{},None)
    assert status==200 and public['status']=='complete' and public['origin']=='saved_study_prediction'
    assert [r['category'] for r in public['cases']]==['correction','regression','both_correct','both_wrong']
    assert [r['source_id'] for r in public['cases']]==['1','2','3','4']
    assert public['pair']['baseline']['condition']=='ordinary' and public['pair']['candidate']['condition']=='view_matched'
    assert str(tmp_path) not in json.dumps(public) and 'image_path' not in json.dumps(public)
    for case in public['cases']:
        assert case['split']=='validation' and case['exposure']=='exposed_validation'
        assert case['reference']['class_id']==0
        assert 'live_inference' not in json.dumps(case)
        assert service.handle('GET','/api/demo/cases/'+case['id'],{},None)[1]['case']==case
        status,image,mime,_=service.handle('GET',case['image']['url'],{},None)
        assert status==200 and mime=='image/jpeg' and hashlib.sha256(image).hexdigest()==case['image']['sha256']
    first=manifest['cases'][0]
    (tmp_path/first['image_path']).write_bytes(b'corrupt generated bytes')
    assert service.handle('GET',public['cases'][0]['image']['url'],{},None)[0]==503


@pytest.mark.parametrize('fault',['truth','duplicate','checkpoint','source_pin'])
def test_case_join_and_source_identity_refuse_before_publication(tmp_path,fault):
    service,manifest,pins=case_fixture(tmp_path)
    c=module('cases');p=tmp_path/c.INPUTS['candidate']['path'];doc=json.loads(p.read_bytes())
    if fault=='truth':doc['rows'][0]['label']=1
    elif fault=='duplicate':doc['rows'][1]=copy.deepcopy(doc['rows'][0])
    elif fault=='checkpoint':doc['checkpoint_sha256']='0'*64
    else:p.write_bytes(p.read_bytes()+b' ')
    if fault!='source_pin':pins['candidate']=put(tmp_path,c.INPUTS['candidate']['path'],doc)
    with pytest.raises(ValueError):c.build_case_manifest(tmp_path,source_pins=pins)


def test_verified_optional_name_map_is_bound_without_leaking_asset_paths(tmp_path,monkeypatch):
    _,_,pins=case_fixture(tmp_path);c=module('cases')
    names=[f'generated class {i}' for i in range(102)]
    names_raw=json.dumps(names,ensure_ascii=False,separators=(',',':')).encode()
    monkeypatch.setattr(c,'NAMES_SHA256',hashlib.sha256(names_raw).hexdigest(),raising=False)
    put(tmp_path,'outputs/final_demo/20261021/demo-assets.json',dict(schema='leaflab_demo_assets_v1',flower_names=names,private_path='/private/not-public'))
    manifest=c.build_case_manifest(tmp_path,source_pins=pins)
    assert manifest['cases'][0]['reference']['display_name']==names[0]
    assert manifest['cases'][0]['candidate']['display_name']==names[0]
    pin_value=put(tmp_path,c.MANIFEST_PATH,manifest)
    public=c.DemoCasesService(tmp_path,test_pin=pin_value).handle('GET','/api/demo/cases',{},None)[1]
    assert '/private/not-public' not in json.dumps(public)


def test_missing_cases_images_and_private_manifest_paths_fail_honestly(tmp_path):
    c=module('cases')
    assert c.DemoCasesService(tmp_path).handle('GET','/api/demo/cases',{},None)[0]==503
    service,manifest,pins=case_fixture(tmp_path)
    (tmp_path/manifest['cases'][1]['image_path']).unlink()
    smaller=c.build_case_manifest(tmp_path,source_pins=pins)
    assert 'regression' in smaller['selection']['missing_categories']
    assert not any(r['category']=='regression' for r in smaller['cases'])
    manifest['cases'][0]['image_path']='../private.jpg'
    pin_value=put(tmp_path,c.MANIFEST_PATH,manifest)
    result=c.DemoCasesService(tmp_path,test_pin=pin_value).handle('GET','/api/demo/cases',{},None)
    assert result[0]==503 and 'private.jpg' not in json.dumps(result[1])


@pytest.mark.parametrize('method,path,query,body',[
    ('POST','/api/demo/cases',{},None),('GET','/api/demo/cases',{'path':'/private'},None),
    ('GET','/api/demo/cases/../../etc/passwd',{},None),('GET','/api/demo/cases',{},{}),
    ('GET','/api/demo/cases/no-such-case/image',{},None)])
def test_case_routes_are_closed_and_truth_never_becomes_predictor_input(tmp_path,method,path,query,body):
    service,_,_=case_fixture(tmp_path)
    with pytest.raises(ValueError):service.handle(method,path,query,body)


def test_complete_study_exports_add_bridge_only_for_adaptive_or_all(tmp_path):
    bridge,_,_=bridge_fixture(tmp_path)
    completed=module('completed')
    register=(ROOT/completed.SOURCE_PATH).read_bytes()
    pin_value=put(tmp_path,completed.SOURCE_PATH,register)
    service=completed.CompletedStudiesService(tmp_path,test_pin=pin_value,bridge=bridge)
    envelope=service.read()
    assert envelope['presentation_schema']=='leaflab_completed_studies_presentation_v2'
    assert envelope['register']==json.loads(register) and (tmp_path/completed.SOURCE_PATH).read_bytes()==register
    assert envelope['register']['studies'][2]['gates']['all_hurdles_passed'] is False
    assert envelope['supplements']['flowers_adaptive_bridge']['status']=='complete'
    for selection in ('all','flowers_adaptive','flowers_fixed','tomato_case'):
        include=selection in ('all','flowers_adaptive')
        obj=json.loads(service.handle('GET','/api/completed-studies/export',{'study':selection,'format':'json'},None)[1])
        assert bool(obj['supplements']) is include
        rows=list(csv.DictReader(io.StringIO(service.handle('GET','/api/completed-studies/export',{'study':selection,'format':'csv'},None)[1].decode())))
        extra=[r for r in rows if r['field_path'].startswith('supplements.')]
        assert bool(extra) is include
        if include:
            assert all(r['study_id']=='flowers_adaptive' and r['source_sha256']==bridge.expected_sha256 for r in extra)
            assert any(r['unit']=='percentage_points' and r['confidence']=='0.975' and r['family_role']=='primary' for r in extra)
            assert any(r['arm_id']=='bridge:VM' and r['metric']=='macro_recall' and r['unit']=='fraction' for r in extra)
            assert any(r['arm_id']=='bridge:VM' and r['unit']=='seconds'
                       and r['field_path'].endswith('standalone_counterfactual_seconds.bridge:VM') for r in extra)
            assert any(r['value_type']=='null' and r['value']=='' for r in extra)
