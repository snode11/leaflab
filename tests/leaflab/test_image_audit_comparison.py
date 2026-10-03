"""Synthetic authorities and genuine SQLite jobs, fake cold/native boundaries."""
import copy
import hashlib
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from leaflab.assistant import image_audit_comparison as op, image_audit_contract as c
from leaflab.assistant import image_audit_panel, understand
from leaflab.assistant.records import AssistantRecords
from leaflab.storage import Store
from test_image_audit_panel import membership, authorities, exclusions
from test_image_audit_contract import fixture_jobs


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_bytes(c.canonical_bytes(value)+b'\n')
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Collections:
    def __init__(self, root, rows):
        self.rows=rows; self.root=root
    def items(self, collection_id):
        return sorted([dict(id=r['item_id'],image_sha256=r['original_sha256'],
            group_id=r['group_id'],collection_id='source') for r in self.rows],key=lambda r:r['id'])
    def get_item(self, item_id):
        row=next(r for r in self.rows if r['item_id']==item_id)
        return dict(id=item_id,image_sha256=row['original_sha256'],group_id=row['group_id'],
                    collection_id='source',source='plantseg',split='train')
    def read_image(self, item_id):
        return ('invented-'+next(r['source_image_id'] for r in self.rows if r['item_id']==item_id)).encode()


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    rows=membership()
    for row in rows:
        row['original_sha256']=hashlib.sha256(('invented-'+row['source_image_id']).encode()).hexdigest()
    auth=authorities()
    for a in auth:
        a['sha256']=put(tmp_path/a['path'], {'fixture':a['function']})
    panel=image_audit_panel.freeze_panel(membership=rows,authority_records=auth,
        exclusions=exclusions(),exposure_limits=['Synthetic fixture, no real exposure.'])
    root=tmp_path/'outputs/visual_assistant/image_audit_20261002'
    root.mkdir(parents=True,mode=0o700)
    put(root/'preparation/selection.json',panel)
    selection_sha=hashlib.sha256((root/'preparation/selection.json').read_bytes()).hexdigest()
    for case in panel['selected_cases']:
        put(root/'assessment'/('reference-'+case['case_id']+'.json'),dict(
            schema_version=1,case_id=case['case_id'],item_id=case['item_id'],group_id=case['group_id'],
            original_sha256=case['original_sha256'],selection_manifest_ref='preparation/selection.json',
            digest=selection_sha,reference_policy_id='useful_visible_meanings_v1',
            observer={'identity':'synthetic observer','human':False,'ai_assistance':True,'prior_exposure':'fixture'},
            inspected_original={'sha256':case['original_sha256']},created_at='2026-10-02T00:00:00Z',
            lock_status='locked',meanings=[],ambiguity_notes=[],limitations=['Synthetic only.']))
    monkeypatch.setattr(op,'_membership',lambda _:rows)
    monkeypatch.setattr(op,'_collections',lambda legacy,store:Collections(legacy,rows))
    monkeypatch.setattr(op,'_verify_original',lambda _: 'd'*64)
    monkeypatch.setattr(op.shutil,'disk_usage',lambda _:SimpleNamespace(free=40*1024**3))
    calls=[]
    @contextmanager
    def lifecycle(*args,**kw):
        receipt=args[3]
        receipt.update(exclusive=True,restoration='not_required',error=None)
        try: yield
        finally: op._finalize(args[4],receipt,args[5],args[6])
    monkeypatch.setattr(op,'exclusive_run_lifecycle',lifecycle)
    def original(data, *, legacy_root):
        calls.append('original')
        _,job,_,_,_=fixture_jobs()
        result=copy.deepcopy(job['result']);result['input_sha256']=hashlib.sha256(data).hexdigest()
        return result
    def audit(data, *, legacy_root, request, table, producer_sha256, parser_sha256):
        calls.append(request['condition'])
        assert (data is None)==(request['condition']=='text_audit')
        _,job,_,_,_=fixture_jobs()
        identity=dict(job['result']['identity'],max_new_tokens=384,
            prompt_sha256=request['prompt_sha256'],policy_id=c.POLICY_ID,
            **{k:request[k] for k in ('condition','image_input','pass1_job_id','pass1_job_sha256',
                                    'raw_text_sha256','statement_table_sha256','request_sha256')},
            producer_sha256=producer_sha256,parser_sha256=parser_sha256)
        text=json.dumps({'assessments':[dict(id=u['id'],judgment='uncertain',cue='support unclear')
                                      for u in table['units']]})
        return dict(job['result'],identity=identity,text=text,input_sha256=request['original_sha256'])
    monkeypatch.setattr(understand,'describe_image',original)
    monkeypatch.setattr(op.native,'audit_description',audit)
    class Child:
        exitcode=None
        def __init__(self,target,args,**kw): self.target=target; self.args=args
        def start(self): self.target(*self.args); self.exitcode=0
        def join(self,timeout=None): pass
        def is_alive(self): return False
        def close(self): pass
    monkeypatch.setattr(op,'_process',lambda **kw:Child(**kw))
    return tmp_path,root,panel,calls


