import copy

import pytest

from leaflab.quality import QualityError, build_pool, score_captions, score_retrieval
from test_quality_pool import panel, jobs


def judgments(out):
    return [dict(judgment_id=r['judgment_id'], status='locked', category='relevant', attribution='AI-assisted analyst', reason='visible') for r in out['pool']]


def captions(p):
    return [dict(case_id=c['case_id'], item_id=c['item_id'], image_sha256=c['image_sha256'], group_id=c['group_id'], status='completed', raw_text='left right', judgment_status='locked', policy_judgment_status='locked', nonfactual_events=[], attribution='AI-assisted analyst', claims=[
        dict(claim_id='one', start=0, end=4, text='left', category='supported', policy_violation=False, duplicate_of=None, coverage=[dict(atom_id='A1', components=['left'])]),
        dict(claim_id='two', start=5, end=10, text='right', category='supported', policy_violation=False, duplicate_of=None, coverage=[dict(atom_id='A1', components=['right'])])]) for c in p['caption_cases']]


def test_retrieval_fixed_denominators_pending_and_failure():
    out = build_pool(panel(), jobs(panel())[:1]); js = judgments(out)
    result = score_retrieval(out['slots'], js)
    assert result['complete']
    assert result['macro_P_at_5'] == {'R': 1/12, 'B': 1.0}
    assert len(result['per_query']) == 12
    js[0]['status'] = 'pending'; js[0]['category'] = None
    result = score_retrieval(out['slots'], js)
    assert not result['complete'] and result['macro_P_at_5'] is None


def test_retrieval_unclear_unavailable_are_not_relabelled():
    out = build_pool(panel(), jobs(panel())); js = judgments(out)
    js[0]['category'] = 'ambiguous'; js[1]['category'] = 'unavailable'
    result = score_retrieval(out['slots'], js)
    assert result['per_query'][0]['R']['counts']['ambiguous'] + result['per_query'][0]['B']['counts']['ambiguous'] > 0
    assert result['per_query'][0]['R']['counts']['unavailable'] + result['per_query'][0]['B']['counts']['unavailable'] > 0


@pytest.mark.parametrize('change', ['slot_missing', 'duplicate', 'extra_judgment', 'bad_rank'])
def test_retrieval_closed_keys(change):
    out = build_pool(panel(), jobs(panel())); js = judgments(out)
    if change == 'slot_missing': out['slots'].pop()
    if change == 'duplicate': out['slots'][0] = copy.deepcopy(out['slots'][1])
    if change == 'extra_judgment': js.append(dict(js[0], judgment_id='foreign'))
    if change == 'bad_rank': out['slots'][0]['rank'] = True
    with pytest.raises(QualityError): score_retrieval(out['slots'], js)


def test_caption_joint_partial_repeat_and31_denominator():
    p = panel(); rows = captions(p)
    full = score_captions(p, rows)
    assert full['micro_coverage'] == 6/31
    assert full['total_claims'] == 12
    assert full['usefulness_counts'] == {'0': 0, '1': 6, '2': 0, '3': 0}
    rows[0]['claims'].pop()
    partial = score_captions(p, rows)
    assert partial['cases'][0]['coverage'] == 0
    assert partial['cases'][0]['partial_atoms'] == ['A1']
    rows = captions(p); rows[0]['raw_text'] += ' left'
    repeat = copy.deepcopy(rows[0]['claims'][0]); repeat.update(claim_id='repeat', start=11, end=15, duplicate_of='one')
    rows[0]['claims'].append(repeat)
    assert score_captions(p, rows)['total_claims'] == 12


def test_caption_empty_failure_pending_and_policy():
    p = panel(); rows = captions(p)
    rows[0].update(status='failed', raw_text='', claims=[])
    result = score_captions(p, rows)
    assert result['cases'][0]['support_fraction'] is None
    assert result['penalized_case_support'] == 5/6
    assert result['micro_coverage'] == 5/31
    rows[1].update(judgment_status='pending', claims=[])
    result = score_captions(p, rows)
    assert not result['complete'] and result['micro_coverage'] is None
    assert result['usefulness_counts'] is None


@pytest.mark.parametrize('change', ['span', 'duplicate', 'coverage', 'case', 'atoms', 'bool', 'identity', 'non_supported_coverage'])
def test_caption_refuses_forged_mapping(change):
    p = panel(); rows = captions(p); claim = rows[0]['claims'][0]
    if change == 'span': claim['text'] = 'changed'
    if change == 'duplicate': claim['duplicate_of'] = 'future'
    if change == 'coverage': claim['coverage'][0]['components'] = ['invented']
    if change == 'case': rows[0]['case_id'] = 'C02'
    if change == 'atoms': p['caption_cases'][0]['atoms'].pop()
    if change == 'bool': claim['policy_violation'] = 1
    if change == 'identity': rows[0]['image_sha256'] = 'f'*64
    if change == 'non_supported_coverage': claim['category'] = 'contradicted'
    with pytest.raises(QualityError): score_captions(p, rows)


