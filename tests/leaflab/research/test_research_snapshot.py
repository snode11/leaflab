"""Generated retained-record contracts; never load scientific/model assets."""
import json
import os
from pathlib import Path

import pytest
from research_fixtures import (write_research_fixture, mutate_record, read_record,
                               write_record, path_for, CONDITIONS)


def test_exact_rational_transport_and_strict_decode():
    from leaflab.research.catalog import decode_record, transport_rational, resolve_pointer
    assert transport_rational({'numerator':9007199254740993,
                               'denominator':90071992547409930}) == {
        'kind':'rational','numerator':'9007199254740993','denominator':'90071992547409930'}
    assert transport_rational({'numerator':-1,'denominator':3}, signed=True)['numerator'] == '-1'
    for value in ({'numerator':True,'denominator':1}, {'numerator':1,'denominator':0},
                  {'numerator':2,'denominator':1}, {'numerator':-1,'denominator':3}):
        with pytest.raises(ValueError): transport_rational(value)
    for raw in (b'{"a":{"x":1,"x":2}}', b'{"a":NaN}', b'{"a":1e999}', b'[]',
                b'{"a":'+b'['*65+b'0'+b']'*65+b'}'):
        with pytest.raises(ValueError): decode_record(raw)
    assert resolve_pointer({'a/b':{'~x':[7]}}, '/a~1b/~0x/0') == 7
    for pointer in ('/a~2b','/a~1b/~0x/00','/a~1b/~0x/-1','relative'):
        with pytest.raises((ValueError,KeyError)): resolve_pointer({'a/b':{'~x':[7]}}, pointer)


def test_registry_and_bounded_regular_read(tmp_path):
    from leaflab.research.catalog import RECORDS, DOCUMENTS, read_allowed
    assert len(RECORDS) == 18 and len(DOCUMENTS) == 3
    path = tmp_path/'outputs/reports/2026-09-27_leaf_core_comparison.json'
    path.parent.mkdir(parents=True)
    path.write_bytes(b'{}')
    assert read_allowed(tmp_path, 'core') == b'{}'
    with pytest.raises(ValueError): read_allowed(tmp_path, '../core')
    path.write_bytes(b' '*(256*1024+1))
    with pytest.raises(ValueError): read_allowed(tmp_path, 'core')


@pytest.mark.parametrize('kind',['symlink','ancestor','directory','fifo','hardlink'])
def test_unsafe_record_is_refused(tmp_path, kind):
    from leaflab.research.catalog import read_allowed
    path = tmp_path/'outputs/reports/2026-09-27_leaf_core_comparison.json'
    path.parent.mkdir(parents=True)
    other = tmp_path/'other'; other.write_bytes(b'{}')
    if kind == 'symlink': path.symlink_to(other)
    elif kind == 'directory': path.mkdir()
    elif kind == 'fifo': os.mkfifo(path)
    elif kind == 'hardlink': os.link(other,path)
    else:
        path.parent.rmdir(); path.parent.symlink_to(tmp_path,target_is_directory=True)
    with pytest.raises((OSError,ValueError)): read_allowed(tmp_path,'core')


def test_missing_sections_are_independent_and_closed(tmp_path):
    from leaflab.research.snapshot import build_research_snapshot
    value = build_research_snapshot(tmp_path)
    assert set(value) == {'schema_version','read_only','comparison','checkpoints','timing',
                          'source_studies','documents','limitations'}
    assert value['comparison'] == {'status':'unavailable','reason_code':'missing_evidence','data':None}
    assert value['source_studies']['patch']['status'] == 'unavailable'
    assert str(tmp_path) not in json.dumps(value)


