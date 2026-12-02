"""Retained metadata and re-pinned temporary mutations; no images/models/jobs."""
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
from types import SimpleNamespace

import pytest
from test_app_server import running, request, login

ROOT=Path(__file__).resolve().parents[3]
RELATIVE='docs/finishing/2026-10-20/evidence-register.json'


def api():
    name='leaflab.studies.completed'
    assert importlib.util.find_spec(name), 'completed-study metadata service is missing'
    return importlib.import_module(name)


def retained():
    return json.loads((ROOT/RELATIVE).read_bytes())


def fixture(tmp_path,document=None,raw=None):
    value=retained() if document is None else document
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False).encode() if raw is None else raw
    path=tmp_path/RELATIVE;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    return api().CompletedStudiesService(tmp_path,test_pin=hashlib.sha256(raw).hexdigest()),path


def test_production_envelope_retains_all_source_values_and_does_not_write():
    before=(ROOT/RELATIVE).read_bytes()
    envelope=api().CompletedStudiesService(ROOT).read()
    assert envelope['schema']=='leaflab_completed_studies_v1'
    assert envelope['status']=='complete' and envelope['evidence_kind']=='retained'
    assert envelope['live_inference'] is False and envelope['pooled_leaderboard'] is False
    assert envelope['register']==retained() and envelope['register']['app_imported'] is False
    assert envelope['source']==dict(path=RELATIVE,bytes=len(before),sha256=hashlib.sha256(before).hexdigest())
    assert (ROOT/RELATIVE).read_bytes()==before


def test_explicit_fixture_pin_is_never_presented_as_retained(tmp_path):
    service,path=fixture(tmp_path)
    before=path.read_bytes()
    assert service.read()['evidence_kind']=='generated'
    assert path.read_bytes()==before


@pytest.mark.parametrize('raw',[b'{"schema":1,"schema":2}',b'{"x":NaN}',
    b'{"x":Infinity}',b'{"x":1e999}',b'[]',b'null',b'{"x":'+b'9'*5000+b'}'])
def test_strict_json_fails_unavailable_even_with_matching_fixture_pin(tmp_path,raw):
    service,_=fixture(tmp_path,raw=raw)
    with pytest.raises(api().CompletedStudiesError) as error:service.read()
    assert error.value.status==503


@pytest.mark.parametrize('change',[
    'schema','task','classes','population','source_support','arms','qualified_c','seed',
    'checkpoint_task','checkpoint_arm','checkpoint_digest','metric_count','accuracy',
    'primary_interval','missing_sensitivity','cost_bracket','missing_cost_match',
    'missing_gate','claim_gate','provenance','live_flag','imported_flag',
    'fixed_extra_population','wrong_run_task','float_class_count'])
def test_semantic_identity_and_population_checks_before_delivery(tmp_path,change):
    document=retained();tomato,fixed,adaptive=document['studies']
    if change=='schema':document['schema']='unknown'
    elif change=='task':fixed['task']='tomato_three_disease'
    elif change=='classes':adaptive['population']['classes']=3
    elif change=='population':fixed['populations']['canonical']['images']=1020
    elif change=='source_support':tomato['population']['source_support']['PlantVillage']=118
    elif change=='arms':adaptive['arms']['C']['condition']='relative'
    elif change=='qualified_c':adaptive['arms']['C']['id']='flowers_fixed:C'
    elif change=='seed':fixed['checkpoints'][0]['seed']=43
    elif change=='checkpoint_task':adaptive['runs'][0]['checkpoint']=copy.deepcopy(tomato['runs'][-1]['checkpoint'])
    elif change=='checkpoint_arm':fixed['checkpoints'][0]['path']=fixed['checkpoints'][-1]['path']
    elif change=='checkpoint_digest':adaptive['runs'][0]['checkpoint']['sha256']='f'*63
    elif change=='metric_count':tomato['runs'][0]['metrics']['images']=1020
    elif change=='accuracy':tomato['runs'][0]['metrics']['accuracy']=.5
    elif change=='primary_interval':fixed['populations']['canonical']['contrasts']['C-B']['macro_interval']['confidence']=.95
    elif change=='missing_sensitivity':fixed['populations'].pop('candidate_sensitivity')
    elif change=='cost_bracket':adaptive['continuations'][0]['matched']['additive']['next_cost']=0
    elif change=='missing_cost_match':adaptive['continuations'][0]['matched'].pop('nested')
    elif change=='missing_gate':adaptive['gates'].pop('measurement')
    elif change=='claim_gate':adaptive['gates']['all_hurdles_passed']=True
    elif change=='provenance':document['sources'].pop(fixed['report'])
    elif change=='live_flag':document['live_inference']=True
    elif change=='imported_flag':document['app_imported']=True
    elif change=='fixed_extra_population':fixed['population']={'images':138,'classes':3}
    elif change=='wrong_run_task':adaptive['runs'][0]['task']='tomato_three_disease'
    else:tomato['population']['classes']=3.0
    service,_=fixture(tmp_path,document)
    with pytest.raises(api().CompletedStudiesError) as error:service.read()
    assert error.value.status==503