def run(prepared):
    legacy,root,panel,calls=prepared
    return op.run_comparison(app_workspace=legacy/'app',legacy_root=legacy,evidence_root=root,
        selection_path=root/'preparation/selection.json',references_root=root/'assessment')


def test_genuine_18_jobs_shared_original_requests_resume_and_blind_packet(prepared,monkeypatch):
    legacy,root,panel,calls=prepared
    receipt=run(prepared)
    assert receipt['status']=='completed' and receipt['calls_started']==18
    assert calls==sum((['original']+(['image_audit','text_audit'] if n%2==0 else
                   ['text_audit','image_audit']) for n in range(6)),[])
    rows=op.read_record(root/'rows.json')
    assert len(rows)==18 and all(r['status']=='completed' for r in rows)
    packet=op.read_record(root/'assessment/baseline-packet.json')
    raw=c.canonical_bytes(packet)
    assert b'assessments' not in raw and b'ledgers/' not in raw and b'requests/' not in raw
    assert b'image_audit' not in raw and b'text_audit' not in raw
    before={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('resume inference'))
    assert run(prepared)==receipt
    assert before=={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


@pytest.mark.parametrize('kind', ['fail','units','truncated'])
def test_original_failure_keeps_all_rows_no_replacement(prepared,monkeypatch,kind):
    def original(data, **kw):
        if kind=='fail': raise ValueError('SECRET')
        _,job,_,_,_=fixture_jobs('x.'*9 if kind=='units' else 'Leaf.')
        result=copy.deepcopy(job['result']);result['input_sha256']=hashlib.sha256(data).hexdigest()
        if kind=='truncated': result['completion_reason']='length'
        return result
    monkeypatch.setattr(understand,'describe_image',original)
    receipt=run(prepared)
    assert receipt['calls_started']==6 and receipt['status']=='incomplete'
    rows=op.read_record(prepared[1]/'rows.json')
    assert len(rows)==18 and sum(r['status']=='unattempted' for r in rows)==12


@pytest.mark.parametrize('path', ['jobs/slot-01.json','requests/a01-image_audit.json',
                                'ledgers/a01-image_audit.json','receipt.json','rows.json'])
def test_tampered_complete_run_refuses_without_repair(prepared,monkeypatch,path):
    run(prepared)
    root=prepared[1]
    (root/path).write_bytes(b'{}\n')
    before={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('tamper runtime'))
    with pytest.raises(op.ComparisonError): run(prepared)
    assert before=={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_started_marker_never_restarts(prepared,monkeypatch):
    root=prepared[1]
    put(root/'execution-started.json',{'interrupted':True})
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('partial retry'))
    with pytest.raises(op.ComparisonError): run(prepared)


def test_request_pair_exists_before_dispatch(prepared,monkeypatch):
    root=prepared[1]; original=op._process
    def process(**kw):
        slot=kw['args'][3]
        if slot%3:
            case=f'a{(slot-1)//3+1:02d}'
            if slot%3!=1:
                assert (root/f'requests/{case}-image_audit.json').is_file()
                assert (root/f'requests/{case}-text_audit.json').is_file()
        return original(**kw)
    monkeypatch.setattr(op,'_process',process)
    assert run(prepared)['status']=='completed'


def test_dry_run_has_no_io_native_or_lifecycle(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(op,'run_comparison',lambda **kw:pytest.fail('dry execution'))
    args=[]
    for name in ('legacy-root','app-workspace','evidence-root','selection','references-root'):
        args += ['--'+name,str(tmp_path/name)]
    assert op.main(args+['--dry-run'])==0
    text=capsys.readouterr().out
    assert '18' in text and '5580' in text and 'native=0' in text and 'outputs=no' in text


def test_reveal_requires_complete_matching_claim_locks(prepared):
    run(prepared)
    root=prepared[1]
    neutral=root/'assessment/neutral-map.json'
    put(neutral,{'schema_version':1,'conditions':{'n1':'image_audit','n2':'text_audit'}})
    lock_path=root/'assessment/claim-locks.json'
    put(lock_path,{'schema_version':1,'locks':[]})
    with pytest.raises(op.ComparisonError):
        op.release_audit_packet(root,claim_locks_path=lock_path,neutral_map_path=neutral)
    assert not (root/'assessment/audit-packet.json').exists()


@pytest.mark.parametrize('change', ['valid','unlocked','digest','table','case','early','date'])
def test_guarded_reveal_authenticates_complete_claim_files(prepared,change):
    run(prepared); root=prepared[1]
    packet=op.read_record(root/'assessment/baseline-packet.json')
    locks=[]
    for item in packet['cases']:
        claims=dict(schema_version=1,case_id=item['case_id'],pass1_job_sha256=item['job_sha256'],
            statement_table_sha256=item['table_sha256'],lock_status='locked',
            created_at=datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
            propositions=[],limitations=['Synthetic claim fixture, not human truth.'])
        if not locks and change=='early': claims['created_at']='2020-01-01T00:00:00Z'
        if not locks and change=='date': claims['created_at']='not a date'
        digest=put(root/f"assessment/claims-{item['case_id']}.json",claims)
        locks.append({k:claims[k] for k in ('schema_version','case_id','pass1_job_sha256',
                                           'statement_table_sha256','lock_status','created_at')})
        locks[-1]['assessment_sha256']=digest
    if change=='unlocked': locks[0]['lock_status']='pending'
    if change=='digest': locks[0]['assessment_sha256']='0'*64
    if change=='table': locks[0]['statement_table_sha256']='0'*64
    if change=='case': locks[0]['case_id']='a06'
    lock_path=root/'assessment/claim-locks.json'
    put(lock_path,{'schema_version':1,'locks':locks})
    neutral=root/'assessment/neutral-map.json'
    put(neutral,{'schema_version':1,'conditions':{'n1':'image_audit','n2':'text_audit'}})
    if change=='valid':
        first=op.release_audit_packet(root,claim_locks_path=lock_path,neutral_map_path=neutral)
        assert first==op.release_audit_packet(root,claim_locks_path=lock_path,neutral_map_path=neutral)
        assert len(first['cases'])==6
        serialized=c.canonical_bytes(first)
        assert b'image_audit' not in serialized and b'text_audit' not in serialized
        assert b'ledgers/' not in serialized and b'producer_sha256' not in serialized
        for case in first['cases']:
            for name in case['audits'].values():
                projection=op.read_record(root/name)
                raw=c.canonical_bytes(projection)
                assert b'image_audit' not in raw and b'text_audit' not in raw
                assert set(projection)=={'schema_version','case_id','neutral_id','status','error',
                    'raw_text','completion_reason','output_tokens','assessments','visual_support',
                    'independent_verification'}
    else:
        with pytest.raises(Exception):
            op.release_audit_packet(root,claim_locks_path=lock_path,neutral_map_path=neutral)
        assert not (root/'assessment/audit-packet.json').exists()


def test_low_disk_stops_before_child(prepared,monkeypatch):
    monkeypatch.setattr(op.shutil,'disk_usage',lambda _:SimpleNamespace(free=1))
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('low disk child'))
    with pytest.raises(op.ComparisonError,match='low_disk'): run(prepared)


def test_record_capacity_includes_outstanding_store_reservation(prepared,monkeypatch):
    root=prepared[1]
    store=Store(root/'store',min_free_bytes=0)
    collections=Collections(prepared[0],op._membership(prepared[0]))
    records=AssistantRecords(store,collections)
    records.enqueue('capacity_only','describe',{'item_id':prepared[2]['selected_cases'][0]['item_id']})
    monkeypatch.setattr(op.shutil,'disk_usage',lambda _:SimpleNamespace(free=op.MIN_FREE+100))
    with pytest.raises(op.ComparisonError,match='low_disk'):
        op.check_capacity(root,10)


def test_unknown_files_refuse_initial_root(prepared,monkeypatch):
    put(prepared[1]/'unknown.json',{})
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('unknown root child'))
    with pytest.raises(op.ComparisonError,match='existing_run'): run(prepared)


