"""Automatic published-mask audit; generated fixtures only."""
import copy
import pytest
from leaflab.audit import annotations as a,protocol as p
from leaflab.audit.workflow import prepare,collect,load_records
from leaflab.audit.report import build_report
from test_audit_annotations import inputs


def setup(tmp_path):
    m,source,inventory=inputs(tmp_path/'inputs')
    q=a.review_queue(source,inventory)
    assert hasattr(a,'automatic_manifest'),'Automatic published-mask path missing'
    manifest=a.automatic_manifest(q,m['conditions'])
    return q,manifest


def test_automatic_protocol_needs_no_fabricated_leaf_review(tmp_path):
    q,m=setup(tmp_path)
    assert m['protocol']=='leaf_evidence_disease_audit_v2'
    assert all(x['annotation']['reviewed'] is False and 'leaf_mask' not in x for x in m['items'])
    b=prepare(m,tmp_path/'inputs',tmp_path/'bundle')
    assert len(b['slots'])==2*2*12
    assert 'leaf_only' not in b['items'][0]['variants']
    assert 'background_only' not in b['items'][0]['variants']
    assert 'leaf_mask_sha256' not in b['items'][0]
    assert b['items'][0]['annotation']['mode']=='published_disease_only'
    result=collect(tmp_path/'bundle',tmp_path/'attempt',lambda *_:'early_blight')
    assert result['status']=='complete'
    r=build_report(b,load_records(tmp_path/'attempt/records.jsonl'))
    assert r['protocol']==m['protocol'] and r['counts']['expected']==48
    assert 'not verified healthy' in r['notice']
    assert 'leaf_only' not in r['summaries'][0]['sensitivity']
    from leaflab.audit.saved import admit,read_report
    admit(tmp_path/'demo',tmp_path/'bundle',tmp_path/'attempt/records.jsonl',example=True)
    assert read_report(tmp_path/'demo',example=True)['report']==r


@pytest.mark.parametrize('mutation',['held','fake_review','wrong_mode','empty_mask'])
def test_automatic_inputs_preserve_scope_and_annotation_truth(tmp_path,mutation):
    q,m=setup(tmp_path)
    if mutation=='held':
        q['items'][0]['original_split']='test'
        with pytest.raises(ValueError):a.automatic_manifest(q,m['conditions'])
        return
    if mutation=='fake_review':m['items'][0]['annotation']['reviewed']=True
    if mutation=='wrong_mode':m['items'][0]['annotation']['mode']='human'
    if mutation=='empty_mask':m['items'][0]['disease_mask']=m['items'][0]['image']
    with pytest.raises(ValueError):prepare(m,tmp_path/'inputs',tmp_path/'bundle')


def test_automatic_native_pixels_are_still_remote_only(tmp_path,monkeypatch):
    q,m=setup(tmp_path);m['kind']='development'
    import leaflab.audit.workflow as w
    monkeypatch.setattr(w.sys,'platform','darwin')
    with pytest.raises(ValueError,match='remote'):prepare(m,tmp_path/'inputs',tmp_path/'bundle')


def test_single_command_worker_prepares_and_reports_with_generated_predictor(tmp_path,monkeypatch):
    from leaflab.audit import native as n
    assert hasattr(n,'automatic_worker'),'Single-command automatic worker missing'
    q,m=setup(tmp_path);q['kind']='development'
    entry=dict(id='qwen_pretrained',family='qwen',model_id=n.MODELS['qwen'],
        assets_sha256='a'*64,snapshot=str(tmp_path),files={},adapter=None)
    class GeneratedPredictor:
        def __init__(self,*args):pass
        def __call__(self,*args):return 'early_blight'
        def close(self):pass
    monkeypatch.setattr(n.sys,'platform','linux');monkeypatch.setattr(n,'Predictor',GeneratedPredictor)
    out=tmp_path/'run';out.mkdir()
    result=n.automatic_worker(q,tmp_path/'inputs',out,[entry],n.time.time()+60)
    assert result['status']=='complete' and result['expected']==24
    assert (out/'bundle/bundle.json').is_file() and (out/'attempt/report.json').is_file()
    with pytest.raises((FileExistsError,ValueError)):
        n.automatic_worker(q,tmp_path/'inputs',out,[entry],n.time.time()+60)


def test_auto_supervisor_passes_original_bound_and_kills_owned_group(tmp_path,monkeypatch):
    from leaflab.audit import native as n
    assert hasattr(n,'run_automatic'),'Bounded automatic supervisor missing'
    q,m=setup(tmp_path);q['kind']='development'
    entry=dict(id='qwen_pretrained',family='qwen',model_id=n.MODELS['qwen'],
        assets_sha256='a'*64,snapshot=str(tmp_path),files={},adapter=None)
    monkeypatch.setattr(n.sys,'platform','darwin')
    with pytest.raises(ValueError,match='remote'):
        n.run_automatic(q,tmp_path/'inputs',tmp_path/'run',[entry],deadline_epoch=n.time.time()+60)
    monkeypatch.setattr(n.sys,'platform','linux');events=[]
    class Child:
        pid=321;returncode=None
        def wait(self,timeout=None):
            events.append(('wait',timeout))
            if len([x for x in events if x[0]=='wait'])==1:raise n.subprocess.TimeoutExpired('generated',timeout)
            self.returncode=-15
        def poll(self):return self.returncode
    def spawn(argv,**kwargs):
        events.append(('spawn',argv,kwargs));assert kwargs['start_new_session'] is True;return Child()
    monkeypatch.setattr(n.subprocess,'Popen',spawn)
    monkeypatch.setattr(n.os,'killpg',lambda pid,sig:events.append(('kill',pid,sig)))
    bound=n.time.time()+60
    result=n.run_automatic(q,tmp_path/'inputs',tmp_path/'run',[entry],deadline_epoch=bound)
    assert result==dict(status='deadline',exit_code=-15,reaped=True)
    spawn=next(x for x in events if x[0]=='spawn')
    assert '_automatic-worker' in spawn[1] and str(bound) in spawn[1]
    assert len([x for x in events if x[0]=='spawn'])==1
    assert ('kill',321,n.signal.SIGTERM) in events
