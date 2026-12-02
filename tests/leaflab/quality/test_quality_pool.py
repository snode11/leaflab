import copy
import random
import socket

import pytest

from leaflab.quality import QualityError, build_pool


def panel():
    members = [dict(item_id=f'item{i:03}', image_sha256=f'{i:064x}', group_id=f'g{i}') for i in range(580)]
    cases = []
    for i, count in enumerate((5, 5, 6, 5, 5, 5)):
        cases.append(dict(case_id=f'C{i+1:02}', **members[i], atoms=[
            dict(atom_id=f'A{j+1}', components=['left', 'right'] if j == 0 else ['visible'])
            for j in range(count)]))
    return dict(members=members, queries=[dict(query_id=f'Q{i+1:02}', text=f'query {i}', predicates=['visible']) for i in range(12)], caption_cases=cases)


def jobs(p):
    return [dict(query_id=q['query_id'], status='completed', results=[dict(item_id=m['item_id'], similarity=.8) for m in p['members'][:5]]) for q in p['queries']]


def test_fixed_pool_random_sort_shuffle_and_stripping(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('network'))
    p = panel()
    out = build_pool(p, jobs(p))
    assert len(out['slots']) == 120
    assert out == build_pool(p, jobs(p))
    for i, q in enumerate(p['queries']):
        slots = [s for s in out['slots'] if s['query_id'] == q['query_id']]
        assert [s['item_id'] for s in slots if s['condition'] == 'B'] == random.Random(20261001+i).sample(sorted(m['item_id'] for m in p['members']), 5)
        expected = sorted({s['image_sha256'] for s in slots})
        random.Random(20261002+i).shuffle(expected)
        ids = [r['judgment_id'] for r in out['pool'] if r['query_id'] == q['query_id']]
        assert [out['mapping'][j]['image_sha256'] for j in ids] == expected
    assert all(set(r) == {'judgment_id', 'query_id', 'text', 'predicates'} for r in out['pool'])


def test_query_content_dedup_and_missing_jobs():
    p = panel()
    p['members'][1]['image_sha256'] = p['members'][0]['image_sha256']
    out = build_pool(p, jobs(p)[:1])
    r = [s for s in out['slots'] if s['query_id'] == 'Q01' and s['condition'] == 'R']
    assert r[0]['judgment_id'] == r[1]['judgment_id']
    assert sum(s['status'] == 'missing' for s in out['slots']) == 55
    assert all(s['judgment_id'] is None for s in out['slots'] if s['status'] == 'missing')


@pytest.mark.parametrize('change', ['foreign', 'duplicate_job', 'members', 'queries'])
def test_pool_refuses_invalid_authority(change):
    p = panel(); j = jobs(p)
    if change == 'foreign': j[0]['results'][0]['item_id'] = 'foreign'
    if change == 'duplicate_job': j.append(copy.deepcopy(j[0]))
    if change == 'members': p['members'].pop()
    if change == 'queries': p['queries'][0]['query_id'] = 'Q02'
    with pytest.raises(QualityError): build_pool(p, j)


def test_failed_query_short_results_and_caller_mutation():
    p = panel(); j = jobs(p)
    j[0].update(status='failed', results=[])
    j[1]['results'] = j[1]['results'][:2]
    result = build_pool(p, j)
    assert sum(s['status']=='error' for s in result['slots']) == 5
    assert sum(s['status']=='missing' for s in result['slots']) == 3
    old = copy.deepcopy(result)
    p['queries'][0]['predicates'].append('caller mutation')
    assert result == old


@pytest.mark.parametrize('change', ['sha', 'nan', 'failed_results'])
def test_pool_retained_result_conflicts(change):
    p = panel(); j = jobs(p)
    if change == 'sha': j[0]['results'][0]['image_sha256'] = 'f'*64
    if change == 'nan': j[0]['results'][0]['similarity'] = float('nan')
    if change == 'failed_results': j[0]['status'] = 'failed'
    with pytest.raises(QualityError): build_pool(p, j)


def test_actual_panel_membership_alias_and_frozen_random_lists():
    p = panel()
    p['membership'] = [dict(id=m['item_id'], image_sha256=m['image_sha256'], group_id=m['group_id'], collection_id='source') for m in p['members']]
    for i,q in enumerate(p['queries']):
        q['random_ordered_ids'] = random.Random(20261001+i).sample(sorted(m['item_id'] for m in p['members']),5)
    expected = build_pool(p, [])
    del p['members']
    assert build_pool(p, []) == expected
    p['queries'][0]['random_ordered_ids'].reverse()
    with pytest.raises(QualityError): build_pool(p, [])


def test_conflicting_member_alias_refuses():
    p = panel()
    p['membership'] = [dict(id=m['item_id'], image_sha256=m['image_sha256'], group_id=m['group_id'], collection_id='source') for m in p['members']]
    p['membership'][0]['image_sha256'] = 'f'*64
    with pytest.raises(QualityError): build_pool(p, [])