def test_invalid_audit_raw_genuine_nonreusable(prepared,monkeypatch):
    real=op.native.audit_description
    def invalid(*args,**kwargs):
        value=real(*args,**kwargs); value['text']='{unrepaired'; return value
    monkeypatch.setattr(op.native,'audit_description',invalid)
    receipt=run(prepared)
    assert receipt['status']=='incomplete' and receipt['calls_started']==18
    rows=op.read_record(prepared[1]/'rows.json')
    assert sum(r['error']=='malformed_json' for r in rows)==12
    assert op.read_record(prepared[1]/'jobs/slot-02.json')['result']['text']=='{unrepaired'
    assert op.read_record(prepared[1]/'ledgers/a01-image_audit.json')['assessments']==[]


def test_external_error_code_is_closed_before_persistence(prepared,monkeypatch):
    class ExternalError(ValueError):
        code='SECRET environment detail'
    def failed(*args,**kwargs): raise ExternalError('SECRET body')
    monkeypatch.setattr(op.native,'audit_description',failed)
    assert run(prepared)['status']=='incomplete'
    root=prepared[1]
    for path in root.rglob('*.json'):
        assert b'SECRET' not in path.read_bytes()


def test_source_drift_and_invalid_reference_stop_before_child(prepared,monkeypatch):
    root=prepared[1]
    reference=root/'assessment/reference-a01.json'
    value=op.read_record(reference); value['lock_status']='pending'; put(reference,value)
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('reference mutation native'))
    with pytest.raises(op.ComparisonError): run(prepared)
    assert not (root/'execution-started.json').exists()


