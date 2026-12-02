"""Metadata-only invented panel; no real selection or image access."""
import copy
import hashlib

import pytest

from leaflab.assistant import image_audit_panel as panel
from leaflab.assistant.image_audit_contract import AuditError


def membership():
    rows = [dict(item_id=f'{i+1:032x}', original_sha256=f'{i+1:064x}', group_id=f'group-{i}',
        source_image_id=f'image-{i}', source_record_ref=f'source.json#/items/{i}',
        original_relative_path=f'images/{i}.jpg', collection_id='source', split='train', eligibility='leaf')
        for i in range(7)]
    rows.append(dict(rows[0], item_id='f'*32, source_image_id='image-duplicate',
                     source_record_ref='source.json#/items/7', original_relative_path='images/duplicate.jpg'))
    return rows


def authorities():
    return [dict(path='source.json',sha256='a'*64,function='source',read_status='authenticated'),
            dict(path='membership.json',sha256='b'*64,function='membership',read_status='authenticated'),
            dict(path='exposure.json',sha256='c'*64,function='exposure',read_status='authenticated')]


def exclusions():
    return [dict(group_id='group-1',reasons=['prior_caption'],evidence_refs=['exposure.json'])]


def make(rows=None, excluded=None):
    return panel.freeze_panel(membership=membership() if rows is None else rows,
        authority_records=authorities(), exclusions=exclusions() if excluded is None else excluded,
        exposure_limits=['Prior organ inspection; unknown undocumented viewing.'])


def test_duplicate_sha_same_group_retained_exact_ids_and_order():
    rows = membership()
    frozen = make(rows)
    assert frozen==make(list(reversed(rows)))
    assert frozen['membership_binding']['source_count']==8
    assert [r['case_id'] for r in frozen['selected_cases']]==[f'a{i:02d}' for i in range(1,7)]
    by_group = {r['group_id']:r for r in frozen['selected_cases']}
    assert by_group['group-0']['item_id']=='0'*31+'1'
    assert by_group['group-0']['source_image_id']=='image-0'
    expected = sorted((f'group-{i}' for i in range(7) if i!=1), key=lambda g:(
        hashlib.sha256(('image-audit-panel-v1\n'+g).encode()).hexdigest(),g))
    assert [r['group_id'] for r in frozen['selected_cases']]==expected
    assert panel.validate_panel(frozen,membership=rows)==frozen


def test_documented_historical_exclusion_with_empty_current_intersection():
    old = dict(group_id='historically-rejected',
        reasons=['historically_rejected_group_no_current_member'],evidence_refs=['exposure.json'])
    value=make(excluded=exclusions()+[old])
    assert len(value['selected_cases'])==6 and old in value['exclusions']


@pytest.mark.parametrize('change', ['missing_group','conflicting_id','conflicting_item','validation',
    'comparison','unsafe','count','authority','exposure','unknown_old','tamper','unicode'])
def test_authority_refusals(change):
    rows, auth, excluded = membership(), authorities(), exclusions()
    if change=='missing_group': rows[0]['group_id']=''
    if change=='unicode': rows[0]['group_id']='\ud800'
    if change=='conflicting_id': rows[7]['source_image_id']=rows[0]['source_image_id']
    if change=='conflicting_item': rows[7]['item_id']=rows[0]['item_id']
    if change=='validation': rows[0]['split']='validation'
    if change=='comparison': rows[0]['collection_id']='comparison'
    if change=='unsafe': rows[0]['original_relative_path']='../outside.jpg'
    if change=='count': rows=rows[:5]
    if change=='authority': auth[0]['read_status']='unverified'
    if change=='exposure': excluded[0]['evidence_refs']=['unknown.json']
    if change=='unknown_old': excluded.append(dict(group_id='unknown',reasons=['prior'],evidence_refs=['exposure.json']))
    with pytest.raises(AuditError):
        if change=='tamper':
            value=make(rows); value['selected_cases'][0]['source_image_id']='wrong'
            panel.validate_panel(value,membership=rows)
        else:
            panel.freeze_panel(membership=rows,authority_records=auth,exclusions=excluded,exposure_limits=['unknown'])


def test_closed_types_and_no_pixel_access(monkeypatch):
    import builtins
    def forbidden(*args,**kw): raise AssertionError('pixel or file access')
    monkeypatch.setattr(builtins,'open',forbidden)
    value=make()
    assert len(value['selected_cases'])==6
    altered=copy.deepcopy(value); altered['schema_version']=True
    with pytest.raises(AuditError): panel.validate_panel(altered,membership=membership())