@pytest.mark.parametrize('fault',['missing','pin','file-symlink','parent-symlink','oversize'])
def test_source_integrity_no_fallback(tmp_path,fault):
    service,path=fixture(tmp_path)
    if fault=='missing':path.unlink()
    elif fault=='pin':path.write_bytes(path.read_bytes()+b'\n')
    elif fault=='file-symlink':
        real=path.with_name('other.json');path.rename(real);path.symlink_to(real)
    elif fault=='parent-symlink':
        original=path.parent;other=original.with_name('moved');original.rename(other);original.symlink_to(other)
    else:path.write_bytes(b' '* (api().MAX_SOURCE_BYTES+1))
    with pytest.raises(api().CompletedStudiesError):service.read()


@pytest.mark.parametrize('study',['all','tomato_case','flowers_fixed','flowers_adaptive'])
def test_json_exports_are_lossless_and_explicit(tmp_path,study):
    service,_=fixture(tmp_path)
    status,raw,mime,headers=service.handle('GET','/api/completed-studies/export',
        {'format':'json','study':study},None)
    assert status==200 and mime=='application/json'
    value=json.loads(raw);original=retained()
    wanted=original['studies'] if study=='all' else [s for s in original['studies'] if s['id']==study]
    assert value['register']['studies']==wanted
    for key in original:
        if key!='studies':assert value['register'][key]==original[key]
    assert value['export_selection']=={'study':study,'format':'json'}
    assert value['source']['sha256']==service.read()['source']['sha256']
    assert headers['Content-Disposition'].endswith(f'{study}.json"')


def test_csv_projects_complete_metrics_gates_cost_and_uncertainty(tmp_path):
    service,_=fixture(tmp_path)
    _,raw,mime,_=service.handle('GET','/api/completed-studies/export',{'format':'csv','study':'all'},None)
    assert mime=='text/csv; charset=utf-8' and raw.startswith(b'"row_type"')
    rows=list(csv.DictReader(io.StringIO(raw.decode())))
    assert {r['study_id'] for r in rows if r['study_id']}=={'tomato_case','flowers_fixed','flowers_adaptive'}
    assert {r['population'] for r in rows if r['study_id']=='flowers_fixed'}>={'canonical','exact_sensitivity','candidate_sensitivity'}
    metric_rows=[r for r in rows if r['row_type']=='metric' and r['seed']]
    assert any(r['arm_id']=='flowers_fixed:C' and r['checkpoint_sha256'] for r in metric_rows)
    assert any(r['arm_id']=='flowers_adaptive:C' and r['checkpoint_sha256'] for r in metric_rows)
    assert any(r['field_path'].endswith('.macro_recall.mean') and r['metric']=='macro_recall'
        for r in rows if r['study_id']=='flowers_fixed')
    intervals=[r for r in rows if r['row_type']=='uncertainty' and r['population']=='canonical' and r['contrast']=='C-B']
    assert any(r['metric']=='macro_recall' and r['confidence']=='0.9875' and r['lower'] and r['upper'] for r in intervals)
    assert any(r['metric']=='accuracy' and r['confidence']=='0.95' for r in intervals)
    gates=[r for r in rows if r['row_type']=='gate']
    assert any(r['field_path'].endswith('gates.all_hurdles_passed') and r['value']=='false' for r in gates)
    assert any('selection.contrasts.additive.passed' in r['field_path'] and r['value']=='true' for r in gates)
    matches=[r for r in rows if r['row_type']=='cost_match' and r['metric']=='budget']
    assert len(matches)==9 and all(r['cost_basis'] and r['checkpoint_sha256'] for r in matches)
    assert all(r['source_sha256']==service.read()['source']['sha256'] for r in rows
               if not r['field_path'].startswith('supplements.'))
    assert any(r['value_type']=='null' and r['value']=='' for r in rows)