@pytest.mark.parametrize('change',['profile','closure','bool_slot'])
def test_child_reconstructs_complete_frozen_authority_before_native(prepared,change):
    legacy,root,panel,calls=prepared
    refs=op._reference_bindings(root/'preparation/selection.json',root/'assessment',panel)
    manifest=op.freeze_manifest(legacy_root=legacy,panel=panel,reference_sha256s=refs)
    store=Store(root/'store',min_free_bytes=0)
    collections=Collections(legacy,op._membership(legacy)); records=AssistantRecords(store,collections)
    job=records.enqueue(manifest['run_id'][:32]+'_slot_01','describe',{'item_id':panel['selected_cases'][0]['item_id']})
    if change=='profile': manifest['profile_audit']['max_new_tokens']=32
    if change=='closure': manifest['source_sha256s'].pop('src/leaflab/assistant/understand.py')
    put(root/'preparation/manifest.json',manifest)
    put(root/'execution-started.json',{'schema_version':1,'run_id':manifest['run_id']})
    with pytest.raises(op.ComparisonError):
        op.run_slot_child(root/'store',legacy,job['id'],True if change=='bool_slot' else 1,
                          root/'preparation/manifest.json')
    assert calls==[] and records.get_job(job['id'])['status']=='queued'


def test_terminal_receipt_binds_checkpointed_runtime_files(prepared):
    result=run(prepared)
    root=prepared[1]
    # SQLite may retain an inactive SHM file on this host. Absence is not the
    # contract: no pending WAL truth, exact inventory, no reopen/repair on resume.
    assert (root/'store/leaflab.sqlite3').read_bytes()[18:20]==b'\x01\x01'
    wal=root/'store/leaflab.sqlite3-wal'
    assert not wal.exists() or wal.stat().st_size==0
    assert result['output_sha256s']==op._inventory(root)