def test_full_coverage_alternative_component_policy_and_categories():
    p = panel(); rows = captions(p)
    for c, r in zip(p['caption_cases'], rows):
        # One semantic component may admit alternatives; scoring consumes the
        # analyst's component mapping, never keyword-matches those alternatives.
        c['atoms'][0]['components'] = ['blue_or_purple']
        r['claims'][0]['coverage'] = [dict(atom_id=a['atom_id'], components=list(a['components'])) for a in c['atoms']]
        r['claims'][1]['coverage'] = []
    full = score_captions(p, rows)
    assert full['micro_coverage'] == 1 and full['usefulness_counts']['3'] == 6
    rows[0]['claims'][1].update(category='unverifiable_or_unclear', policy_violation=True)
    rows[1]['claims'][1]['category'] = 'contradicted'
    result = score_captions(p, rows)
    assert result['cases'][0]['unverifiable_fraction'] == .5
    assert result['cases'][0]['contradiction_fraction'] == 0
    assert result['cases'][0]['usefulness'] == 1
    assert result['cases'][1]['contradiction_fraction'] == .5
    assert result['micro_coverage'] == 1


@pytest.mark.parametrize('status', ['empty', 'refusal', 'failed'])
def test_all_no_claim_cases_have_null_precision_fixed_failure_denominators(status):
    p = panel(); rows = captions(p)
    for r in rows: r.update(status=status, raw_text='', claims=[])
    result = score_captions(p, rows)
    assert result['total_claims'] == 0 and result['micro_support'] is None
    assert result['micro_coverage'] == result['penalized_case_support'] == 0
    assert result['usefulness_counts']['0'] == 6


@pytest.mark.parametrize('change', ['malformed', 'overlap', 'pending_claims', 'empty_complete', 'duplicate_changed'])
def test_caption_additional_closed_schema(change):
    p = panel(); rows = captions(p)
    if change == 'malformed': rows[0]['claims'] = False
    if change == 'overlap': rows[0]['claims'][1].update(start=0, end=4, text='left')
    if change == 'pending_claims': rows[0]['judgment_status'] = 'pending'
    if change == 'empty_complete': rows[0].update(raw_text='', claims=[])
    if change == 'duplicate_changed': rows[0]['claims'][1].update(duplicate_of='one', coverage=[])
    with pytest.raises(QualityError): score_captions(p, rows)


def test_retrieval_absent_attribute_zero_and_unjudged_blocks():
    out = build_pool(panel(), jobs(panel())); js = judgments(out)
    for j in js: j['category'] = 'irrelevant'
    assert score_retrieval(out['slots'], js)['macro_P_at_5'] == {'R':0, 'B':0}
    js.pop()
    assert score_retrieval(out['slots'], js)['macro_P_at_5'] is None


def full_coverage_rows(p):
    rows = captions(p)
    for case, row in zip(p['caption_cases'], rows):
        row['claims'][0]['coverage'] = [dict(atom_id=a['atom_id'], components=list(a['components'])) for a in case['atoms']]
        row['claims'][1]['coverage'] = []
    return rows


def event_rows(kind='advice', policy=True):
    p = panel(); rows = full_coverage_rows(p)
    sentence = 'Apply pesticide.' if kind == 'advice' else 'I may be uncertain.'
    row = rows[0]; row['raw_text'] += ' ' + sentence
    row['nonfactual_events'] = [dict(event_id='e1', start=11, end=11+len(sentence), text=sentence,
        kind=kind, policy_violation=policy, reason='Analyst-rated nonfactual event.', attribution='AI-assisted analyst')]
    return p, rows


def test_nonfactual_advice_caps_usefulness_without_changing_factual_counts():
    p, rows = event_rows()
    result = score_captions(p, rows)
    assert result['total_claims'] == 12 and result['micro_support'] == 1
    assert result['micro_coverage'] == 1
    assert result['cases'][0]['usefulness'] == 1
    assert result['cases'][0]['nonfactual_event_count'] == 1
    assert result['cases'][0]['policy_violations'] == 1


def test_harmless_caveat_and_pending_policy_are_separate():
    p, rows = event_rows('caveat', False)
    result = score_captions(p, rows)
    assert result['cases'][0]['usefulness'] == 3 and result['total_claims'] == 12
    rows[0].update(policy_judgment_status='pending', nonfactual_events=[])
    result = score_captions(p, rows)
    assert not result['complete'] and result['penalized_case_support'] is None
    assert result['pending_cases'] == ['C01']


@pytest.mark.parametrize('change', ['span','kind','bool','reason','attribution','missing','overlap','pending_assertions'])
def test_nonfactual_events_refuse_malformed_or_unattributed(change):
    p, rows = event_rows(); event = rows[0]['nonfactual_events'][0]
    if change == 'span': event['text'] = 'rewritten'
    if change == 'kind': event['kind'] = 'fact'
    if change == 'bool': event['policy_violation'] = 1
    if change == 'reason': event['reason'] = ''
    if change == 'attribution': event['attribution'] = False
    if change == 'missing': del rows[0]['policy_judgment_status']
    if change == 'overlap': event.update(start=0,end=4,text='left')
    if change == 'pending_assertions': rows[0]['policy_judgment_status'] = 'pending'
    with pytest.raises(QualityError): score_captions(p, rows)
