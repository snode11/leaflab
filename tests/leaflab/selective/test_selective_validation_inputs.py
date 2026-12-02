from copy import deepcopy
from dataclasses import replace
import hashlib
import json

import pytest
from tests.leaflab._support.selective_validation_generated import overlay_documents, generated_components, panel_and_scores, full_documents
from leaflab.inference.contracts import canonical
from leaflab.selective.validation_inputs import compose_eligibility, select_generated_u, DeclaredPanel, freeze_panel


def test_exact_overlay_preserves_history():
    docs = overlay_documents()
    before = canonical(docs)
    result = compose_eligibility(**docs)
    assert len(result['overridden_ids']) == 274
    assert canonical(docs) == before
    assert all(x['closure_complete'] is False for x in docs['admission']['known_components'])
    assert all(r['known_cross_edges'] for r in docs['ledger']['cross_source_components'])
    assert len(result['overridden_ids'])==274  # unscored ancestors never become arrivals/overrides


@pytest.mark.parametrize('change', ['component','id','leaf_pair','count','fold','edge'])
def test_overlay_refuses_expansion(change):
    docs = overlay_documents()
    if change == 'component':
        docs['ledger']['cross_source_components'][0]['emitted_component_id'] = 'missing'
    elif change == 'id':
        docs['ledger']['cross_source_components'][0]['parent_roles']['S'].append('missing')
    elif change == 'leaf_pair':
        docs['ledger']['plantvillage_leaf_joins'][0]['emitted_component_id'] = 'missing'
    elif change == 'count':
        docs['adjudication']['sparse_eligibility_overlay']['expected_distinct_overridden_ids'] = 273
    elif change == 'fold':
        docs['admission']['known_components'][0]['held_folds'] = [0,1]
    else:
        docs['ledger']['cross_source_components'][0]['unresolved_asserted_edge'] = True
    with pytest.raises(ValueError):
        compose_eligibility(**docs)


def test_selection_only_generated_and_exact_hash_rule():
    rows = generated_components()
    selected = select_generated_u(rows)
    expected = sorted(rows, key=lambda r: (hashlib.sha256(
        ('selective_u_order_v1\0'+r['component_id']).encode()).hexdigest(),r['component_id']))[:60]
    assert [r['component_id'] for r in selected] == [r['component_id'] for r in expected]
    assert selected == select_generated_u(tuple(reversed(rows)))
    for row in selected:
        source = next(x for x in rows if x['component_id'] == row['component_id'])
        expected_fold = source['held_folds'][0] if source['held_folds'] else int(hashlib.sha256(
            ('selective_u_fold_v1\0'+row['component_id']).encode()).hexdigest(),16) % 3
        assert row['fold'] == expected_fold
    altered = deepcopy(rows)
    altered[0]['component_id'] = 'real-component'
    with pytest.raises(ValueError):
        select_generated_u(altered)


def test_panel_is_detached_and_source_conflict_refuses():
    panel, _ = panel_and_scores(mixed=True)
    with pytest.raises(ValueError):
        DeclaredPanel(panel.rows+(panel.rows[0],), panel.input_json, True)
    rows = tuple(replace(x,source_id='other',original_item_json=canonical(
        dict(json.loads(x.original_item_json),dataset_id='other')))
        if x.scope == 'U' else x for x in panel.rows)
    with pytest.raises(ValueError):
        DeclaredPanel(rows,panel.input_json,True)
    changed = json.loads(panel.input_json); changed['bank']['bank_id'] = 'new-bank'
    with pytest.raises(ValueError):
        DeclaredPanel(panel.rows,canonical(changed),True)