@pytest.mark.parametrize('condition', ['image_audit','text_audit'])
@pytest.mark.parametrize('change', ['text','case'])
def test_child_rejects_self_consistent_table_not_from_pass1(prepared,monkeypatch,condition,change):
    legacy,root,panel,calls=prepared
    refs=op._reference_bindings(root/'preparation/selection.json',root/'assessment',panel)
    manifest=op.freeze_manifest(legacy_root=legacy,panel=panel,reference_sha256s=refs)
    put(root/'preparation/manifest.json',manifest)
    put(root/'execution-started.json',{'schema_version':1,'run_id':manifest['run_id']})
    store=Store(root/'store',min_free_bytes=0)
    collections=Collections(legacy,op._membership(legacy)); records=AssistantRecords(store,collections)
    case=panel['selected_cases'][0]
    parent=records.enqueue(manifest['run_id'][:32]+'_slot_01','describe',{'item_id':case['item_id']})
    records.start_job(parent['id'])
    result=understand.describe_image(collections.read_image(case['item_id']),legacy_root=legacy)
    records.finish_job(parent['id'],result)
    parent=records.get_job(parent['id']); put(root/'jobs/slot-01.json',parent)
    # Forged text/table and both canonical requests still name the genuine parent.
    table=op.build_statement_table('Invented unrelated statement.' if change=='text' else result['text'])
    put(root/'units/a01.json',table)
    for arm in ('image_audit','text_audit'):
        request=c.render_request(condition=arm,case_id='a06' if change=='case' else 'a01',item_id=case['item_id'],
            original_sha256=case['original_sha256'],pass1_job_id=parent['id'],
            pass1_job_sha256=c.digest(parent),table=table)
        put(root/f'requests/a01-{arm}.json',request)
    slot=next(r['slot'] for r in manifest['planned_rows'] if r['case_id']=='a01' and r['condition']==condition)
    job=records.enqueue(manifest['run_id'][:32]+f'_slot_{slot:02d}','describe',{'item_id':case['item_id']})
    starts=[]; original_start=AssistantRecords.start_job
    monkeypatch.setattr(AssistantRecords,'start_job',lambda self,jid:(starts.append(jid),original_start(self,jid))[1])
    monkeypatch.setattr(Collections,'read_image',lambda *a:pytest.fail('image before authority'))
    monkeypatch.setattr(op.native,'audit_description',lambda *a,**kw:pytest.fail('native before authority'))
    op.run_slot_child(root/'store',legacy,job['id'],slot,root/'preparation/manifest.json')
    assert starts==[]
    assert records.get_job(job['id'])['status']=='failed'
    assert op.read_record(root/f'failures/slot-{slot:02d}.json')['error']=='identity_changed'


@pytest.mark.parametrize('kind,change', [('no_job','valid'),('failed_job','valid'),('mixed_no_job','valid'),
    ('completed_no_table','valid'),
    ('failed_job','false_null'),('mixed_no_job','false_null'),('no_job','row'),('no_job','reason'),
    ('no_job','bool_slot'),('no_job','nonempty'),('no_job','bad_header'),('no_job','early')])
