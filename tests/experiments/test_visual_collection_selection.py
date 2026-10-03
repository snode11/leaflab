"""Generated metadata/numeric fixtures only; no human study or model access."""
import copy
from pathlib import Path
import subprocess
import sys
from dataclasses import replace

import pytest

from experiments.visual_collection_selection.protocol import (
    ProtocolError, draft_protocol, validate_protocol,
)
from experiments.visual_collection_selection.metrics import (
    aggregate_comparison, choose_mmr, family_bootstrap, score_task,
)


def pool():
    return [dict(item_id=x, group_id='g-'+x, image_sha256=f'{i:064x}')
            for i, x in enumerate(['a', 'b', 'c'], 1)]


def ratings():
    return {'a': dict(relevance=2, appearance=dict(dominant_color='mostly_green', mark_size='small_spots')),
            'b': dict(relevance=2, appearance=dict(dominant_color='mostly_yellow', mark_size='unclear')),
            'c': dict(relevance=1, appearance=dict(dominant_color='mostly_brown', mark_size='broad_patches'))}


AXES = ('dominant_color', 'mark_size')


def scores(p, selected=('a',), *, undefined_tasks=(), missing_task=None):
    out = {}
    for reviewer in ['r1', 'r2']:
        out[reviewer] = {}
        for task in p['tasks']:
            task_id = task['task_id']
            axes = tuple(next(f['axes'] for f in p['families'] if f['id'] == task['family_id']))
            rs = ratings()
            for item, row in rs.items():
                row['appearance'] = {axis: p['axis_values'][axis][0] for axis in axes}
            rs['b']['appearance'][axes[0]] = p['axis_values'][axes[0]][1]
            rs['b']['appearance'][axes[1]] = 'unclear'
            if task_id in undefined_tasks:
                for row in rs.values():
                    row['appearance'] = {axis: 'unclear' for axis in axes}
            if task_id == missing_task:
                rs['b']['relevance'] = 'not_judged'
            out[reviewer][task_id] = score_task(pool(), selected, rs, axes)
    return out


def test_draft_exact_panel_and_recipes():
    p = draft_protocol()
    assert p['state'] == 'draft'
    assert len(p['tasks']) == 36 and len(p['families']) == 12
    assert sum(t['split'] == 'development' for t in p['tasks']) == 9
    assert sum(t['split'] == 'evaluation' for t in p['tasks']) == 27
    assert [c['id'] for c in p['conditions']] == [f'C{i}' for i in range(8)]
    assert p['conditions'][4]['weight'] == 'r*(1+disagreement)'
    assert p['conditions'][4]['kernel'] == p['conditions'][5]['kernel']
    assert p['constants']['bootstrap_replicates'] == 10000
    assert validate_protocol(p)['ready_for_freeze'] is False


@pytest.mark.parametrize('mutation', ['task', 'split', 'condition', 'bool', 'frozen', 'extra'])
def test_protocol_refuses_forged_contract(mutation):
    p = draft_protocol()
    if mutation == 'task': p['tasks'][0]['query'] = 'other'
    if mutation == 'split': p['tasks'][0]['split'] = 'evaluation'
    if mutation == 'condition': p['conditions'][4]['kernel'] = 'original_specialist'
    if mutation == 'bool': p['schema_version'] = True
    if mutation == 'frozen': p['state'] = 'frozen'
    if mutation == 'extra': p['human_gold'] = True
    with pytest.raises(ProtocolError): validate_protocol(p)


def test_fresh_drafts_do_not_share_mutable_state():
    a = draft_protocol(); a['tasks'][0]['query'] = 'changed'
    assert draft_protocol()['tasks'][0]['query'] == 'green leaves with brown spots'


def test_ready_requires_authenticated_real_human_records():
    p = draft_protocol(); p['state'] = 'ready_for_freeze'
    with pytest.raises(ProtocolError, match='human|record|source'): validate_protocol(p)