def test_csv_formula_text_escaped_without_mutating_json(tmp_path):
    document=retained();document['studies'][0]['title']='=HYPERLINK("https://example.invalid")'
    service,_=fixture(tmp_path,document)
    raw=service.handle('GET','/api/completed-studies/export',{'format':'csv'},None)[1]
    rows=list(csv.DictReader(io.StringIO(raw.decode())))
    assert all(not r['study_title'].startswith('=') for r in rows)
    assert service.read()['register']['studies'][0]['title'].startswith('=')


@pytest.mark.parametrize('gate,condition,arm,contrast',[
    ('fixed_recognition','additive','N','N-A'),('fixed_recognition','cubic','N','N-C'),
    ('fixed_recognition','random','N','N-R'),('cost_recognition','additive','A','A-R_budget'),
    ('cost_recognition','nested','N','N-R_budget'),('cost_recognition','cubic','C','C-R_budget')])
def test_adaptive_csv_recognition_contrasts_are_qualified(tmp_path,gate,condition,arm,contrast):
    service,_=fixture(tmp_path)
    raw=service.handle('GET','/api/completed-studies/export',{'format':'csv','study':'flowers_adaptive'},None)[1]
    rows=list(csv.DictReader(io.StringIO(raw.decode())))
    wanted='studies.flowers_adaptive.gates.'+gate+'.'+condition+'.mean_macro_pp'
    row=next(r for r in rows if r['field_path']==wanted)
    assert row['arm_id']=='flowers_adaptive:'+arm and row['contrast']=='flowers_adaptive:'+contrast
    assert row['metric']=='mean_macro_pp' and row['unit']=='percentage_points'
    value=retained()['studies'][2]['gates'][gate][condition]['mean_macro_pp']
    assert float(row['value'])==value


def test_http_authenticated_read_only_exports_and_no_predictor(tmp_path,monkeypatch):
    service,path=fixture(tmp_path);before=path.read_bytes()
    with running(tmp_path) as (server,store):
        server.completed_studies_service=service
        server.recognition_service=SimpleNamespace(route=lambda *a:pytest.fail('saved studies invoked predictor'))
        assert request(server,'/api/completed-studies')[0]==401
        cookie=login(server)
        assert request(server,'/api/completed-studies',cookie=cookie)[0]==200
        assert request(server,'/api/completed-studies',cookie=cookie,host='evil.example')[0]==403
        for method in ('POST','PATCH'):
            assert request(server,'/api/completed-studies',method,{},cookie=cookie)[0]==405
        for suffix in ('?path=/private/x','?study=all','/export?format=html',
                '/export?study=bad','/export?format=json&format=csv','/export?source=x'):
            assert request(server,'/api/completed-studies'+suffix,cookie=cookie)[0]==400
        assert request(server,'/api/completed-studies','GET',{},cookie=cookie)[0]==400
        for fmt in ('json','csv'):
            status,headers,data=request(server,'/api/completed-studies/export?study=flowers_fixed&format='+fmt,cookie=cookie)
            assert status==200 and data and headers['Cache-Control']=='no-store'
            assert headers['Content-Disposition'].startswith('attachment;')
        path.write_bytes(before+b' ')
        status,_,raw=request(server,'/api/completed-studies',cookie=cookie)
        assert status==503 and json.loads(raw)['status']=='unavailable'
        assert server.controller._process is None
    assert path.read_bytes()==before+b' '


def test_lazy_service_and_fixed_static_allowlist():
    code='''import sys
import leaflab.studies.completed
from leaflab.app.server import STATIC
assert not {'torch','PIL','transformers','experiments','httpx'} & set(sys.modules)
assert STATIC['/completed-studies.mjs']=='completed-studies.mjs'
assert STATIC['/completed-studies.css']=='completed-studies.css'
'''
    result=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_saved_studies_do_not_wait_on_inference_controller_lock(tmp_path):
    service,_=fixture(tmp_path)
    with running(tmp_path) as (server,store):
        cookie=login(server)
        # The saved service has not been installed yet: even first access is
        # independent of the controller's potentially busy/failed native worker.
        server.legacy_root=ROOT
        with server.controller._lock:
            assert request(server,'/api/completed-studies',cookie=cookie)[0]==200
