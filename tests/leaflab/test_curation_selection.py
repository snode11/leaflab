"""Hand-calculated and synthetic-only collection-selection contracts."""
from copy import deepcopy
import math

import pytest

from leaflab.curation import CurationError, build_pool, select_collection
from leaflab.curation.selection import coverage, next_by_marginal_gain


def member(i, *, group=None, sha=None):
    return dict(item_id=f'i{i:02}', image_sha256=sha or f'{i+1:064x}', group_id=group)


def pool(n=12):
    members = [member(i) for i in range(n)]
    ids = [m['item_id'] for m in members]
    vectors = [[math.cos(i*.43), math.sin(i*.43)] for i in range(n)]
    features = {}
    for role, digest in [('vlm', 'a'), ('specialist', 'b'), ('initialization', 'c')]:
        identity = dict(encoder_id='clip' if role == 'vlm' else 'dino',
                        checkpoint_sha256=digest*64, preprocessing_id='fixture-v1', dimensions=2)
        original = vectors if role != 'specialist' else vectors[3:] + vectors[:3]
        reflected = original if role != 'specialist' else list(reversed(original))
        features[role] = dict(identity=identity,
                             original=dict(zip(ids, deepcopy(original))),
                             reflected=dict(zip(ids, deepcopy(reflected))))
    return dict(schema_version=1, recipe_id='stable_disagreement_coverage_v1',
                query_id='fixture-query', members=members, ranked_ids=ids,
                source_identity=dict(manifest_sha256='d'*64),
                index_identity=dict(index_id='fixture-index', source_manifest_sha256='d'*64,
                                    encoders={r: deepcopy(f['identity']) for r, f in features.items()}),
                features=features, mmr_lambda=.7)


def test_hand_computed_coverage_and_next():
    weights = [1., .8, .6]
    kernel = [[1., .9, 0.], [.9, 1., 0.], [0., 0., 1.]]
    assert coverage([], weights, kernel) == 0
    assert coverage([0], weights, kernel) == pytest.approx(1.72)
    assert next_by_marginal_gain([0], weights, kernel) == 2
    assert coverage([0, 1], weights, kernel)-coverage([0], weights, kernel) == pytest.approx(.08)
    assert next_by_marginal_gain([0, 1, 2], weights, kernel) is None


def test_directed_kernel_is_not_transposed():
    assert coverage([1], [1., .5], [[1., .2], [.8, 1.]]) == pytest.approx(.7)


@pytest.mark.parametrize('weights,kernel,selected', [
    ([float('nan')], [[1.]], []), ([float('inf')], [[1.]], []),
    ([-1.], [[1.]], []), ([True], [[1.]], []), ([1.], [[float('nan')]], []),
    ([1.], [[-1.]], []), ([1.], [[1., 0.]], []), ([1.], [[1.]], [1]),
    ([1.], [[1.]], [0, 0]), ([1.], [[1.]], [True]),
])
def test_coverage_refuses_malformed_numeric_contract(weights, kernel, selected):
    with pytest.raises(CurationError):
        coverage(selected, weights, kernel)


def test_empty_coverage_and_stable_marginal_ties():
    assert coverage([], [], []) == 0
    assert next_by_marginal_gain([], [], []) is None
    assert next_by_marginal_gain([], [1., 1.], [[1., 0.], [0., 1.]]) == 0


def test_pool_collapses_transitive_content_group_atoms_by_best_rank():
    rows = [member(0, group='g1'), member(1, group='g1'),
            member(2, group='g2', sha=member(1)['image_sha256']), member(3), member(4)]
    ranked = ['i02', 'i00', 'i01', 'i04', 'i03']
    assert build_pool(rows, ranked) == ['i02', 'i04', 'i03']
    assert build_pool(list(reversed(rows)), ranked) == ['i02', 'i04', 'i03']


def test_query_exclusion_removes_content_and_known_group():
    rows = [member(0, group='query'), member(1, group='query'),
            member(2, sha=member(0)['image_sha256']), member(3)]
    assert build_pool(rows, [r['item_id'] for r in rows], exclude_ids=('i00',)) == ['i03']
    assert build_pool(rows, [r['item_id'] for r in rows], exclude_hashes=(member(0)['image_sha256'],)) == ['i03']
    assert build_pool(rows, [r['item_id'] for r in rows], exclude_groups=('query',)) == ['i03']


