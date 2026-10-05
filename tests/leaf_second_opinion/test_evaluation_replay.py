import pytest


def test_confusion_null_macro_and_group_gain():
    from experiments.leaf_second_opinion.evaluation import classification_metrics, weighted_gain
    m = classification_metrics(('a','b','c'), ('a','b'), ('a','a'))
    assert m['correct'] == 1 and m['n'] == 2
    assert m['macro_f1'] is None
    assert m['confusion'] == [[1,0,0],[1,0,0],[0,0,0]]
    assert weighted_gain((1,1,-1,0),('g','g','h','j'),('s','s','s','t')) == 0


def test_rank_floor_positive_and_tie_order():
    from experiments.leaf_second_opinion.evaluation import select_calls
    ids = ('c','b','a','d','e')
    assert len(select_calls(ids, (1,1,1,1,1), .2)) == 1
    assert select_calls(ids, (0,-1,0,-1,0), 1, positive_only=True) == ()
    assert select_calls(ids, (1,1,1,1,1), .4) == select_calls(tuple(reversed(ids)), (1,1,1,1,1), .4)


def test_all_arms_all_rows_and_count_identity():
    from generated import tiny_rows
    from experiments.leaf_second_opinion.selector import fit_selectors
    from experiments.leaf_second_opinion.evaluation import evaluate_rows
    rows = tiny_rows()
    result = evaluate_rows(rows, fit_selectors(rows), ('early_blight','late_blight','leaf_mold'))
    assert len(result['decisions']) == 36 * (12*6+2)
    assert len(result['random_expectations']) == 3*6
    assert all(m['correct']-m['baseline_correct'] == m['corrections']-m['harms'] for m in result['metrics'])
    assert all(m['group_support'] for m in result['metrics'])
    assert all('group_support' in label for m in result['metrics'] for label in m['per_label'])


def test_dependency_costs_and_missing_not_zero():
    from experiments.leaf_second_opinion.replay import policy_dependencies, sum_components
    assert len(policy_dependencies('benefit:S+T')) == 10
    assert len(policy_dependencies('transform')) == 5
    assert policy_dependencies('confidence') == (('compact','original'),)
    assert sum_components((1.,None,2.)) == {'observed_seconds':3., 'complete':False,'missing':1}


def test_full_replay_separates_totals_components_and_cold():
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.replay import replay_costs
    a,c = generated_collection()
    data = admit_collection(a,c)
    decisions = [dict(policy='benefit:S+T',budget=.2,image_id=i.image_id,called=False,source=i.dataset_id,
                      group_id=i.group_id) for i in a.source_items]
    replay = replay_costs(data,decisions)
    assert replay['cost_kind'] == 'estimated_component_replay'
    assert replay['collection']['attempts'] == 6389
    assert replay['collection']['cold_attempts'] == 9
    row = replay['policies'][0]
    assert row['attempts'] == 5800 and row['loads'] == 6
    assert row['dispatch_wall']['observed_seconds'] == pytest.approx(5.8)
    assert row['complete'] is False and row['router_seconds'] is None
    assert row['source_groups']


def test_parent_write_join_preserves_original_row():
    from dataclasses import replace
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.replay import replay_costs
    a,c = generated_collection()
    events = tuple({'attempt_id':r.attempt_id,'write_seconds':.002} for r in c.attempts)
    data = admit_collection(a,replace(c,timing_events=events))
    decisions = [dict(policy='confidence',budget=0,image_id=i.image_id,called=False,source=i.dataset_id,
                      group_id=i.group_id) for i in a.source_items]
    row = replay_costs(data,decisions)['policies'][0]
    assert row['components']['write']['observed_seconds'] == pytest.approx(580*.002)
    assert row['components']['write']['complete'] is True
    assert all(r.timing['write'] is None for r in data.production)


def test_random_source_and_aggregate_reconcile():
    from generated import tiny_rows
    from experiments.leaf_second_opinion.selector import fit_selectors
    from experiments.leaf_second_opinion.evaluation import evaluate_rows
    result = evaluate_rows(tiny_rows(),fit_selectors(tiny_rows()),('early_blight','late_blight','leaf_mold'))
    all_row = next(r for r in result['random_summary'] if r['panel']=='all' and r['budget']==.2)
    parts = [r for r in result['random_summary'] if r['panel'].startswith('source:') and r['budget']==.2]
    assert all_row['expected_calls'] == pytest.approx(sum(r['expected_calls'] for r in parts))
    assert all_row['expected_correct']-all_row['baseline_correct'] == pytest.approx(all_row['expected_corrections']-all_row['expected_harms'])