def ready_fixture():
    """Generated authority records for validator tests; never publish as human evidence."""
    p = draft_protocol(); p['state'] = 'ready_for_freeze'; p['reviewer_ids'] = ['r1', 'r2']
    records = {}
    def ref(name, value):
        records[name] = value
        return dict(record_ref=name, sha256='a'*64)
    members = [dict(item_id=f'i{i:03}', group_id=f'g{i}', image_sha256=f'{i+1:064x}') for i in range(580)]
    p['source_record'] = ref('source', dict(kind='source_gallery', source_scope='source_train_580', members=members))
    p['rater_records'] = [ref(r, dict(kind='human_reviewer', reviewer_id=r, human=True, synthetic=False)) for r in ['r1', 'r2']]
    p['manual_record'] = ref('manual', dict(kind='appearance_manual', before_method_outputs=True,
        reviewer_ids=['r1', 'r2'], axis_values=copy.deepcopy(p['axis_values'])))
    for f in p['families']:
        decisions = {r: {m['item_id']: m['item_id'] == 'i000' for m in members} for r in ['r1', 'r2']}
        p['anchor_records'][f['id']] = ref(f['id'], dict(kind='human_anchor', family_id=f['id'],
            query=f['queries'][0], before_method_outputs=True, item_id='i000',
            image_sha256=members[0]['image_sha256'], group_id=members[0]['group_id'],
            reviewer_ids=['r1', 'r2'], decisions=decisions))
    def authenticate(reference):
        assert reference['sha256'] == 'a'*64
        return records[reference['record_ref']]
    return p, records, authenticate


def test_ready_authenticates_anchor_manual_and_source_without_claiming_frozen():
    p, _, auth = ready_fixture()
    assert validate_protocol(p, authenticate=auth) == dict(state='ready_for_freeze', ready_for_freeze=True)


@pytest.mark.parametrize('fault', ['ai', 'lowest', 'missing_decision', 'late', 'wrong_source'])
def test_human_ready_refuses_fabricated_or_incomplete_anchor_authority(fault):
    p, records, auth = ready_fixture()
    if fault == 'ai': records['r1']['human'] = False
    if fault == 'lowest': records['F01']['item_id'] = 'i001'
    if fault == 'missing_decision': records['F01']['decisions']['r1'].pop('i002')
    if fault == 'late': records['F01']['before_method_outputs'] = False
    if fault == 'wrong_source': records['F01']['image_sha256'] = 'b'*64
    with pytest.raises(ProtocolError): validate_protocol(p, authenticate=auth)


def test_hand_calculated_precision_and_pool_appearance_coverage():
    s = score_task(pool(), ['a'], ratings(), AXES)
    assert s.precision == pytest.approx(1/12)
    assert s.coverage == pytest.approx((1/2+1)/2)
    assert s.missing_slots == 11 and s.partial_count == 0
    assert score_task(pool(), ['c'], ratings(), AXES).partial_count == 1


def test_failure_zero_is_distinct_from_undefined_and_missing_human_rating():
    assert score_task(pool(), [], ratings(), AXES, failed=True).coverage == 0
    rs = ratings()
    for row in rs.values(): row['appearance'] = dict(dominant_color='unclear', mark_size='unclear')
    assert score_task(pool(), [], rs, AXES, failed=True).coverage is None
    rs['a']['relevance'] = 'not_judged'
    missing = score_task(pool(), [], rs, AXES, failed=True)
    assert missing.status == 'incomplete' and missing.precision is None


@pytest.mark.parametrize('fault', ['group', 'hash', 'query', 'outside', 'duplicate', 'bool_rating', 'axis'])
def test_metric_refuses_invalid_pool_or_labels(fault):
    pp = pool(); rr = ratings(); selected = ['a']; kwargs = {}
    if fault == 'group': pp[1]['group_id'] = pp[0]['group_id']
    if fault == 'hash': pp[1]['image_sha256'] = pp[0]['image_sha256']
    if fault == 'query': kwargs['query_identity'] = pp[0]
    if fault == 'outside': selected = ['outside']
    if fault == 'duplicate': selected = ['a', 'a']
    if fault == 'bool_rating': rr['a']['relevance'] = True
    if fault == 'axis': rr['a']['appearance']['mark_size'] = 'disease_name'
    with pytest.raises(ProtocolError): score_task(pp, selected, rr, AXES, **kwargs)


def test_aggregation_equal_task_equal_reviewer_and_common_D():
    p = draft_protocol(); left = scores(p, ['a', 'b']); right = scores(p, ['a'])
    undefined = p['tasks'][3]['task_id']
    left = scores(p, ['a', 'b'], undefined_tasks=[undefined]); right = scores(p, ['a'], undefined_tasks=[undefined])
    e = aggregate_comparison(p, left, right)
    assert len(e['D']) == 26 and e['precision_delta'] == pytest.approx(1/12)
    assert e['coverage_delta'] == pytest.approx(.25)
    assert e['coverage_eligible'] is True
    # A condition cannot alter the common reference denominator.
    right['r1'][undefined] = score_task(pool(), ['a'], ratings(), AXES)
    with pytest.raises(ProtocolError): aggregate_comparison(p, left, right)


def test_missing_evaluation_rating_makes_incomplete_not_zero():
    p = draft_protocol(); e = aggregate_comparison(p, scores(p, missing_task=p['tasks'][3]['task_id']), scores(p))
    assert e['status'] == 'incomplete' and e['precision_delta'] is None


