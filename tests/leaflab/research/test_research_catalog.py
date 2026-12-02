"""Source/JSON-only catalog checks; generated fixtures never run a predictor."""
import copy
import csv
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest
from test_app_server import running, request, login

ROOT = Path(__file__).resolve().parents[3]
RELATIVE = 'catalog/research-studies.json'


def api():
    name = 'leaflab.studies.catalog'
    assert importlib.util.find_spec(name), 'research catalog metadata service is missing'
    return importlib.import_module(name)


def generated():
    raw = b'# Synthetic source\nA 50% development observation, not a real result.\n'
    source = dict(id='synthetic_report', path='docs/synthetic.md', bytes=len(raw),
                  sha256=hashlib.sha256(raw).hexdigest())
    study = dict(id='synthetic_study', title='Generated only', task='tomato', date='2026-10-21',
        stage='comparison', status='completed_negative', population='2 generated records',
        claim='Synthetic behavior only', limitations=['Not scientific evidence'], linked_study_id=None,
        metrics=[dict(id='accuracy', label='Synthetic accuracy', value=50, unit='%', arm='synthetic',
            split='exposed_development', population='2 generated records',
            source_id='synthetic_report', locator='Synthetic source / 50%')], sources=[source])
    return dict(schema='leaflab_research_catalog_v1', title='Research history',
        scope='Different populations, not one leaderboard', live_inference=False,
        pooled_leaderboard=False, studies=[study]), raw


def fixture(tmp_path, document=None, manifest_raw=None):
    default, report = generated()
    source = tmp_path/'docs/synthetic.md'; source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(report)
    document = default if document is None else document
    raw = json.dumps(document, allow_nan=False).encode() if manifest_raw is None else manifest_raw
    path = tmp_path/RELATIVE; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    service = api().ResearchCatalogService(tmp_path, test_pin=hashlib.sha256(raw).hexdigest())
    return service, path, source


def test_generated_catalog_validated_without_writes(tmp_path):
    service, path, source = fixture(tmp_path)
    before = (path.read_bytes(), source.read_bytes())
    value = service.read()
    assert value['status']=='complete' and value['evidence_kind']=='generated'
    assert value['live_inference'] is False and value['pooled_leaderboard'] is False
    assert value['studies']==generated()[0]['studies']
    assert (path.read_bytes(), source.read_bytes())==before
    assert value['source']==dict(path=RELATIVE, bytes=len(before[0]), sha256=hashlib.sha256(before[0]).hexdigest())


def test_archive_lane_does_not_relabel_earlier_protocol_as_tomato(tmp_path):
    document,_=generated();study=document['studies'][0]
    study.update(task='historical',stage='archive',metrics=[],
                 population='Different frozen legacy protocol; no pooled aggregate')
    service,_,_=fixture(tmp_path,document)
    assert service.read()['studies'][0]['task']=='historical'


@pytest.mark.parametrize('change', ['missing_report','corrupt_report','manifest_changed',
    'report_symlink','parent_symlink','missing_manifest','oversize_report'])
def test_missing_corrupt_or_unsafe_source_fails_closed(tmp_path, change):
    service, path, report = fixture(tmp_path)
    if change=='missing_report': report.unlink()
    elif change=='corrupt_report': report.write_bytes(b'changed')
    elif change=='manifest_changed': path.write_bytes(path.read_bytes()+b' ')
    elif change=='missing_manifest': path.unlink()
    elif change=='report_symlink':
        target=report.with_name('other.md');report.rename(target);report.symlink_to(target)
    elif change=='parent_symlink':
        parent=report.parent;target=parent.with_name('moved');parent.rename(target);parent.symlink_to(target)
    else: report.write_bytes(b' '*(api().MAX_REPORT_BYTES+1))
    with pytest.raises(api().ResearchCatalogError) as caught: service.read()
    assert caught.value.status==503


@pytest.mark.parametrize('change', ['schema','live','pooled','duplicate_study','duplicate_metric',
    'duplicate_source','unknown_task','invalid_date','unknown_status','missing_limitation',
    'missing_population','unsafe_path','model_source','unbound_metric','bad_digest',
    'bad_bytes','wrong_bytes','bool_metric','huge_percent','unknown_unit','missing_locator',
    'unknown_link','extra_field'])