def test_unknown_groups_are_not_one_inferred_group():
    rows = [member(i) for i in range(4)]
    assert build_pool(rows, ['i03', 'i01', 'i00', 'i02'], maximum=2) == ['i03', 'i01']
    assert build_pool([], []) == []


def test_default_pool_limit_60():
    rows = [member(i) for i in range(65)]
    ids = [r['item_id'] for r in rows]
    assert build_pool(rows, ids) == ids[:60]


@pytest.mark.parametrize('case', ['duplicate', 'unknown', 'missing', 'bad_hash', 'bad_group', 'maximum', 'unknown_excluded'])
def test_pool_identity_refusals(case):
    rows = [member(i) for i in range(3)]; ids = [r['item_id'] for r in rows]; kwargs = {}
    if case == 'duplicate': ids[1] = ids[0]
    if case == 'unknown': ids[1] = 'unknown'
    if case == 'missing': ids.pop()
    if case == 'bad_hash': rows[0]['image_sha256'] = 'ABC'
    if case == 'bad_group': rows[0]['group_id'] = ''
    if case == 'maximum': kwargs['maximum'] = True
    if case == 'unknown_excluded': kwargs['exclude_ids'] = ('unknown',)
    with pytest.raises(CurationError): build_pool(rows, ids, **kwargs)


@pytest.mark.parametrize('method', [f'C{i}' for i in range(8)])
def test_all_conditions_same_pool_start_shortage_and_nonmutation(method):
    p = pool(); before = deepcopy(p)
    out = select_collection(p, method_id=method, count=15)
    assert out['pool_ids'] == p['ranked_ids']
    assert out['selected_ids'][0] == p['ranked_ids'][0]
    assert len(set(out['selected_ids'])) == out['returned_count'] == 12
    assert out['requested_count'] == 15 and out['shortage'] == 3
    assert out['user_modified'] is False and out['eligible_for_automatic_metrics'] is True
    assert out['automatic_selected_ids'] == out['selected_ids']
    assert p == before
    assert out == select_collection(p, method_id=method, count=15)


@pytest.mark.parametrize('n', [0, 1, 2])
@pytest.mark.parametrize('method', [f'C{i}' for i in range(8)])
def test_tiny_and_singleton(n, method):
    out = select_collection(pool(n), method_id=method)
    assert out['returned_count'] == n and out['shortage'] == 12-n
    if n == 1:
        assert out['diagnostics']['disagreement'] == [0.]
        assert out['diagnostics']['stability'] == [1.]


def test_c0_rank_and_c1_mmr_hand_calculation():
    p = pool(3)
    vectors = {'i00':[1., 0.], 'i01':[1., 0.], 'i02':[0., 1.]}
    for f in p['features'].values(): f['original'] = deepcopy(vectors); f['reflected'] = deepcopy(vectors)
    p['mmr_lambda'] = .5
    assert select_collection(p, method_id='C0', count=2)['selected_ids'] == ['i00', 'i01']
    assert select_collection(p, method_id='C1', count=2)['selected_ids'] == ['i00', 'i02']


def test_c2_c3_c4_c5_exact_ablation_diagnostics():
    p = pool()
    c2, c3, c4, c5 = [select_collection(p, method_id=f'C{i}') for i in (2,3,4,5)]
    d3, d4, d5 = [x['diagnostics'] for x in (c3,c4,c5)]
    assert d3['kernel'] == d4['kernel'] == d5['kernel']
    assert d3['disagreement'] == d4['disagreement'] == d5['disagreement']
    assert len(p['ranked_ids']) == 12
    assert any(d>0 and 0<s<1 for d,s in zip(d5['disagreement'],d5['stability']))
    r = [(12-i)/12 for i in range(12)]
    assert d3['weights'] == r
    assert d4['weights'] == pytest.approx([x*(1+d) for x,d in zip(r,d5['disagreement'])])
    assert d5['weights'] == pytest.approx([x*(1+d*s) for x,d,s in zip(r,d5['disagreement'],d5['stability'])])
    assert c2['diagnostics']['weights'] == r
    assert c2['diagnostics']['kernel'] != d3['kernel']