def test_mmr_tie_priority_fallback_and_missing_blocks_tuning():
    p = draft_protocol(); base = scores(p); candidates = {x: scores(p, ['a', 'b']) for x in [.5, .7, .9]}
    assert choose_mmr(p, base, candidates)['lambda'] == .7
    undefined = [t['task_id'] for t in p['tasks']]
    base = scores(p, undefined_tasks=undefined); candidates = {x: scores(p, undefined_tasks=undefined) for x in [.5, .7, .9]}
    assert choose_mmr(p, base, candidates) == {'lambda': 0.9, 'fallback': True, 'reason': 'undefined_development_coverage'}
    candidates[.5] = scores(p, missing_task=p['tasks'][0]['task_id'])
    with pytest.raises(ProtocolError): choose_mmr(p, base, candidates)


def test_bootstrap_exact_seed_replicates_determinism_and_linear_interval():
    p = draft_protocol(); left = scores(p, ['a', 'b']); right = scores(p)
    a = family_bootstrap(p, left, right); b = family_bootstrap(p, left, right)
    assert a == b and a['replicates'] == a['valid_replicates'] == 10000
    assert a['seed'] == 20261002 and a['null_replicates'] == 0
    assert a['coverage_interval'] == pytest.approx((.25, .25))
    assert a['precision_interval'] == pytest.approx((1/12, 1/12))


def test_bootstrap_null_is_retained_without_redraw():
    p = draft_protocol(); defined_family = 'F02'
    undefined = [t['task_id'] for t in p['tasks'] if t['family_id'] != defined_family]
    a = family_bootstrap(p, scores(p, ['a', 'b'], undefined_tasks=undefined), scores(p, undefined_tasks=undefined))
    assert a['null_replicates'] > 0 and a['coverage_interval'] is None
    assert a['valid_replicates']+a['null_replicates'] == 10000
    assert a['adoption_interval_eligible'] is False


