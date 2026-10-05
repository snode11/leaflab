"""Generated evidence only: no historical result or model execution."""
import copy
import importlib.util
import itertools
import json
from fractions import Fraction
from pathlib import Path

import pytest

HELPER = Path(__file__).parents[2] / 'scripts/analysis/second_opinion_feasibility.py'
spec = importlib.util.spec_from_file_location('second_opinion', HELPER)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
E, L, M = ('early_blight', 'late_blight', 'leaf_mold')


def six_rows():
    specialists = [E, L, E, E, L, L]
    vlms = [E, E, L, None, L, None]
    statuses = ['valid', 'valid', 'valid', 'invalid', 'valid', 'error']
    return tuple(dict(image_id=str(i), image_sha256='a'*64, group_id=str(i),
                      source_id='plantcity', split='external', label_id=E,
                      specialist_condition='compact', specialist_predicted_label=s,
                      specialist_scores=None, vlm_condition='qwen_pretrained',
                      vlm_status=status, vlm_predicted_label=v)
                 for i, (s, v, status) in enumerate(zip(specialists, vlms, statuses)))


def test_six_row_raw_fallback_and_oracle():
    result = audit.summarize_pair(six_rows())
    raw, fallback = result['raw'], result['fallback']
    assert raw['cases'] == dict(both_correct=1, help=1, harm=2, neither=2)
    assert raw['specialist']['correct'] == 3
    assert raw['vlm']['correct'] == 2
    assert fallback['vlm']['correct'] == 3
    assert fallback['cases'] == dict(both_correct=2, help=1, harm=1, neither=2)
    assert fallback['fallback_attempts'] == 2
    assert raw['budgets'][-1]['oracle_correct'] == 4
    assert raw['budgets'][0]['random_expected_correct']['value'] == 3
    assert raw['budgets'][-1]['random_expected_correct']['value'] == 2


@pytest.mark.parametrize('fallback', [False, True])
@pytest.mark.parametrize('k', range(7))
def test_exact_k_expectation_against_enumeration(k, fallback):
    rows = six_rows()
    s = [r['specialist_predicted_label'] == E for r in rows]
    v = [r['vlm_predicted_label'] == E if r['vlm_status'] == 'valid'
         else (s[i] if fallback else False) for i, r in enumerate(rows)]
    totals = [sum(v[i] if i in picked else s[i] for i in range(6))
              for picked in itertools.combinations(range(6), k)]
    help_n = sum(not a and b for a, b in zip(s, v))
    harm_n = sum(a and not b for a, b in zip(s, v))
    got = audit.budget_row(6, sum(s), help_n, harm_n, k)
    expected = Fraction(sum(totals), len(totals))
    assert got['random_expected_correct'] == dict(numerator=expected.numerator,
                                                 denominator=expected.denominator,
                                                 value=float(expected))
    assert got['oracle_correct'] == sum(s)+min(k, help_n)


def test_multilabel_confusion_metrics_and_order():
    rows = [dict(r) for r in six_rows()]
    truth = [E, E, L, L, M, M]
    pred = [E, L, L, E, M, None]
    for r, t, p in zip(rows, truth, pred):
        r.update(label_id=t, vlm_predicted_label=p,
                 vlm_status='valid' if p else 'invalid')
    got = audit.summarize_pair(tuple(rows))
    metric = got['raw']['vlm']
    assert metric['confusion_matrix'] == [[1, 1, 0, 0], [1, 1, 0, 0], [0, 0, 1, 1]]
    assert metric['macro_f1'] == pytest.approx((.5+.5+2/3)/3)
    assert metric['per_class'][M] == dict(support=2, tp=1, fp=0, fn=1,
                                         precision=1., recall=.5, f1=2/3)
    assert audit.summarize_pair(tuple(reversed(rows))) == got


@pytest.mark.parametrize('specialist,vlm,help_n,harm_n', [(E,E,0,0),(E,L,0,6),(L,E,6,0),(L,L,0,0)])
def test_extremes_and_null_denominators(specialist, vlm, help_n, harm_n):
    rows = tuple(dict(r, specialist_predicted_label=specialist,
                      vlm_predicted_label=vlm, vlm_status='valid') for r in six_rows())
    raw = audit.summarize_pair(rows)['raw']
    assert raw['cases']['help'] == help_n
    assert raw['cases']['harm'] == harm_n
    assert raw['help_per_specialist_error'] == (None if specialist == E else help_n/6)
    assert raw['harm_per_specialist_correct'] == (harm_n/6 if specialist == E else None)
    assert raw['vlm']['per_class'][M]['recall'] is None