def test_zero_disagreement_removes_weighting_effect():
    p = pool()
    p['features']['specialist']['original'] = deepcopy(p['features']['vlm']['original'])
    p['features']['specialist']['reflected'] = deepcopy(p['features']['vlm']['reflected'])
    outputs = [select_collection(p, method_id=f'C{i}', count=5) for i in (3,4,5)]
    assert all(o['diagnostics']['disagreement'] == [0.]*12 for o in outputs)
    assert all(o['selected_ids'] == outputs[0]['selected_ids'] for o in outputs)


def test_c6_uses_initialization_not_specialist_and_c7_exact_fusion():
    p = pool()
    c2, c6, c7 = [select_collection(p, method_id=f'C{i}', count=5) for i in (2,6,7)]
    assert c6['diagnostics']['specialist_role'] == 'initialization'
    assert c6['diagnostics']['disagreement'] == [0.]*12
    assert c6['diagnostics']['kernel'] != select_collection(p, method_id='C5')['diagnostics']['kernel']
    original = c2['diagnostics']['kernel']
    v = c7['diagnostics']['vlm_original_kernel']
    for i,row in enumerate(c7['diagnostics']['kernel']):
        assert row == pytest.approx([(a+b)/2 for a,b in zip(original[i],v[i])])


def test_neighbors_and_gain_ties_use_id_and_rank():
    p = pool(12)
    for f in p['features'].values():
        for view in ('original','reflected'): f[view] = {k:[1.,0.] for k in p['ranked_ids']}
    p['ranked_ids'] = list(reversed(p['ranked_ids']))
    out = select_collection(p, method_id='C5', count=12)
    assert out['diagnostics']['specialist_neighbors_original'][0] == sorted(p['ranked_ids'][1:])[:8]
    assert out['selected_ids'][0] == 'i11'
    assert set(out['selected_ids']) == set(p['ranked_ids'])


@pytest.mark.parametrize('method', [f'C{i}' for i in range(8)])
def test_manual_edits_preserve_automatic_and_are_deterministic(method):
    p = pool(); before = deepcopy(p)
    automatic = select_collection(p, method_id=method, count=4)
    edited = select_collection(p, method_id=method, count=4, locked_ids=('i09','i03'), excluded_ids=('i00',))
    assert edited['selected_ids'][:2] == ['i03','i09']
    assert 'i00' not in edited['selected_ids']
    assert edited['automatic_selected_ids'] == automatic['selected_ids']
    assert edited['user_modified'] is True and edited['eligible_for_automatic_metrics'] is False
    assert edited == select_collection(p, method_id=method, count=4, locked_ids=('i03','i09'), excluded_ids=('i00',))
    assert p == before


@pytest.mark.parametrize('kwargs', [dict(locked_ids=('unknown',)), dict(excluded_ids=('unknown',)),
    dict(locked_ids=('i00',), excluded_ids=('i00',)), dict(locked_ids=('i00','i01'),count=1),
    dict(locked_ids=('i00','i00')), dict(count=0), dict(count=True), dict(method_id='C8')])
def test_invalid_manual_method_count(kwargs):
    args = dict(method_id='C5'); args.update(kwargs)
    with pytest.raises(CurationError): select_collection(pool(), **args)


@pytest.mark.parametrize('case', ['nan','inf','bool','zero','unnormalized','dimension','missing_vector',
    'extra_vector','duplicate_member','duplicate_rank','missing_rank','source_binding','encoder_binding',
    'same_initialization','missing_initialization','sorted_members','group_duplicate','recipe','lambda'])