def test_imports_are_pure_no_optional_runtime():
    # Other suites may legitimately import Pillow during collection. Inspect a
    # fresh isolated interpreter instead of attributing their imports to us.
    root = Path(__file__).resolve().parents[2]
    script = '''
import builtins, sys, socket
from pathlib import Path
root = Path(sys.argv[1])
sys.path[:0] = [str(root), str(root / 'src')]
blocked = {'torch', 'PIL', 'transformers', 'open_clip', 'requests'}
original_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name.split('.')[0] in blocked:
        raise AssertionError('Optional/model/provider import forbidden: ' + name)
    return original_import(name, *args, **kwargs)
def no_socket(*args, **kwargs):
    raise AssertionError('Network access forbidden')
builtins.__import__ = guarded_import
socket.socket = no_socket
socket.create_connection = no_socket
from experiments.visual_collection_selection.protocol import draft_protocol, validate_protocol
from experiments.visual_collection_selection.metrics import score_task
assert validate_protocol(draft_protocol())['ready_for_freeze'] is False
assert score_task([], [], {}, ('dominant_color', 'mark_size')).coverage is None
assert not blocked.intersection(sys.modules)
'''
    result = subprocess.run([sys.executable, '-I', '-B', '-c', script, str(root)],
                            cwd=root, capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == result.stderr == ''


def test_task_score_refuses_forged_derived_values():
    s = score_task(pool(), ['a'], ratings(), AXES)
    with pytest.raises(ProtocolError): replace(s, precision=1.0)
    with pytest.raises(ProtocolError): replace(s, returned_count=True)


def test_authenticated_prefix_through_anchor_is_sufficient():
    p, records, auth = ready_fixture()
    for f in p['families']:
        records[f['id']]['decisions'] = {r: {'i000': True} for r in ['r1', 'r2']}
    assert validate_protocol(p, authenticate=auth)['ready_for_freeze'] is True


def selector_fixture():
    from leaflab.curation import select_collection
    members = copy.deepcopy(pool())
    vectors = {'a': [1., 0., 0.], 'b': [0., 1., 0.], 'c': [0., 0., 1.]}
    features = {}
    for role, letter in [('vlm', 'a'), ('specialist', 'b'), ('initialization', 'c')]:
        identity = dict(encoder_id='clip' if role == 'vlm' else 'dino', checkpoint_sha256=letter*64,
                        preprocessing_id='numeric-fixture', dimensions=3)
        features[role] = dict(identity=identity, original=copy.deepcopy(vectors), reflected=copy.deepcopy(vectors))
    p = dict(schema_version=1, recipe_id='stable_disagreement_coverage_v1', query_id='q',
             members=members, ranked_ids=['a', 'b', 'c'], source_identity=dict(manifest_sha256='d'*64),
             index_identity=dict(index_id='test', source_manifest_sha256='d'*64,
                                 encoders={r: f['identity'] for r, f in features.items()}),
             features=features, mmr_lambda=.7)
    return p, select_collection(p, method_id='C0')


def test_actual_selector_metadata_interface_scores_without_aliases():
    from experiments.visual_collection_selection.metrics import score_selection
    p, selection = selector_fixture()
    assert score_selection(p, selection, ratings(), AXES).precision == pytest.approx(2/12)


@pytest.mark.parametrize('fault', ['modified', 'ineligible', 'bool_count', 'changed_pool', 'changed_source'])
def test_manual_or_conflicting_selector_snapshot_is_not_automatic_metrics(fault):
    from experiments.visual_collection_selection.metrics import score_selection
    p, selection = selector_fixture()
    if fault == 'modified': selection['user_modified'] = True
    if fault == 'ineligible': selection['eligible_for_automatic_metrics'] = False
    if fault == 'bool_count': selection['requested_count'] = True
    if fault == 'changed_pool': selection['pool_ids'] = ['a']
    if fault == 'changed_source': selection['source_identity'] = dict(manifest_sha256='e'*64)
    with pytest.raises(ProtocolError): score_selection(p, selection, ratings(), AXES)


def test_cross_reviewer_pool_mismatch_refuses_even_if_each_condition_pair_matches():
    p = draft_protocol(); left = scores(p); right = scores(p)
    tid = p['tasks'][3]['task_id']
    for side in [left, right]:
        s = side['r2'][tid]
        identity = list(s.pool_identity)
        identity[2] = (identity[2][0], 'other-group', identity[2][2])
        side['r2'][tid] = replace(s, pool_identity=tuple(identity))
    with pytest.raises(ProtocolError, match='pool'): aggregate_comparison(p, left, right)


def test_changed_unselected_rating_refuses_even_with_same_denominator_values():
    p = draft_protocol(); left = scores(p); right = scores(p)
    tid = p['tasks'][3]['task_id']; axes = right['r1'][tid].axes
    rs = {x: dict(relevance=2 if x != 'c' else 0,
                  appearance={a: p['axis_values'][a][0] for a in axes}) for x in ['a', 'b', 'c']}
    rs['b']['appearance'][axes[0]] = p['axis_values'][axes[0]][1]
    rs['b']['appearance'][axes[1]] = 'unclear'
    right['r1'][tid] = score_task(pool(), ['a'], rs, axes)
    assert right['r1'][tid].denominator_values == left['r1'][tid].denominator_values
    with pytest.raises(ProtocolError, match='judgment'): aggregate_comparison(p, left, right)


def test_raw_judgment_digest_is_selection_independent_and_preserves_rater_difference():
    a = score_task(pool(), ['a'], ratings(), AXES)
    b = score_task(pool(), ['b'], ratings(), AXES)
    assert a.judgments_sha256 == b.judgments_sha256
    rs = ratings(); rs['c']['relevance'] = 0
    assert score_task(pool(), ['a'], rs, AXES).judgments_sha256 != a.judgments_sha256


def test_malformed_score_axes_are_typed_contract_error():
    s = score_task(pool(), ['a'], ratings(), AXES)
    with pytest.raises(ProtocolError): replace(s, axes=([], 'mark_size'))


def test_empty_pool_still_validates_query_identity():
    with pytest.raises(ProtocolError): score_task([], [], {}, AXES, query_identity=False)


def test_missing_ordered_anchor_prefix_cannot_hide_an_earlier_candidate():
    p, records, auth = ready_fixture()
    a = records['F01']; a['item_id'] = 'i002'; a['image_sha256'] = f'{3:064x}'; a['group_id'] = 'g2'
    a['decisions'] = {r: {'i000': False, 'i002': True} for r in ['r1', 'r2']}
    with pytest.raises(ProtocolError, match='prefix'): validate_protocol(p, authenticate=auth)


def test_family_bootstrap_retains_three_tasks_together_not_image_rows():
    p = draft_protocol(); left = scores(p); right = scores(p)
    changed = scores(p, ['a', 'b'])
    for rid in left:
        for t in p['tasks']:
            if t['family_id'] == 'F02': left[rid][t['task_id']] = changed[rid][t['task_id']]
    result = family_bootstrap(p, left, right)
    assert result['observed_coverage_delta'] == pytest.approx(1/36)
    assert result['coverage_interval'] == pytest.approx((0, 1/12))