@pytest.mark.parametrize('change',['reason','status','selector_extra','role','producer_fold'])
def test_overlay_reason_and_status_are_not_generic_permission(change):
    docs = overlay_documents()
    if change=='reason':
        docs['adjudication']['sparse_eligibility_overlay']['source_spanning_selector']['override_reason_only']='any reason'
    elif change=='status':
        docs['admission']['records'][0]['status']='out-of-study'
    elif change=='selector_extra':
        docs['adjudication']['sparse_eligibility_overlay']['approve']=True
    elif change=='role':
        docs['admission']['records'][0]['role']='exposed-validation'
    else:
        docs['bindings']['known_component_bindings'][0]['held_folds']=[1]
    with pytest.raises(ValueError):
        compose_eligibility(**docs)


def full_selection(docs):
    return select_generated_u(tuple(dict(component_id=c['component_id'],
        unsupported_ids=c['unsupported_ids'],held_folds=c['held_folds'] if c['supported_ids'] else [])
        for c in docs['admission']['known_components'] if c['unsupported_ids']))


def test_full_original_shaped_panel_and_true_u_reason():
    docs, held = full_documents()
    assert [sum(x['fold']==i for x in held) for i in range(3)] == [197,193,190]
    selected=full_selection(docs)
    panel=freeze_panel(documents=docs,held_rows=held,selected_u=selected,input_sha256s={},generated=True)
    assert len(panel.rows)==640
    assert all(r.scope_reason=='human-confirmed nonleaf exclusion' for r in panel.rows if r.scope=='U')


@pytest.mark.parametrize('change',['u_fold','u_component','u_member','u_cap','u_selection','held_label','held_source','pin','schema'])
def test_full_panel_refuses_changed_authority(change):
    docs, held=full_documents(); selected=list(full_selection(docs)); held=list(held)
    pins={}
    if change=='u_fold':
        selected[0]=dict(selected[0],fold=(selected[0]['fold']+1)%3)
    elif change=='u_component':
        selected[0]=dict(selected[0],component_id='generated:missing')
    elif change=='u_member':
        selected[0]=dict(selected[0],sample_id='generated:missing')
    elif change=='u_cap':
        selected.append(selected[0])
    elif change=='u_selection':
        selected=selected[:-1]
    elif change=='held_label':
        held[0]=dict(held[0],label_id='leaf_mold')
    elif change=='held_source':
        held[0]=dict(held[0],dataset_id='different')
    elif change=='pin':
        pins={'code':False}
    else:
        docs['inventory']['approve']=True
    with pytest.raises(ValueError):
        freeze_panel(documents=docs,held_rows=tuple(held),selected_u=tuple(selected),input_sha256s=pins,generated=True)


@pytest.mark.parametrize('change',['pin_binding','map_pin','input_extra'])
def test_frozen_complete_input_schema(change):
    panel,_=panel_and_scores();inputs=json.loads(panel.input_json)
    if change=='pin_binding':
        inputs['protocol_sha256']='f'*64
    elif change=='map_pin':
        inputs['held_stream_sha256s']={'fold-0':False}
    else:
        inputs['approve']=True
    with pytest.raises(ValueError):
        DeclaredPanel(panel.rows,canonical(inputs),True)


@pytest.mark.parametrize('change',['missing_fold','duplicate_fold','leaf_binding','leaf_conflict'])
def test_complete_original_fold_family_and_leaf_overlay_binding(change):
    docs,held=full_documents()
    if change=='missing_fold':
        docs['bindings']['folds']=docs['bindings']['folds'][:2]
    elif change=='duplicate_fold':
        docs['bindings']['folds'][-1]=deepcopy(docs['bindings']['folds'][0])
    elif change=='leaf_binding':
        component=docs['ledger']['plantvillage_leaf_joins'][0]['emitted_component_id']
        next(r for r in docs['bindings']['known_component_bindings'] if r['component_id']==component)['held_folds']=[2]
    else:
        component=docs['ledger']['plantvillage_leaf_joins'][0]['emitted_component_id']
        next(r for r in docs['admission']['known_components'] if r['component_id']==component)['fold_conflict']=True
    with pytest.raises(ValueError):
        freeze_panel(documents=docs,held_rows=held,selected_u=full_selection(docs),input_sha256s={},generated=True)