def test_empty_refuses():
    with pytest.raises(audit.AuditError):
        audit.summarize_pair(())


def stream_fixture(kind='compact'):
    authority = [dict(image_id='sample', dataset_id='plantcity', group_id='group',
                      image_sha256='a'*64, label_id=E, split='external')]
    row = dict(authority[0], labels=[E,L,M], predicted_label=E, probabilities=[.8,.1,.1])
    if kind == 'compact':
        row.update(schema_version=1, method_id='leaf_cross_source_runtime_prediction_v1',
                   synthetic=False, arm='cross_source', seed=20260926,
                   checkpoint_sha256=audit.COMPACT_CHECKPOINT)
    elif kind == 'dino':
        row.update(arm='B', base_seed=20260926, actual_seed=20260926, fold=None, status='valid')
    else:
        row = {k:v for k,v in authority[0].items() if k != 'label_id'}
        row.update(schema_version=1, method_id='qwen_leaf_lora_v1', synthetic=False,
                   condition=kind, parser_version='qwen_leaf_exact_v1',
                   predicted_label=E, raw_text=E, status='valid')
    return authority, [row]


@pytest.mark.parametrize('kind', ['compact','dino','qwen_pretrained','qwen_lora'])
def test_stream_admission(kind):
    authority, rows = stream_fixture(kind)
    assert audit.validate_stream(authority, rows, kind)['sample'] == rows[0]


@pytest.mark.parametrize('field,value', [('label_id',L),('group_id','other'),('split','test'),
    ('image_sha256','b'*64),('dataset_id','imtiaz'),('seed',True),('arm','other'),
    ('synthetic',True),('labels',[L,E,M]),('checkpoint_sha256','b'*64),
    ('probabilities',[.5,.5,0]),('probabilities',[True,0,0]),
    ('probabilities',[float('nan'),0,0]),('probabilities',[float('inf'),0,0]),
    ('probabilities',[-.1,.6,.5]),('probabilities',[.1,.1,.1]),
    ('probabilities',[1,0]),('predicted_label',L),('schema_version',True)])
def test_compact_conflicts(field, value):
    authority, rows = stream_fixture()
    if value == [.5,.5,0]:
        rows[0]['predicted_label'] = L  # first-label tie must win
    rows[0][field] = value
    with pytest.raises(audit.AuditError):
        audit.validate_stream(authority, rows, 'compact')


@pytest.mark.parametrize('change', ['missing','duplicate','extra'])
def test_complete_join_required(change):
    authority, rows = stream_fixture()
    rows = [] if change == 'missing' else rows+[dict(rows[0], image_id='other' if change=='extra' else 'sample')]
    with pytest.raises(audit.AuditError):
        audit.validate_stream(authority, rows, 'compact')


@pytest.mark.parametrize('raw,status,label,accepted', [(E,'valid',E,True),
    (' '+E,'invalid',None,True),(' '+E,'valid',E,False),
    (E,'invalid',None,False),('', 'error',None,True),('', 'valid',E,False)])
def test_exact_qwen_parser(raw, status, label, accepted):
    authority, rows = stream_fixture('qwen_pretrained')
    rows[0].update(raw_text=raw,status=status,predicted_label=label)
    if accepted:
        audit.validate_stream(authority, rows, 'qwen_pretrained')
    else:
        with pytest.raises(audit.AuditError):
            audit.validate_stream(authority, rows, 'qwen_pretrained')


