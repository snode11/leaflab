"""Generated-only audit checks; no real images or model loads."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image


def audit():
    assert importlib.util.find_spec('leaflab.audit') is not None, 'evidence audit is missing'
    from leaflab.audit import protocol, workflow, report
    return protocol, workflow, report


def fixture(root):
    root.mkdir(parents=True, exist_ok=True)
    def save(name, image):
        path=root/name;image.save(path)
        return dict(path=name,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    leaf=Image.new('L',(6,6));disease=Image.new('L',(6,6))
    for y in range(1,5):
        for x in range(1,5):leaf.putpixel((x,y),255)
    disease.putpixel((2,2),255);disease.putpixel((2,3),255)
    masks=dict(leaf_mask=save('leaf.png',leaf),disease_mask=save('disease.png',disease))
    items=[]
    for i,label in enumerate(('early_blight','late_blight')):
        im=Image.new('RGB',(6,6),(20+i*60,120,20))
        im.putpixel((2,2),(130,30+i,20))
        items.append(dict(id=f'leaf{i}',group_id=f'group{i}',source='source1',label=label,
            image=save(f'leaf{i}.png',im),**masks,
            annotation=dict(reviewer='Generated fixture',reviewed=True,uncertainty='generated')))
    return dict(schema_version=1,kind='generated',scope='development_only',items=items,
        conditions=[dict(id=k,title=k,model_id='generated',checkpoint_sha256=str(i+1)*64,
                         recipe_sha256=str(i+3)*64) for i,k in enumerate(('before','after'))])


def prepared(tmp_path):
    p,w,r=audit();manifest=fixture(tmp_path/'inputs')
    bundle=w.prepare(manifest,tmp_path/'inputs',tmp_path/'bundle')
    return p,w,r,bundle


def records_for(bundle):
    truth={r['id']:r['label'] for r in bundle['items']}
    return [dict(bundle_sha256=digest(bundle),slot_id=s['id'],image_sha256=s['image_sha256'],
        prompt_sha256=s['prompt_sha256'],status='returned',raw_text=(
            'ABC'[s['order'].index(truth[s['item_id']])] if s['answer_format']=='ids' else truth[s['item_id']]))
        for s in bundle['slots']]


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def test_prepares_fixed_paired_variants_without_mutating_sources(tmp_path):
    p,w,r,b=prepared(tmp_path)
    assert len(b['slots'])==2*2*14
    assert len({s['id'] for s in b['slots']})==56
    assert {s['variant'] for s in b['slots']}==set(p.VARIANTS)
    assert len([s for s in b['slots'] if s['item_id']=='leaf0' and s['condition']=='before' and s['variant']=='original'])==7
    item=b['items'][0]
    assert item['mask_pixels']==dict(leaf=16,disease=2,control=2)
    assert item['mismatch_item_id']=='leaf1'
    assert digest(b)==digest(w.load_bundle(tmp_path/'bundle'))
    assert fixture(tmp_path/'other')==fixture(tmp_path/'inputs')
    assert all('path' not in row for row in b['items'])
    original=Image.open(tmp_path/'bundle'/b['images'][item['variants']['original']]['path'])
    removed=Image.open(tmp_path/'bundle'/b['images'][item['variants']['disease_removed']]['path'])
    control=Image.open(tmp_path/'bundle'/b['images'][item['variants']['control_removed']]['path'])
    assert removed.getpixel((2,2))==(128,128,128)
    assert control.getpixel((2,2))==original.getpixel((2,2))
    assert sum(original.getpixel((x,y))!=control.getpixel((x,y)) for x in range(6) for y in range(6))==2
    with pytest.raises((ValueError,FileExistsError)):w.prepare(fixture(tmp_path/'inputs'),tmp_path/'inputs',tmp_path/'bundle')


def test_publication_and_model_free_saved_readback(tmp_path):
    p,w,r,b=prepared(tmp_path)
    from leaflab.audit import saved
    rows=records_for(b);pred=tmp_path/'predictions.jsonl'
    pred.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    with pytest.raises(ValueError):saved.admit(tmp_path/'app',tmp_path/'bundle',pred)
    saved.admit(tmp_path/'app',tmp_path/'bundle',pred,example=True)
    assert saved.read_report(tmp_path/'app')['status']=='not_run'
    result=saved.read_report(tmp_path/'app',example=True)
    assert result['status']=='available' and result['report']['kind']=='generated'
    key=b['items'][0]['variants']['original']
    assert saved.read_image(tmp_path/'app',key,example=True).startswith(b'\x89PNG')
    with pytest.raises(ValueError):saved.read_image(tmp_path/'app','../secret',example=True)
    with pytest.raises(FileExistsError):saved.admit(tmp_path/'app',tmp_path/'bundle',pred,example=True)
    path=tmp_path/'app/outputs/leaf_evidence_audit/example/images'/f'{key}.png'
    path.write_bytes(b'changed')
    with pytest.raises(Exception):saved.read_image(tmp_path/'app',key,example=True)


def test_audit_http_is_authenticated_read_only_and_no_arbitrary_path(tmp_path):
    from test_app_server import running,request,login
    with running(tmp_path) as (server,store):
        assert request(server,'/api/audit/report')[0]==401
        cookie=login(server)
        status,_,raw=request(server,'/api/audit/report',cookie=cookie)
        assert status==200 and json.loads(raw)['status']=='not_run'
        assert request(server,'/api/audit/report','POST',{},cookie=cookie)[0]==405
        assert request(server,'/api/audit/report?path=/private',cookie=cookie)[0]==400
        assert request(server,'/api/audit/images/../secret',cookie=cookie)[0] in (400,404)
        for name in ('audit.mjs','audit.css'):
            from leaflab.app.server import STATIC
            assert STATIC.get('/'+name)==name


def test_generated_example_is_explicit_and_not_empirical(tmp_path):
    from leaflab.audit.example import create_example
    from leaflab.audit.saved import read_report
    create_example(tmp_path)
    assert read_report(tmp_path)['status']=='not_run'
    report=read_report(tmp_path,example=True)['report']
    assert report['kind']=='generated' and report['counts']['expected']==84
    assert report['status']=='complete'
    assert all(x['annotation']['reviewer']=='Generated illustration; no human annotation' for x in report['items'])


@pytest.mark.parametrize('mutation', ['hash','held','review','geometry','nonbinary','outside','no_control','path'])
def test_prepare_refuses_invalid_annotation_or_admission(tmp_path,mutation):
    p,w,r=audit();m=fixture(tmp_path/'inputs')
    if mutation=='hash':m['items'][0]['image']['sha256']='0'*64
    if mutation=='held':m['scope']='held_test'
    if mutation=='review':m['items'][0]['annotation']['reviewed']=False
    if mutation=='path':m['items'][0]['image']['path']='../secret'
    if mutation in ('geometry','nonbinary','outside','no_control'):
        im=Image.new('L',(2,2) if mutation=='geometry' else (6,6))
        im.putpixel((0,0) if mutation=='outside' else (2,2) if mutation!='geometry' else (0,0),1 if mutation=='nonbinary' else 255)
        if mutation=='no_control':im=Image.open(tmp_path/'inputs/leaf.png').copy()
        path=tmp_path/'inputs/disease.png';im.save(path)
        for item in m['items']:item['disease_mask']['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises((ValueError,RuntimeError)):w.prepare(m,tmp_path/'inputs',tmp_path/'bundle')


def test_report_paired_sensitivity_and_missing_are_not_accuracy(tmp_path):
    p,w,r,b=prepared(tmp_path);records=records_for(b)
    slot=next(s for s in b['slots'] if s['condition']=='after' and s['item_id']=='leaf0' and s['variant']=='disease_removed')
    next(row for row in records if row['slot_id']==slot['id'])['raw_text']='late_blight'
    report=r.build_report(b,records)
    assert report['kind']=='generated' and report['status']=='complete'
    after=next(x for x in report['summaries'] if x['condition']=='after')
    assert after['recognition']['correct']==2
    assert after['evidence']['matched_pairs']==2
    assert after['evidence']['disease_minus_control_flip']==.5
    assert after['option_order']['complete_leaves']==2
    assert after['option_order']['consistent_leaves']==2
    assert report['comparison'][0]['matched_originals']==2
    assert report['comparison'][0]['paired_evidence']['leaves']==2
    assert report['comparison'][0]['paired_evidence']['after_minus_before']==.5
    missing=r.build_report(b,records[:-1])
    assert missing['status']=='incomplete' and missing['counts']['missing']==1
    assert missing['counts']['expected']==56
    invalid=copy.deepcopy(records);invalid[0]['raw_text']='early_blight.'
    assert r.build_report(b,invalid)['counts']['invalid']==1


@pytest.mark.parametrize('mutation',['duplicate','bundle','image','prompt','unknown','status'])
def test_report_rejects_misbound_or_duplicate_predictions(tmp_path,mutation):
    p,w,r,b=prepared(tmp_path);records=records_for(b)
    if mutation=='duplicate':records.append(records[0])
    if mutation in ('bundle','image','prompt'):records[0][mutation+'_sha256']='0'*64
    if mutation=='unknown':records[0]['slot_id']='unknown'
    if mutation=='status':records[0]['status']='success'
    with pytest.raises(ValueError):r.build_report(b,records)


def test_collection_retains_first_failure_and_never_retries(tmp_path):
    p,w,r,b=prepared(tmp_path);calls=[]
    def predictor(path,prompt,condition):
        calls.append((path,prompt,condition))
        if len(calls)==2:raise RuntimeError('generated failure')
        return 'early_blight'
    result=w.collect(tmp_path/'bundle',tmp_path/'attempt',predictor)
    assert len(calls)==2 and result['status']=='failed'
    rows=w.load_records(tmp_path/'attempt/records.jsonl')
    assert len(rows)==2 and rows[1]['status']=='failed'
    assert (tmp_path/'attempt/events.jsonl').read_text().count('entered')==2
    assert r.build_report(b,rows)['counts']['missing']==54
    with pytest.raises(FileExistsError):w.collect(tmp_path/'bundle',tmp_path/'attempt',predictor)


def test_prompt_orders_ids_and_strict_parser(tmp_path):
    p,w,r,b=prepared(tmp_path)
    slots=[s for s in b['slots'] if s['condition']=='before' and s['item_id']=='leaf0' and s['variant']=='original']
    assert len({tuple(s['order']) for s in slots if s['answer_format']=='names'})==6
    ids=next(s for s in slots if s['answer_format']=='ids')
    assert 'A = early_blight' in ids['prompt'] and p.parse('B',ids)=='late_blight'
    assert p.parse('B.',ids) is None and p.parse(' early_blight',slots[0]) is None


def test_empty_record_report_retains_all_cases_and_zero_denominators(tmp_path):
    p,w,r,b=prepared(tmp_path);report=r.build_report(b,[])
    assert len(report['items'])==2 and report['counts']['missing']==56
    for row in report['summaries']:
        assert row['recognition']['total']==2 and row['recognition']['correct']==0
        assert row['evidence']['disease_minus_control_flip'] is None
        assert row['evidence']['matched_pairs']==0


def test_native_preparation_is_not_enabled_on_mac_and_symlinks_are_refused(tmp_path,monkeypatch):
    p,w,r=audit();manifest=fixture(tmp_path/'inputs');manifest['kind']='development'
    monkeypatch.setattr(w.sys,'platform','darwin')
    with pytest.raises(ValueError,match='remote-only'):w.prepare(manifest,tmp_path/'inputs',tmp_path/'real')
    manifest['kind']='generated'
    image=tmp_path/'inputs/leaf0.png';image.rename(tmp_path/'inputs/renamed.png');image.symlink_to('renamed.png')
    with pytest.raises(Exception):w.prepare(manifest,tmp_path/'inputs',tmp_path/'symlink')


def test_reader_recomputes_report_instead_of_trusting_cached_metrics(tmp_path):
    p,w,r,b=prepared(tmp_path)
    from leaflab.audit.saved import admit,read_report
    rows=records_for(b);pred=tmp_path/'predictions.jsonl';pred.write_text(''.join(json.dumps(x)+'\n' for x in rows))
    admit(tmp_path/'app',tmp_path/'bundle',pred,example=True)
    folder=tmp_path/'app/outputs/leaf_evidence_audit/example'
    path=folder/'report.json';report=json.loads(path.read_text());report['summaries'][0]['recognition']['correct']=300
    raw=json.dumps(report).encode();path.write_bytes(raw)
    ap=folder/'admission.json';ad=json.loads(ap.read_text());ad['files']['report.json']=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());ap.write_text(json.dumps(ad))
    with pytest.raises(ValueError,match='differs'):read_report(tmp_path/'app',example=True)


def test_missing_canonical_original_stays_in_recognition_denominator(tmp_path):
    p,w,r,b=prepared(tmp_path);rows=records_for(b)
    missing=next(s for s in b['slots'] if s['item_id']=='leaf0' and s['condition']=='before' and s['variant']=='original' and s['order']==list(p.LABELS) and s['answer_format']=='names')
    report=r.build_report(b,[x for x in rows if x['slot_id']!=missing['id']])
    summary=next(s for s in report['summaries'] if s['condition']=='before')
    assert summary['recognition']['accuracy']==.5 and summary['recognition']['unanswered']==1
    assert summary['evidence']['matched_pairs']==1
    assert report['comparison'][0]['matched_originals']==1
    assert report['comparison'][0]['paired_evidence']['leaves']==1


def test_no_heavy_dependencies_imported_for_saved_audit_reads():
    import subprocess,sys,os
    subprocess.run([sys.executable,'-B','-c',"import sys; from leaflab.audit.saved import read_report; assert not {'torch','PIL','transformers','numpy'} & set(sys.modules)"],check=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))


def test_collection_reserves_record_capacity_before_another_call(tmp_path,monkeypatch):
    p,w,r,b=prepared(tmp_path);calls=[]
    monkeypatch.setattr(w,'MAX_RECORD_BYTES',256*1024)
    result=w.collect(tmp_path/'bundle',tmp_path/'bounded',lambda *args: calls.append(args) or 'early_blight')
    assert len(calls)==1 and result['status']=='capacity'
    assert len(w.load_records(tmp_path/'bounded/records.jsonl'))==1
    assert (tmp_path/'bounded/events.jsonl').read_text().count('entered')==1