def test_reveal_preserves_unavailable_cases_with_real_null_identities(prepared,monkeypatch,kind,change):
    legacy,root,panel,calls=prepared
    if kind in ('no_job','mixed_no_job'):
        capacity=op.check_capacity; stopped=False
        def stop(root,size):
            nonlocal stopped
            if size==2*1024**2 and (root/'execution-started.json').exists():
                if kind=='no_job' or not stopped:
                    stopped=True
                    raise op.ComparisonError('low_disk')
            return capacity(root,size)
        monkeypatch.setattr(op,'check_capacity',stop)
    elif kind=='failed_job':
        def failed(*a,**kw): raise ValueError('fixture failure')
        monkeypatch.setattr(understand,'describe_image',failed)
    else:
        original=understand.describe_image
        def truncated(*a,**kw):
            result=original(*a,**kw); result['completion_reason']='length'; return result
        monkeypatch.setattr(understand,'describe_image',truncated)
    run(prepared)
    packet=op.read_record(root/'assessment/baseline-packet.json')
    assert len(packet['cases'])==6 and packet['cases'][0]['table_sha256'] is None
    assert (packet['cases'][0]['job_record'] is None)==(kind in ('no_job','mixed_no_job'))
    rows=op.read_record(root/'rows.json')
    packet_sha=hashlib.sha256((root/'assessment/baseline-packet.json').read_bytes()).hexdigest()
    rows_sha=hashlib.sha256((root/'rows.json').read_bytes()).hexdigest()
    locks=[]
    for item in packet['cases']:
        claims=dict(schema_version=1,case_id=item['case_id'],pass1_job_sha256=item['job_sha256'],
            statement_table_sha256=item['table_sha256'],lock_status='locked',
            created_at=datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),propositions=[])
        if item['table_sha256'] is None:
            row=next(r for r in rows if r['case_id']==item['case_id'] and r['condition']=='original')
            case=next(v for v in panel['selected_cases'] if v['case_id']==item['case_id'])
            original=op.read_record(root/item['job_record']) if item['job_record'] else None
            claims.update(**{k:case[k] for k in ('item_id','group_id','original_sha256')},
                baseline_packet_record='assessment/baseline-packet.json',baseline_packet_sha256=packet_sha,
                finalized_rows_record='rows.json',finalized_rows_sha256=rows_sha,
                baseline_slot=row['slot'],baseline_row=row,assessment_status='unavailable',
                unavailable_reason=row['error'] or next(r['error'] for r in rows
                    if r['case_id']==item['case_id'] and r['condition']!='original'),
                qualifier_relations=[],unit_judgments=[],
                reference_detail_status=None,baseline_chronology='applicable' if original else 'not_applicable',
                baseline_updated_at=original['updated_at'] if original else None)
        if not locks:
            if change=='row': claims['baseline_row']=dict(claims['baseline_row'],error='runtime_failure')
            if change=='reason': claims['unavailable_reason']='runtime_failure'
            if change=='bool_slot': claims['baseline_slot']=True
            if change=='nonempty': claims['propositions']=['invented']
            if change=='early': claims['created_at']='2020-01-01T00:00:00Z'
        if change=='false_null' and ((kind=='failed_job' and not locks) or
                                      (kind=='mixed_no_job' and len(locks)==1)):
            claims['pass1_job_sha256']=None; claims['statement_table_sha256']=None
        digest=put(root/f"assessment/claims-{item['case_id']}.json",claims)
        locks.append({k:claims[k] for k in ('schema_version','case_id','pass1_job_sha256',
            'statement_table_sha256','lock_status','created_at')})
        locks[-1]['assessment_sha256']=digest
    if change=='bad_header': locks[0]['lock_status']=True
    put(root/'assessment/claim-locks.json',dict(schema_version=1,locks=locks))
    put(root/'assessment/neutral-map.json',dict(schema_version=1,conditions=dict(n1='image_audit',n2='text_audit')))
    before=op._inventory(root)
    if change!='valid':
        with pytest.raises(op.ComparisonError):
            op.release_audit_packet(root,claim_locks_path=root/'assessment/claim-locks.json',
                neutral_map_path=root/'assessment/neutral-map.json')
        assert op._inventory(root)==before and not (root/'assessment/audit-packet.json').exists()
        return
    result=op.release_audit_packet(root,claim_locks_path=root/'assessment/claim-locks.json',
        neutral_map_path=root/'assessment/neutral-map.json')
    assert op._inventory(root)==before and len(result['cases'])==6
    assert op.release_audit_packet(root,claim_locks_path=root/'assessment/claim-locks.json',
        neutral_map_path=root/'assessment/neutral-map.json')==result
    for case in result['cases']:
        for name in case['audits'].values():
            projection=op.read_record(root/name)
            if kind!='mixed_no_job' or case['case_id']=='a01':
                assert projection['status']=='unavailable' and projection['raw_text'] is None
                assert projection['assessments']==[]