def test_semantic_contract_refuses_re_pinned_bad_fixture(tmp_path, change):
    value,_ = generated(); study=value['studies'][0]
    if change=='schema': value['schema']='unknown'
    elif change=='live': value['live_inference']=True
    elif change=='pooled': value['pooled_leaderboard']=True
    elif change=='duplicate_study': value['studies'].append(copy.deepcopy(study))
    elif change=='duplicate_metric': study['metrics'].append(copy.deepcopy(study['metrics'][0]))
    elif change=='duplicate_source': study['sources'].append(copy.deepcopy(study['sources'][0]))
    elif change=='unknown_task': study['task']='medical'
    elif change=='invalid_date': study['date']='2026-02-31'
    elif change=='unknown_status': study['status']='proven_best'
    elif change=='missing_limitation': study['limitations']=[]
    elif change=='missing_population': study['population']=''
    elif change=='unsafe_path': study['sources'][0]['path']='../private.md'
    elif change=='model_source': study['sources'][0]['path']='weights.pt'
    elif change=='unbound_metric': study['metrics'][0]['source_id']='missing'
    elif change=='bad_digest': study['sources'][0]['sha256']='f'*63
    elif change=='bad_bytes': study['sources'][0]['bytes']=True
    elif change=='wrong_bytes': study['sources'][0]['bytes']+=1
    elif change=='bool_metric': study['metrics'][0]['value']=True
    elif change=='huge_percent': study['metrics'][0]['value']=101
    elif change=='unknown_unit': study['metrics'][0]['unit']='confidence'
    elif change=='missing_locator': study['metrics'][0]['locator']=''
    elif change=='unknown_link': study['linked_study_id']='other'
    else: study['surprise']='not allowed'
    service,_,_=fixture(tmp_path,value)
    with pytest.raises(api().ResearchCatalogError): service.read()


@pytest.mark.parametrize('raw',[b'{"schema":1,"schema":2}',b'{"value":NaN}',
    b'{"value":1e999}',b'[]',b'null'])
def test_bad_json_fails_closed(tmp_path, raw):
    service,_,_=fixture(tmp_path,manifest_raw=raw)
    with pytest.raises(api().ResearchCatalogError): service.read()


def test_exports_have_every_study_metric_and_source_without_filters(tmp_path):
    document,_=generated();second=copy.deepcopy(document['studies'][0]);second['id']='second'
    second['title']='=Untrusted title';second['metrics']=[];document['studies'].append(second)
    service,_,_=fixture(tmp_path,document)
    _,raw,mime,headers=service.handle('GET','/api/research-catalog/export',{'format':'json'},None)
    assert mime=='application/json' and json.loads(raw)['studies']==document['studies']
    assert headers['Content-Disposition'].endswith('.json"')
    _,raw,mime,_=service.handle('GET','/api/research-catalog/export',{'format':'csv'},None)
    assert mime=='text/csv; charset=utf-8'
    rows=list(csv.DictReader(io.StringIO(raw.decode())))
    assert {row['study_id'] for row in rows}=={'synthetic_study','second'}
    assert any(row['metric_id']=='accuracy' and float(row['value'])==50 and row['source_sha256'] for row in rows)
    assert any(row['row_type']=='source' and row['source_path']=='docs/synthetic.md' for row in rows)
    assert all(not row['title'].startswith('=') for row in rows)


@pytest.mark.parametrize('method,path,query,body,status', [
    ('POST','/api/research-catalog',{}, {},405),
    ('GET','/api/research-catalog/unknown',{},None,404),
    ('GET','/api/research-catalog',{'study':'synthetic_study'},None,400),
    ('GET','/api/research-catalog',{}, {},400),
    ('GET','/api/research-catalog/export',{'format':'html'},None,400),
    ('GET','/api/research-catalog/export',{'path':'/private'},None,400),
])
def test_service_routes_are_closed(tmp_path, method,path,query,body,status):
    service,_,_=fixture(tmp_path)
    with pytest.raises(api().ResearchCatalogError) as caught: service.handle(method,path,query,body)
    assert caught.value.status==status