def test_exact_coverage_and_independent_patch_failure(tmp_path):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    first = build_research_snapshot(tmp_path)
    panels = first['comparison']['data']['datasets']
    assert [p['dataset_id'] for p in panels] == ['plantcity','plantseg','imtiaz']
    assert [p['n_images'] for p in panels] == [842,39,59]
    for panel in panels:
        assert [r['condition_id'] for r in panel['rows']] == CONDITIONS
    assert panels[0]['rows'][4]['accuracy_sample_sd_fraction'] is None
    assert panels[0]['rows'][0]['seeds'] == [20260926,20260927,20260928]
    assert panels[0]['rows'][13]['seeds'] == [20260926,20261026,20261126]
    for key in ('compact','dino_b'):
        assert len(first['checkpoints'][key]['data']['metrics']) == 3
    for key in ('dino_b','compact_classifier','compact_application'):
        assert first['timing'][key]['status'] == 'available'
    for key in ('anchored_dino','geometry','patch','second_opinion'):
        assert first['source_studies'][key]['status'] == 'available', (key,first['source_studies'][key])
    patch = first['source_studies']['patch']['data']
    delta = next(m for m in patch['metrics'] if m['unit']=='fraction_delta')
    assert delta['value']['numerator'] == '-9007199254740993'
    assert delta['by_base'][0]['value']['denominator'] == '90071992547409930'
    second = first['source_studies']['second_opinion']['data']
    assert len(second['references']) == 15
    assert second['execution_evidence']['basis'] == 'separate_retained_completion_records'
    assert '/campaign/writer_completion_confirmed' in json.dumps(second['execution_evidence'])
    assert 'SECRET' not in json.dumps(first)
    path_for(tmp_path,'patch_gate').unlink()
    later = build_research_snapshot(tmp_path)
    assert later['source_studies']['patch']['status'] == 'unavailable'
    assert later['comparison'] == first['comparison']
    assert later['timing'] == first['timing']


@pytest.mark.parametrize('mutation', ['schema','label','support','count','bool_count','aggregation',
                                    'units','missing','duplicate','order','source','pointer','family','digest'])
def test_comparison_tamper_refuses_whole_section(tmp_path, mutation):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    def change(c):
        row = c['rows'][0]
        if mutation=='schema': c['schema_version']=True
        elif mutation=='label': c['labels'].reverse()
        elif mutation=='support': c['datasets']['imtiaz']['class_support']=[36,21,2]
        elif mutation=='count': row['n_images']=841
        elif mutation=='bool_count': row['n_images']=True
        elif mutation=='aggregation': row['aggregation']='single_retained_condition'
        elif mutation=='units': c['metric_definitions']['units']='percent'
        elif mutation=='missing': c['rows'].pop()
        elif mutation=='duplicate': c['rows'][1]=c['rows'][0]
        elif mutation=='order': c['rows'][0],c['rows'][1]=c['rows'][1],c['rows'][0]
        elif mutation=='source': c['sources']['comparison']['path']='/private/SECRET'
        elif mutation=='digest': c['sources']['comparison']['sha256']='f'*64
        else:
            row['bindings']['accuracy']['pointer'] = ('/absent' if mutation=='pointer' else
                '/dataset_panels/plantcity/three_seed_summary/finetune/accuracy/mean')
    mutate_record(tmp_path,'core',change)
    value = build_research_snapshot(tmp_path)
    assert value['comparison']['status'] == 'unavailable'
    assert value['comparison']['data'] is None
    assert value['source_studies']['patch']['status'] == 'available'


@pytest.mark.parametrize('record,mutation,section,key', [
    ('core',lambda c:c['primary_checkpoints']['compact'].__setitem__('seed',20260927),'checkpoints','compact'),
    ('core',lambda c:c['timing']['dino_b'].__setitem__('cold_restore_seconds',99.0),'timing','dino_b'),
    ('geometry_complete',lambda c:c.__setitem__('source_gate_sha256','f'*64),'source_studies','geometry'),
    ('patch_backup',lambda c:c.__setitem__('verified',False),'source_studies','patch'),
    ('second_opinion',lambda c:c['campaign'].__setitem__('writer_completion_confirmed',True),'source_studies','second_opinion'),
    ('second_opinion',lambda c:c['independent_closeout'].__setitem__('writer_completion_confirmed',False),'source_studies','second_opinion'),
    ('second_opinion',lambda c:c['independent_closeout'].__setitem__('native_exit_code',False),'source_studies','second_opinion'),
    ('second_opinion',lambda c:c['reference_details'][0].__setitem__('budget',0.4),'source_studies','second_opinion'),
])
def test_section_conflicts_remain_local(tmp_path,record,mutation,section,key):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    mutate_record(tmp_path,record,mutation)
    value = build_research_snapshot(tmp_path)
    assert value[section][key]['status'] == 'unavailable'
    assert value['comparison']['status'] == 'available'