def test_native_budget_exhaustion_starts_no_call(prepared,monkeypatch):
    root=prepared[1]
    panel=prepared[2]
    refs=op._reference_bindings(root/'preparation/selection.json',root/'assessment',panel)
    manifest=op.freeze_manifest(legacy_root=prepared[0],panel=panel,reference_sha256s=refs)
    store=Store(root/'store',min_free_bytes=0)
    collections=Collections(prepared[0],op._membership(prepared[0]))
    records=AssistantRecords(store,collections)
    row=op.planned_rows(panel)[0]
    receipt={'started':op.time.monotonic(),'model_seconds':5400.,'calls_started':18}
    monkeypatch.setattr(op,'_process',lambda **kw:pytest.fail('budget child'))
    assert op._execute_slot(records,collections,row,manifest,root,receipt) is None
    assert row['status']=='unattempted' and row['error']=='budget_exhausted'


@pytest.mark.parametrize('slow_dispatch',[False,True])
def test_cold_launch_exit_and_parent_overhead_separated(prepared,monkeypatch,slow_dispatch):
    legacy,root,panel,_=prepared
    refs=op._reference_bindings(root/'preparation/selection.json',root/'assessment',panel)
    manifest=op.freeze_manifest(legacy_root=legacy,panel=panel,reference_sha256s=refs)
    put(root/'preparation/manifest.json',manifest)
    store=Store(root/'store',min_free_bytes=0)
    collections=Collections(legacy,op._membership(legacy)); records=AssistantRecords(store,collections)
    row=op.planned_rows(panel)[0]
    clock=SimpleNamespace(seconds=0.)
    monkeypatch.setattr(op.time,'monotonic',lambda:clock.seconds)
    def verify(value): clock.seconds+=10.
    monkeypatch.setattr(op,'verify_sources',verify)
    writer=op.write_record
    def write(root,name,value):
        if slow_dispatch and name.startswith('dispatch/'): clock.seconds+=190.
        return writer(root,name,value)
    monkeypatch.setattr(op,'write_record',write)
    class Child:
        exitcode=None
        def __init__(self,**kw): self.job_id=kw['args'][2]
        def start(self):
            clock.seconds+=20.
            records.start_job(self.job_id)
            result=understand.describe_image(collections.read_image(row['item_id']),legacy_root=legacy)
            records.finish_job(self.job_id,result)
            self.exitcode=0
        def join(self,timeout=None): clock.seconds+=1.
        def is_alive(self): return False
        def close(self): clock.seconds+=2.
    monkeypatch.setattr(op,'_process',lambda **kw:Child(**kw))
    receipt={'started':0.,'model_seconds':0.,'calls_started':0}
    op._execute_slot(records,collections,row,manifest,root,receipt)
    assert receipt['calls_started']==(0 if slow_dispatch else 1)
    assert receipt['model_seconds']==(0. if slow_dispatch else 21.)
    timing=op.read_record(root/'timing/slot-01.json')
    if slow_dispatch:
        assert receipt['calls_started']==0 and receipt['model_seconds']==0.
        assert row['error']=='budget_exhausted' and timing['cold_seconds'] is None
    else:
        assert receipt['model_seconds']==21. and receipt['calls_started']==1
        assert timing['preparation_seconds']==10. and timing['cold_seconds']==21.
        assert timing['drain_seconds']==2. and timing['wall_seconds']==33.
        assert timing['adapter_seconds']==1.


def test_partial_control_finalizes_all_rows_without_pending(prepared,monkeypatch):
    def interrupted(**kwargs): raise KeyboardInterrupt('SECRET')
    monkeypatch.setattr(op,'_process',interrupted)
    with pytest.raises(KeyboardInterrupt): run(prepared)
    rows=op.read_record(prepared[1]/'rows.json')
    assert len(rows)==18 and all(r['status']!='pending' for r in rows)


def test_control_during_child_cleanup_drains_then_stops_without_advance(prepared,monkeypatch):
    process=op._process
    def interrupted_close(**kwargs):
        child=process(**kwargs)
        def close(): raise KeyboardInterrupt('SECRET cleanup detail')
        child.close=close
        return child
    monkeypatch.setattr(op,'_process',interrupted_close)
    with pytest.raises(KeyboardInterrupt) as error: run(prepared)
    assert error.value.args==() and error.value.__context__ is None
    assert prepared[3]==['original']
    rows=op.read_record(prepared[1]/'rows.json')
    assert len(rows)==18 and sum(r['status']=='unattempted' for r in rows)==17
    assert (prepared[1]/'assessment/baseline-packet.json').is_file()