@pytest.mark.parametrize('raw', [b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}',b'\xff'])
def test_strict_json(raw):
    with pytest.raises(audit.AuditError):
        audit.decode_json(raw)


def test_safe_small_reader(tmp_path):
    path=tmp_path/'ok.json';path.write_text('{}')
    assert audit.read_small(path) == b'{}'
    link=tmp_path/'link.json';link.symlink_to(path)
    with pytest.raises(audit.AuditError):audit.read_small(link)
    with pytest.raises(audit.AuditError):audit.read_small(tmp_path)


def test_render_publish_determinism_and_no_overwrite(tmp_path):
    rows=six_rows(); summary={'example':audit.summarize_pair(rows)}
    payloads=audit.render_outputs({'work_date':'2026-10-04'},rows,summary,{'generated_tests':'fixture'})
    assert set(payloads)=={'admission.json','paired_rows.jsonl','summary.json','report.md','verification.json'}
    assert payloads==audit.render_outputs({'work_date':'2026-10-04'},rows,summary,{'generated_tests':'fixture'})
    for name in ('one','two'):audit.publish_outputs(tmp_path/name,payloads)
    assert {p.name:p.read_bytes() for p in (tmp_path/'one').iterdir()}==payloads
    with pytest.raises(audit.AuditError):audit.publish_outputs(tmp_path/'one',payloads)
    receipt=json.loads(payloads['verification.json'])
    for name,entry in receipt['output_hashes'].items():
        assert entry['sha256']==audit.sha256(payloads[name])


def test_small_receipt_reader_binds_bytes_and_rejects_digest(tmp_path):
    path=tmp_path/'receipt.json';path.write_text('{"schema_version":1}')
    reader=audit.Evidence(tmp_path)
    assert reader.load('receipt.json',audit.sha256(path.read_bytes())) == {'schema_version':1}
    assert reader.records[0]['bytes']==path.stat().st_size
    with pytest.raises(audit.AuditError): reader.load('receipt.json','b'*64)
    with pytest.raises(audit.AuditError): reader.load('../outside.json')


def test_bound_qwen_bundle(tmp_path):
    authority,rows=stream_fixture('qwen_pretrained')
    metadata=dict(model_id=audit.QWEN_MODEL,model_revision=audit.QWEN_REVISION,
                  parser_version='qwen_leaf_exact_v1',prompt_sha256=audit.PROMPT,
                  snapshot_sha256=audit.SNAPSHOT,labels=[E,L,M],schema_version=1,
                  method_id='qwen_leaf_lora_v1',synthetic=False,condition='qwen_pretrained',
                  adapter_sha256=None,checkpoint_sha256=None)
    audit.validate_qwen_binding(metadata,'qwen_pretrained')
    for field,value in [('prompt_sha256','b'*64),('model_revision','b'*40),
                        ('adapter_sha256','b'*64),('labels',[L,E,M]),('synthetic',True)]:
        with pytest.raises(audit.AuditError):
            audit.validate_qwen_binding(dict(metadata,**{field:value}),'qwen_pretrained')


def test_optional_absent_not_corrupt(tmp_path):
    assert audit.optional_state(tmp_path,('a.json','b.json')) == 'missing'
    (tmp_path/'a.json').write_text('{}')
    with pytest.raises(audit.AuditError):audit.optional_state(tmp_path,('a.json','b.json'))
    (tmp_path/'b.json').write_text('{}')
    assert audit.optional_state(tmp_path,('a.json','b.json')) == 'present'


def test_admission_before_accounting_and_publication(tmp_path,monkeypatch):
    monkeypatch.setattr(audit,'admit_inputs',lambda root: (_ for _ in ()).throw(audit.AuditError('bad pin')))
    monkeypatch.setattr(audit,'summarize_pair',lambda *args:pytest.fail('accounting before admission'))
    dest=tmp_path/'result'
    assert audit.main(['--input-root',str(tmp_path),'--output',str(dest),
        '--work-date','2026-10-04','--verification-evidence','{"focused":{"passed":1},"static":{"passed":true}}']) == 2
    assert not dest.exists()


def test_multisource_summary_and_reconciliation():
    rows=tuple(dict(r, pair_id='primary',pair_role='primary',source_id=source)
               for source in audit.SOURCES for r in six_rows())
    summary=audit.summarize_all(rows)
    assert summary['pairs']['primary']['pooled']['n'] == 18
    assert summary['pairs']['primary']['equal_source']['raw']['specialist_accuracy'] == .5
    expected={s:summary['pairs']['primary']['sources'][s]['raw']['specialist'] for s in audit.SOURCES}
    audit.reconcile_metrics(summary['pairs']['primary']['sources'],expected,'specialist')
    bad=copy.deepcopy(expected);bad['imtiaz']['correct']=999
    with pytest.raises(audit.AuditError):
        audit.reconcile_metrics(summary['pairs']['primary']['sources'],bad,'specialist')


def test_complete_report_is_not_placeholder():
    rows=tuple(dict(r,pair_id='primary',pair_role='primary') for r in six_rows())
    summary=audit.summarize_all(rows)
    text=audit.render_report({'work_date':'2026-10-04','omissions':[],'inputs':[]},summary)
    for term in ('plantcity','fallback','oracle','2026-10-04','Next handoff','Limitations'):
        assert term in text


def test_import_and_help_no_heavy_modules_or_socket(tmp_path):
    import subprocess
    import sys
    command = '''import builtins,runpy,socket,sys
real_import=builtins.__import__
def guarded(name,*a,**k):
    assert name.split('.')[0] not in {'torch','transformers','numpy','PIL','open_clip','openai'},name
    return real_import(name,*a,**k)
builtins.__import__=guarded
socket.socket=lambda *a,**k: (_ for _ in ()).throw(AssertionError('socket'))
sys.argv=[sys.argv[1],'--help']
runpy.run_path(sys.argv[0],run_name='__main__')
'''
    result=subprocess.run([sys.executable,'-B','-c',command,str(HELPER)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert '--input-root' in result.stdout


def generated_bundle(tmp_path, monkeypatch):
    """Real admission layout with small fake predictions, never historical data."""
    counts={'plantcity':1,'plantseg':1,'imtiaz':1}
    monkeypatch.setattr(audit,'COUNTS',counts)
    def save(relative,value,jsonl=False):
        path=tmp_path/relative;path.parent.mkdir(parents=True,exist_ok=True)
        raw=b''.join(audit.json_bytes(r) for r in value) if jsonl else audit.json_bytes(value)
        path.write_bytes(raw)
        return audit.sha256(raw)
    common=dict(schema_version=1,synthetic=False,labels=[E,L,M],source_cohort_sha256=audit.COHORT,
                workflow='automatic_leaf_whole_image_v1',input_kind='whole_image')
    items=[dict(image_id=s,dataset_id=s,group_id='target-'+s,image_sha256=str(i+1)*64,
                label_id=label,split='test' if s=='plantseg' else 'external',eligibility='leaf')
           for i,(s,label) in enumerate(zip(audit.SOURCES,(E,L,M)))]
    source=dict(common,items=[dict(image_id='source'+str(i),group_id='source'+str(i),
                image_sha256='source'+str(i),split='train' if i<580 else 'validation') for i in range(718)])
    target=dict(common,items=items)
    monkeypatch.setattr(audit,'SOURCE_ITEMS',audit.digest(sorted(source['items'],key=lambda r:r['image_id'])))
    monkeypatch.setattr(audit,'TARGET_ITEMS',audit.digest(sorted(items,key=lambda r:r['image_id'])))
    compact=[];qwen=[]
    for item in items:
        label=item['label_id'];index=(E,L,M).index(label)
        _, cr=stream_fixture();_,qr=stream_fixture('qwen_pretrained')
        cr[0].update({k:item[k] for k in audit.IDENTITY})
        cr[0].update(predicted_label=label,probabilities=[int(i==index) for i in range(3)])
        qr[0].update({k:item[k] for k in audit.IDENTITY if k!='label_id'})
        qr[0].update(predicted_label=label,raw_text=label)
        compact+=cr;qwen+=qr
    base=audit.Q+'/qwen_pretrained/'
    hashes={role:save(base+name,val,role=='predictions') for role,name,val in (
        ('source','source.json',source),('target','target.json',target),('predictions','predictions.jsonl',qwen))}
    binding=dict(schema_version=1,method_id='qwen_leaf_lora_v1',synthetic=False,condition='qwen_pretrained',
        labels=[E,L,M],model_id=audit.QWEN_MODEL,model_revision=audit.QWEN_REVISION,
        parser_version='qwen_leaf_exact_v1',prompt_sha256=audit.PROMPT,snapshot_sha256=audit.SNAPSHOT,
        adapter_sha256=None,checkpoint_sha256=None,code_sha256s={'fake.py':'a'*64},
        output_sha256=hashes['predictions'],source_manifest_sha256=hashes['source'],manifest_sha256=hashes['target'])
    hashes['binding']=save(base+'predictions.jsonl.binding.json',binding)
    manifest=dict(schema_version=1,synthetic=False,cohort_sha256=audit.COHORT,target_items_sha256=audit.TARGET_ITEMS,
        source_items_sha256=audit.SOURCE_ITEMS,included=[dict(condition='qwen_pretrained',
        files={role:'qwen_pretrained/'+name for role,name in [('source','source.json'),('target','target.json'),
            ('predictions','predictions.jsonl'),('binding','predictions.jsonl.binding.json')]},sha256=hashes,
        provenance={'verification':'generated fixture only'})])
    save(audit.Q+'/manifest.json',manifest)
    pred='results/predictions/cross_source.seed-20260926.jsonl'
    cbase=audit.D+'/comparator_members/'
    compact_hash=save(cbase+pred,compact,True)
    receipt=dict(schema_version=1,synthetic=False,complete=True,arm='cross_source',seed=20260926,
        method_id='leaf_cross_source_runtime_prediction_v1',checkpoint_sha256=audit.COMPACT_CHECKPOINT,
        output_sha256=compact_hash,target_items_sha256=audit.TARGET_ITEMS,source_items_sha256=audit.SOURCE_ITEMS,
        cohort_sha256=audit.COHORT,labels=[E,L,M],images=3,code_sha256s={'fake.py':'a'*64},environment={'fake':True},
        source_manifest_sha256=save(cbase+'inputs/source.json',source),
        target_manifest_sha256=save(cbase+'inputs/heldout.json',target))
    receipt_hash=save(cbase+pred+'.receipt.json',receipt)
    expected={s:dict(correct=1,accuracy=1.,macro_f1=None) for s in audit.SOURCES}
    reference=dict(lineage={'cross_source.seed-20260926':receipt},
        member_sha256={pred:compact_hash,pred+'.receipt.json':receipt_hash},
        metrics={'cross_source.seed-20260926':expected,'qwen_pretrained':expected},inherited_archive_sha256='a'*64)
    save(audit.D+'/comparator_audit.json',reference)
    monkeypatch.setattr(audit,'PREDICTION_PINS',dict(audit.PREDICTION_PINS,compact=compact_hash,qwen_pretrained=hashes['predictions']))
    monkeypatch.setattr(audit,'QWEN_BINDING_PINS',dict(audit.QWEN_BINDING_PINS,qwen_pretrained=hashes['binding']))
    return target


def test_generated_full_admission_and_cli_no_network(tmp_path,monkeypatch):
    import builtins
    import socket
    generated_bundle(tmp_path,monkeypatch)
    original=builtins.__import__
    def guard(name,*args,**kwargs):
        assert name.split('.')[0] not in {'torch','transformers','numpy','PIL','openai','open_clip'}
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guard)
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('network'))
    before={str(p.relative_to(tmp_path)):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    admission,rows=audit.admit_inputs(tmp_path)
    assert len(rows)==3 and len(admission['omissions'])==2
    dest=tmp_path/'output'
    args=['--input-root',str(tmp_path),'--output',str(dest),'--work-date','2026-10-04',
          '--verification-evidence','{"focused":{"passed":1},"static":{"passed":true}}']
    assert audit.main(args)==0
    assert set(p.name for p in dest.iterdir())==set(audit.FILES)
    for name,raw in before.items():assert (tmp_path/name).read_bytes()==raw
    assert audit.main(args)==2


@pytest.mark.parametrize('relative',[
    audit.Q+'/qwen_pretrained/predictions.jsonl',
    audit.Q+'/qwen_pretrained/target.json',
    audit.Q+'/qwen_pretrained/predictions.jsonl.binding.json',
    audit.D+'/comparator_members/results/predictions/cross_source.seed-20260926.jsonl.receipt.json'])
def test_generated_tamper_refuses_before_output(tmp_path,monkeypatch,relative):
    generated_bundle(tmp_path,monkeypatch)
    path=tmp_path/relative;path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(audit.AuditError):audit.admit_inputs(tmp_path)
    assert not (tmp_path/'output').exists()


def test_overflow_json_refuses():
    with pytest.raises(audit.AuditError):audit.decode_json(b'{"value":1e999}')


def test_reader_midread_mutation_refuses(tmp_path,monkeypatch):
    path=tmp_path/'small.json';path.write_text('{"a":1}')
    original=audit.os.read
    def mutate(fd,n):
        raw=original(fd,n)
        if raw:path.write_text('{"a":2}')
        return raw
    monkeypatch.setattr(audit.os,'read',mutate)
    with pytest.raises(audit.AuditError):audit.read_small(path)


def generated_dino(tmp_path,monkeypatch,target):
    files={}
    def save(name,value,jsonl=False):
        path=tmp_path/audit.D/'members'/name;path.parent.mkdir(parents=True,exist_ok=True)
        raw=b''.join(audit.json_bytes(r) for r in value) if jsonl else audit.json_bytes(value)
        path.write_bytes(raw);files[name]=audit.sha256(raw)
        return files[name]
    authority={'fixture':'authority'}
    prepared={'authority':authority,'comparison':target}
    fit=dict(complete=True,engineering=False,arm='B',fold=None,base_seed=20260926,actual_seed=20260926,
        stage='final',labels=[E,L,M],authority_sha256=audit.digest(authority),
        outputs={'adapted.pt':audit.DINO_CHECKPOINT},producer_sha256={'fake.py':'a'*64},recipe={},preprocess_identity={})
    fit_sha=save('jobs/final-20260926-B/receipt.json',fit)
    seal=dict(authority_sha256=audit.digest(authority),comparison_sha256=audit.digest(target),
        finals={'final-20260926-B':dict(receipt_sha256=fit_sha,outputs=fit['outputs'])})
    save('final_seal.json',seal);save('inputs/prepared.json',prepared);save('inputs/retained/comparison.json',target)
    rows=[]
    for item in target['items']:
        _,dr=stream_fixture('dino');dr[0].update({k:item[k] for k in audit.IDENTITY})
        dr[0].update(predicted_label=item['label_id'],probabilities=[int(l==item['label_id']) for l in (E,L,M)])
        rows+=dr
    pred_sha=save('jobs/predict-20260926-B/predictions.jsonl',rows,True)
    receipt=dict(schema_version=1,complete=True,engineering=False,arm='B',fold=None,base_seed=20260926,
        actual_seed=20260926,method='leaf_dino_followup_v1',stage='predict',labels=[E,L,M],
        checkpoint_sha256=audit.DINO_CHECKPOINT,n_predictions=3,outputs={'predictions.jsonl':pred_sha},
        fit_receipt_sha256=fit_sha,final_seal_sha256=audit.digest(seal),authority_sha256=audit.digest(authority),
        comparison_sha256=audit.digest(target),producer_sha256=fit['producer_sha256'],
        prediction_image_ids=sorted(r['image_id'] for r in target['items']))
    save('jobs/predict-20260926-B/receipt.json',receipt)
    (tmp_path/audit.D/'provenance.json').write_bytes(audit.json_bytes(dict(small_member_sha256=files,inherited_archive_sha256='b'*64)))
    (tmp_path/audit.D/'comparison_audit.json').write_bytes(audit.json_bytes(dict(metrics={'B-20260926':{s:dict(correct=1,accuracy=1.,macro_f1=None) for s in audit.SOURCES}})))
    monkeypatch.setattr(audit,'PREDICTION_PINS',dict(audit.PREDICTION_PINS,dino=pred_sha))


def test_generated_dino_chain_and_exact_join(tmp_path,monkeypatch):
    target=generated_bundle(tmp_path,monkeypatch)
    generated_dino(tmp_path,monkeypatch,target)
    admission,rows=audit.admit_inputs(tmp_path)
    assert admission['pairs']==['primary','secondary']
    assert len(rows)==6
    path=tmp_path/audit.D/'members/final_seal.json'
    value=json.loads(path.read_bytes());value['finals']['final-20260926-B']['outputs']['adapted.pt']='e'*64
    path.write_bytes(audit.json_bytes(value))
    with pytest.raises(audit.AuditError):audit.admit_inputs(tmp_path)


def test_exact_probability_tolerances():
    for kind,epsilon,allowed in [('compact',5e-6,True),('compact',2e-5,False),('dino',5e-7,True),('dino',5e-6,False)]:
        authority,rows=stream_fixture(kind);rows[0]['probabilities'][0]+=epsilon
        if allowed:audit.validate_stream(authority,rows,kind)
        else:
            with pytest.raises(audit.AuditError):audit.validate_stream(authority,rows,kind)