@pytest.mark.parametrize('kind',['replace_leaf','modify_leaf','replace_parent'])
def test_read_time_identity_change_refused(tmp_path,monkeypatch,kind):
    from leaflab.research.catalog import read_allowed
    path=tmp_path/'outputs/reports/2026-09-27_leaf_core_comparison.json'
    path.parent.mkdir(parents=True); path.write_bytes(b'{}')
    original=os.read; changed=False
    def racing_read(fd,size):
        nonlocal changed
        data=original(fd,size)
        if not changed:
            changed=True
            if kind=='replace_parent':
                path.parent.rename(path.parent.with_name('old-reports'))
                path.parent.mkdir(); path.write_bytes(b'{}')
            elif kind=='replace_leaf':
                path.rename(path.with_suffix('.old')); path.write_bytes(b'{}')
            else: path.write_bytes(b'[]')
        return data
    monkeypatch.setattr(os,'read',racing_read)
    with pytest.raises(PermissionError): read_allowed(tmp_path,'core')
    assert path.exists()  # The reader never deletes, repairs or follows the substitute.


def test_signed_1024_magnitude_digits_preserved():
    from leaflab.research.catalog import transport_rational
    denominator=10**1023
    value=transport_rational({'numerator':-denominator,'denominator':denominator},signed=True)
    assert len(value['numerator'])==1025 and len(value['denominator'])==1024
    with pytest.raises(ValueError):
        transport_rational({'numerator':0,'denominator':10**1024})


@pytest.mark.parametrize('record,raw,reason',[
    ('core',b'{"schema_version":1,"schema_version":1}','invalid_evidence'),
    ('core',b'{"x":Infinity}','invalid_evidence'),
    ('core',b'{"x":'+b'['*65+b'0'+b']'*65+b'}','invalid_evidence'),
    ('core',b' '*(256*1024+1),'oversize_evidence'),
])
def test_malformed_bytes_fail_closed_without_fallback(tmp_path,record,raw,reason):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path); path_for(tmp_path,record).write_bytes(raw)
    value=build_research_snapshot(tmp_path)
    assert value['comparison']==dict(status='unavailable',reason_code=reason,data=None)
    assert value['source_studies']['geometry']['status']=='available'


@pytest.mark.parametrize('key',['ok','remaining','unknown'])
def test_independent_cleanup_contract_refused(tmp_path,key):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    def edit(c): c['independent_closeout']['cleanup'][key]=None
    mutate_record(tmp_path,'second_opinion',edit)
    value=build_research_snapshot(tmp_path)
    assert value['source_studies']['second_opinion']['data'] is None
    assert value['comparison']['status']=='available'


@pytest.mark.parametrize('case',['value','bool_count','missing_binding','individual','wrong_source'])
def test_original_source_binding_agreement(tmp_path,case):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    if case=='value':
        mutate_record(tmp_path,'comparison',lambda c:c['dataset_panels']['plantcity']['three_seed_summary']
                      ['cross_source']['accuracy'].__setitem__('mean',0.75),rebind=True)
    else:
        def edit(c):
            row=c['rows'][13]
            if case=='bool_count': row['correct_by_seed'][0]=False
            elif case=='missing_binding': row['bindings'].pop('accuracy')
            elif case=='individual': row['correct_by_seed'][0]=1
            else: row['bindings']['accuracy']['source']='presentation'
        mutate_record(tmp_path,'core',edit)
    value=build_research_snapshot(tmp_path)
    assert value['comparison']['status']=='unavailable'
    assert value['source_studies']['second_opinion']['status']=='available'