def test_closed_feature_identity_and_numeric_refusals(case):
    p = pool(); f = p['features']['specialist']
    if case in ('nan','inf','bool'): f['original']['i00'][0] = {'nan':float('nan'),'inf':float('inf'),'bool':True}[case]
    if case == 'zero': f['original']['i00'] = [0.,0.]
    if case == 'unnormalized': f['original']['i00'] = [2.,0.]
    if case == 'dimension': f['reflected']['i00'] = [1.]
    if case == 'missing_vector': del f['original']['i00']
    if case == 'extra_vector': f['original']['extra'] = [1.,0.]
    if case == 'duplicate_member': p['members'][1] = deepcopy(p['members'][0])
    if case == 'duplicate_rank': p['ranked_ids'][1] = p['ranked_ids'][0]
    if case == 'missing_rank': p['ranked_ids'].pop()
    if case == 'source_binding': p['index_identity']['source_manifest_sha256'] = 'e'*64
    if case == 'encoder_binding': p['index_identity']['encoders']['specialist']['checkpoint_sha256'] = 'e'*64
    if case == 'same_initialization':
        p['features']['initialization']['identity'] = deepcopy(f['identity'])
        p['index_identity']['encoders']['initialization'] = deepcopy(f['identity'])
    if case == 'missing_initialization': del p['features']['initialization']
    if case == 'sorted_members': p['members'].reverse()
    if case == 'group_duplicate': p['members'][0]['group_id'] = p['members'][1]['group_id'] = 'same'
    if case == 'recipe': p['recipe_id'] = 'new-recipe'
    if case == 'lambda': p['mmr_lambda'] = .6
    with pytest.raises(CurationError): select_collection(p, method_id='C5')


def test_output_identity_is_detached_from_input():
    p = pool(); out = select_collection(p, method_id='C5', count=3)
    assert out['source_identity'] == p['source_identity']
    assert out['index_identity'] == p['index_identity']
    assert out['config']['recipe_id'] == p['recipe_id']
    assert out['items'][0]['original_rank'] == 1
    out['index_identity']['encoders']['specialist']['dimensions'] = 99
    assert p['index_identity']['encoders']['specialist']['dimensions'] == 2


def test_small_pool_disagreement_is_vacuously_zero_by_definition():
    out = select_collection(pool(9), method_id='C5')
    assert out['diagnostics']['disagreement'] == [0.]*9
    assert out['diagnostics']['stability'] == [1.]*9


def test_greedy_exact_zero_gain_ties_follow_original_rank():
    p = pool(3)
    p['ranked_ids'].reverse()
    for f in p['features'].values():
        f['original'] = {k:[1.,0.] for k in p['ranked_ids']}
        f['reflected'] = deepcopy(f['original'])
    out = select_collection(p, method_id='C5', count=3)
    assert out['selected_ids'] == ['i02','i01','i00']
    assert [x['selection_score'] for x in out['items'][1:]] == [0.,0.]


def test_manual_shortage_and_all_excluded_are_not_failures():
    p = pool(3)
    out = select_collection(p, method_id='C5', excluded_ids=tuple(p['ranked_ids']))
    assert out['selected_ids'] == [] and out['shortage'] == 12
    assert out['automatic_selected_ids'] == p['ranked_ids']
    assert out['user_modified'] and not out['eligible_for_automatic_metrics']


def test_duplicate_row_input_and_nonmutation_in_build_pool():
    rows = [member(0), member(1)]; ids = ['i01','i00']; before = deepcopy(rows)
    assert build_pool(rows, ids) == ids
    assert rows == before and ids == ['i01','i00']
    with pytest.raises(CurationError): build_pool([rows[0],rows[0]], ids)


@pytest.mark.parametrize('mutation', ['extra_field','schema_bool','index_extra','feature_extra',
    'view_type','bad_dimensions','init_backbone','init_preprocess','huge_integer'])
def test_more_closed_schema_refusals(mutation):
    p = pool()
    if mutation == 'extra_field': p['disease_labels'] = ['not-used']
    if mutation == 'schema_bool': p['schema_version'] = True
    if mutation == 'index_extra': p['index_identity']['unverified'] = True
    if mutation == 'feature_extra': p['features']['vlm']['logits'] = []
    if mutation == 'view_type': p['features']['vlm']['original'] = []
    if mutation == 'bad_dimensions': p['features']['vlm']['identity']['dimensions'] = True
    if mutation == 'huge_integer': p['features']['vlm']['original']['i00'][0] = 10**1000
    if mutation in ('init_backbone','init_preprocess'):
        key = 'encoder_id' if mutation == 'init_backbone' else 'preprocessing_id'
        p['features']['initialization']['identity'][key] = 'unrelated'
        p['index_identity']['encoders']['initialization'][key] = 'unrelated'
    with pytest.raises(CurationError): select_collection(p, method_id='C5')