def test_deadline_drain_marks_failed_without_retry(prepared,monkeypatch):
    child_calls=[]
    class Child:
        exitcode=None
        live=False
        def start(self): self.live=True
        def join(self,timeout=None): child_calls.append(('join',timeout))
        def is_alive(self): return self.live
        def terminate(self): self.live=False; self.exitcode=-15; child_calls.append('terminate')
        def close(self): child_calls.append('close')
    monkeypatch.setattr(op,'_process',lambda **kw:Child())
    receipt=run(prepared)
    assert receipt['calls_started']==6
    assert child_calls.count('terminate')==6 and child_calls.count('close')==6
    assert op.read_record(prepared[1]/'rows.json')[0]['error']=='deadline_exceeded'


@pytest.mark.parametrize('change', ['idle','busy','unknown','control','publication'])
def test_actual_lifecycle_context_uses_owned_primitives_no_real_app(tmp_path,monkeypatch,change):
    # No sockets/processes: only the new lifecycle control flow is exercised.
    workspace=tmp_path/'app'; workspace.mkdir(mode=0o700)
    root=tmp_path/'evidence'; root.mkdir(mode=0o700)
    instance={'pid':77}; owner=SimpleNamespace(pid=77,package_root=tmp_path)
    receipt={'started':op.time.monotonic(),'calls_started':0,'model_seconds':0.,'error':None}
    events=[]
    @contextmanager
    def locked(path,**kw):
        events.append(('lock',path.name)); yield; events.append(('unlock',path.name))
    monkeypatch.setattr(op.launcher,'locked',locked)
    monkeypatch.setattr(op.launcher,'read_instance',lambda _:instance)
    monkeypatch.setattr(op.prior,'_owned_identity',lambda *a:'expected')
    monkeypatch.setattr(op.prior,'_observe_owner',lambda _: 'wrong' if change=='unknown' else 'expected')
    def idle(*args):
        events.append('idle')
        if change=='busy': raise op.ComparisonError('busy')
    monkeypatch.setattr(op.prior,'_assert_idle',idle)
    monkeypatch.setattr(op.prior,'_app_request',lambda *a,**kw:events.append('shutdown'))
    monkeypatch.setattr(op.prior,'_wait_app_exit',lambda *a:events.append('drain') or True)
    monkeypatch.setattr(op.prior,'_restore_app',lambda *a:events.append('restore'))
    def finalize(*args):
        events.append('finalize')
        if change=='publication': raise OSError('SECRET')
    monkeypatch.setattr(op,'_finalize',finalize)
    expected=KeyboardInterrupt if change=='control' else op.ComparisonError
    def exercise():
        with op.exclusive_run_lifecycle(workspace,tmp_path,owner,receipt,root,{'source_sha256s':{}},[]):
            events.append('execute')
            if change=='control': raise KeyboardInterrupt('SECRET')
    if change=='idle': exercise()
    else:
        with pytest.raises(expected): exercise()
    if change in ('busy','unknown'):
        assert 'shutdown' not in events and 'execute' not in events and 'restore' not in events
    else:
        assert events.index('shutdown')<events.index('drain')<events.index('execute')
        assert events.index('restore')<events.index('finalize')
    assert events.index('finalize')<events.index(('unlock','.app-launch.lock'))


@pytest.mark.parametrize('size,code', [(65537,'record_limit')])
def test_record_bounds_no_clipping(tmp_path,monkeypatch,size,code):
    tmp_path.chmod(0o700)
    monkeypatch.setattr(op.shutil,'disk_usage',lambda _:SimpleNamespace(free=40*1024**3))
    with pytest.raises(op.ComparisonError) as error:
        op.write_record(tmp_path,'rows.json',{'text':'x'*size})
    assert error.value.code==code and not (tmp_path/'rows.json').exists()