def test_http_auth_read_only_fail_closed_and_static_allowlist(tmp_path):
    service,path,_=fixture(tmp_path)
    with running(tmp_path) as (server,_):
        server.research_catalog_service=service
        assert request(server,'/api/research-catalog')[0]==401
        cookie=login(server)
        assert request(server,'/api/research-catalog',cookie=cookie)[0]==200
        assert request(server,'/api/research-catalog',cookie=cookie,host='evil.example')[0]==403
        assert request(server,'/api/research-catalog','GET',{},cookie=cookie)[0]==400
        assert request(server,'/api/research-catalog','POST',{},cookie=cookie)[0]==405
        for fmt in ('json','csv'):
            status,headers,raw=request(server,'/api/research-catalog/export?format='+fmt,cookie=cookie)
            assert status==200 and raw and headers['Cache-Control']=='no-store'
        assert request(server,'/api/research-catalog/export?format=json&format=csv',cookie=cookie)[0]==400
        path.write_bytes(path.read_bytes()+b' ')
        status,_,raw=request(server,'/api/research-catalog',cookie=cookie)
        assert status==503 and json.loads(raw)['status']=='unavailable'
        assert server.controller._process is None
    from leaflab.app.server import STATIC
    for name in ('botanical.css','botanical-viz.mjs','research-catalog.mjs'):
        assert STATIC['/'+name]==name


def test_import_has_no_model_runtime():
    result=subprocess.run([sys.executable,'-B','-c',
        "import sys; import leaflab.studies.catalog; assert not {'torch','PIL','numpy','transformers','httpx'} & set(sys.modules)"],
        capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_production_catalog_covers_completed_history_and_latest_final_test():
    value=api().ResearchCatalogService(ROOT).read()
    assert value['evidence_kind']=='retained'
    studies={s['id']:s for s in value['studies']}
    assert set(studies)>={'tomato_comparison','tomato_augmentation','tomato_vote','tomato_reliability',
        'flowers_baseline','flowers_coverage','flowers_fusion','flowers_dino','flowers_kd',
        'flowers_view_transfer','flowers_final_test','flowers_adaptive','flowers_vmrel',
        'flowers_failed_evaluation'}
    final=studies['flowers_final_test']
    assert final['date']=='2026-10-17' and final['status']=='completed_positive'
    assert any(s['path']=='docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md' for s in final['sources'])
    assert studies['flowers_failed_evaluation']['status']=='failed_attempt'
    assert final['linked_study_id']=='flowers_fixed'
    assert {s['linked_study_id'] for s in studies.values()} >= {'tomato_case','flowers_fixed','flowers_adaptive'}
    baseline=studies['flowers_baseline']
    means={m['id']:m['value'] for m in baseline['metrics']}
    assert means['compact_mean']==(883+902+881)/3060*100
    assert means['compact_seed29']==902/1020*100
    assert all(m['split']=='exposed_validation' for m in studies['flowers_dino']['metrics'])
    register=json.loads((ROOT/'docs/finishing/2026-10-20/evidence-register.json').read_bytes())
    expected=register['studies'][1]['populations']['canonical']['arms']
    for arm in 'ABCD':
        metric=next(m for m in final['metrics'] if m['id']==arm.lower()+'_macro')
        assert metric['value']==expected[arm]['macro_recall']['mean']*100
    for identity in ('archive_primary_conditions','archive_concept_referral',
                     'archive_qwen_hierarchy','archive_gemma'):
        assert studies[identity]['task']=='historical' and studies[identity]['metrics']==[]


def test_declared_control_grids_are_discoverable_not_only_selected_winners():
    studies={s['id']:s for s in api().ResearchCatalogService(ROOT).read()['studies']}
    assert {m['id'] for m in studies['flowers_kd']['metrics']}=={
        'supervised_mean','kd_t2_a025','kd_t2_a050','kd_mean','kd_t4_a050'}
    assert len([m for m in studies['flowers_dino']['metrics'] if m['unit']=='%'])==7
    assert len(studies['tomato_regional_comparison']['metrics'])==5
    assert len(studies['tomato_reliability']['metrics'])==5