def test_closed_snapshot_omits_private_source_fields_and_uses_registry_reads(tmp_path,monkeypatch):
    from leaflab.research import snapshot
    from leaflab.research.catalog import RECORDS
    write_research_fixture(tmp_path)
    for record in ('core','geometry_audit','second_opinion'):
        mutate_record(tmp_path,record,lambda c:c.update(private='/private/SECRET',operator='SECRET'))
    seen=[]; reader=snapshot.read_allowed
    def bounded(root,record_id):
        assert record_id in RECORDS
        seen.append(record_id)
        return reader(root,record_id)
    monkeypatch.setattr(snapshot,'read_allowed',bounded)
    value=snapshot.build_research_snapshot(tmp_path)
    assert 'SECRET' not in json.dumps(value)
    assert value['comparison']['status']=='available'
    assert len(seen)==len(set(seen))
    row=value['comparison']['data']['datasets'][0]['rows'][0]
    assert set(row)=={'condition_id','label','aggregation','n_images','seeds','correct','valid',
                     'correct_by_seed','valid_by_seed','accuracy_fraction','macro_f1_fraction',
                     'accuracy_sample_sd_fraction','macro_f1_sample_sd_fraction','evidence'}
    for card in value['source_studies'].values():
        assert set(card)=={'status','reason_code','data'}
        assert set(card['data'])=={'title','mechanism','control','population','recorded_status','adoption',
                                  'execution_evidence','metrics','rules','references','uncertainty','limitations','evidence'}


def test_generated_study_missing_or_bad_rational_refuses_only_card(tmp_path):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    def edit(c): c['summaries']['patch_mean_cls']['accuracy']['mean']['denominator']=0
    mutate_record(tmp_path,'patch_gate',edit)
    # Update the generated complete digest so this reaches rational validation.
    import hashlib
    mutate_record(tmp_path,'patch_complete',lambda c:c.__setitem__('source_gate_sha256',
                  hashlib.sha256(path_for(tmp_path,'patch_gate').read_bytes()).hexdigest()))
    value=build_research_snapshot(tmp_path)
    assert value['source_studies']['patch']['reason_code']=='invalid_evidence'
    assert value['source_studies']['geometry']['status']=='available'


@pytest.mark.parametrize('raw',[b'\xff',b'bad\x00bytes',b'/private/SECRET'])
def test_document_is_bounded_text_not_private_payload(tmp_path,raw):
    from leaflab.research.snapshot import read_research_document
    write_research_fixture(tmp_path); path_for(tmp_path,'core-narrative').write_bytes(raw)
    with pytest.raises((ValueError,UnicodeError)): read_research_document(tmp_path,'core-narrative')


@pytest.mark.parametrize('index,field,expected',[
    (0,'correct',None),(0,'valid',None),(13,'correct',None),(13,'valid',None),
    (4,'correct_by_seed',None),(4,'valid_by_seed',None),(4,'seeds',None),
    (8,'correct_by_seed',None),(8,'valid_by_seed',None),(8,'seeds',[20260921]),
])
def test_review_closed_row_variants_ignore_inapplicable_fields(tmp_path,index,field,expected):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    mutate_record(tmp_path,'core',lambda c:c['rows'][index].__setitem__(
        field,{'operator':'/private/SECRET'}))
    value=build_research_snapshot(tmp_path)
    assert value['comparison']['status']=='available'
    row=value['comparison']['data']['datasets'][0]['rows'][index]
    assert row[field]==expected
    assert 'SECRET' not in json.dumps(value)


@pytest.mark.parametrize('card,source,field',[
    ('dino_b','cpu_b','environment'),('dino_b','cpu_b','hardware'),
    ('compact_classifier','cpu_compact','environment'),
    ('compact_application','app_compact','environment'),
    ('compact_application','app_compact','model'),
])
@pytest.mark.parametrize('malformed',[[],None,'not a mapping'])
def test_review_timing_mapping_shapes_refuse_only_the_card(tmp_path,card,source,field,malformed):
    from leaflab.research.snapshot import build_research_snapshot
    write_research_fixture(tmp_path)
    before=build_research_snapshot(tmp_path)
    mutate_record(tmp_path,source,lambda c:c.__setitem__(field,malformed),rebind=True)
    altered=read_record(tmp_path,source)
    mutate_record(tmp_path,'core',lambda c:c['timing'].__setitem__(card,altered))
    after=build_research_snapshot(tmp_path)
    assert after['timing'][card]==dict(status='unavailable',reason_code='invalid_evidence',data=None)
    assert after['comparison']==before['comparison']
    assert after['source_studies']==before['source_studies']
    for other in ('dino_b','compact_classifier','compact_application'):
        if other!=card: assert after['timing'][other]==before['timing'][other]
