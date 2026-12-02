from dataclasses import replace
import hashlib
import json
import math
import random

import pytest
from tests.leaflab._support.selective_validation_generated import panel_and_scores
from leaflab.selective.evaluation import diagnostic_scores, matched_boundary, fixed_weights, evaluate_panel, paired_bootstrap, interval
from leaflab.selective.validation_inputs import DeclaredPanel, panel_inputs, cached_identity
from leaflab.inference.contracts import LABELS, canonical


def test_global_cdfs_controls_and_raw_values():
    panel, scores = panel_and_scores()
    result = diagnostic_scores(panel,scores)
    assert len(result['references']['scope']['values']) == 5
    assert len(result['references']['msp']['values']) == 5
    first = result['rows'][0]
    assert first['scores']['candidate'] == 1
    assert first['scores']['msp'] == .8
    assert first['scores']['margin'] == pytest.approx(.7)
    assert first['scores']['mcm'] == pytest.approx(1/3)
    assert first['scores']['entropy'] == pytest.approx(.8*math.log(.8)+.2*math.log(.1))


def test_clip_failure_does_not_erase_msp_and_arrivals():
    panel, scores = panel_and_scores()
    scores = (replace(scores[0],scope_status='failed',cosines=None,scope_identity_json=None),)+scores[1:]
    result = evaluate_panel(panel,scores)
    assert result['points']['msp']['0.9']['supported_accepted'] == 3
    assert result['points']['candidate']['1.0']['status'] == 'infeasible'
    assert result['arrivals']['supported'] == 4
    assert result['references']['scope']['missing'] == 1


def test_compact_failure_is_not_wrong_and_scope_cannot_answer():
    panel, scores = panel_and_scores()
    scores = (replace(scores[0],specialist_status='failed',probabilities=None,
                      predicted_label=None,specialist_identity_json=None),)+scores[1:]
    result = evaluate_panel(panel,scores)
    assert result['points']['accept_all']['1.0']['supported_accepted'] == 3
    assert result['points']['scope']['1.0']['status'] == 'infeasible'
    assert result['arrivals']['unknown_correctness'] == 1


def test_tie_boundary_same_rule_for_unsupported_and_floor():
    panel, scores = panel_and_scores()
    rows = diagnostic_scores(panel,scores)['rows']
    point = matched_boundary(tuple(rows),arm='msp',target=.9)
    ordered = sorted([r for r in rows if r['scope']=='S'],key=lambda r:r['tie'])
    assert point['selected_ids'] == [r['sample_id'] for r in ordered[:3]]
    u = next(r for r in rows if r['scope']=='U')
    assert point['unsupported_ids'] == ([u['sample_id']] if u['tie']<=ordered[2]['tie'] else [])


def test_weights_keep_whole_mixed_component():
    panel,_ = panel_and_scores(mixed=True)
    w = fixed_weights(panel)
    assert sum(w.values()) == pytest.approx(1)
    assert w[panel.rows[0].sample_id] == pytest.approx(1/8)
    assert w[panel.rows[-1].sample_id] == pytest.approx(1/8)


def test_zero_unsupported_and_zero_k_are_null_not_perfect():
    panel,scores = panel_and_scores(supported=1,unsupported=0)
    value = evaluate_panel(panel,scores)['points']['candidate']['0.9']
    assert value['k'] == 0
    assert value['metrics']['pooled']['s_risk']['value'] is None
    assert value['metrics']['pooled']['u_false_acceptance']['value'] is None
    assert value['metrics']['pooled']['s_correct_yield']['value'] == 0


def test_interval_guard_and_linear_percentiles():
    assert interval([0.]*9499)['ci95'] is None
    assert interval(list(range(10000)))['ci95'] == pytest.approx([249.975,9749.025])


def test_bootstrap_matches_independent_whole_group_oracle():
    panel,scores = panel_and_scores(mixed=True)
    scored = diagnostic_scores(panel,scores)
    result = paired_bootstrap(panel,scored)
    rng = random.Random(20261007)
    groups = sorted({r.component_id for r in panel.rows})
    lookup = {r['sample_id']:r for r in scored['rows']}
    series = []
    for _ in range(10000):
        draw = []
        for occurrence in range(len(groups)):
            group = groups[rng.randrange(len(groups))]
            for row in panel.rows:
                if row.component_id == group:
                    value = dict(lookup[row.sample_id])
                    value['tie'] = tuple(value['tie'])+(row.source_id,occurrence)
                    draw.append(value)
        n = sum(r['scope']=='S' for r in draw); k = math.floor(.9*n)
        risks = []
        for arm in ('candidate','msp'):
            eligible = sorted([r for r in draw if r['scope']=='S'],
                              key=lambda r:(-r['scores'][arm],r['tie']))
            accepted = eligible[:k]
            risks.append(sum(not r['correct'] for r in accepted)/k if k else None)
        series.append(None if None in risks else risks[0]-risks[1])
    assert result['series']['s_risk'] == series
    assert result['draws'] == 10000
    assert result['cdf_refitted'] is False
    assert result['boundary_recomputed_each_draw'] is True
    assert result == paired_bootstrap(panel,scored)


def test_duplicate_or_missing_score_is_integrity_refusal():
    panel,scores = panel_and_scores()
    with pytest.raises(ValueError):
        diagnostic_scores(panel,scores[:-1])
    with pytest.raises(ValueError):
        diagnostic_scores(panel,scores+(scores[0],))


def test_arm_specific_u_valid_rejection_excludes_clip_failure():
    panel,scores=panel_and_scores()
    scores=scores[:-1]+(replace(scores[-1],scope_status='failed',cosines=None,scope_identity_json=None),)
    points=evaluate_panel(panel,scores)['points']
    assert points['candidate']['0.9']['metrics']['pooled']['u_valid_rejection']['denominator']==0
    assert points['candidate']['0.9']['missing_scores']['U']==1
    assert points['msp']['0.9']['metrics']['pooled']['u_valid_rejection']['denominator']==1


def test_infeasible_point_and_observed_contrast_are_withheld():
    panel,scores=panel_and_scores()
    scores=(replace(scores[0],scope_status='failed',cosines=None,scope_identity_json=None),)+scores[1:]
    result=evaluate_panel(panel,scores)
    point=result['points']['candidate']['1.0']
    assert point['metrics']['pooled']['u_false_acceptance']['value'] is None
    assert point['metrics']['pooled']['u_false_acceptance']['reason']=='infeasible_coverage'
    assert point['metrics']['weighted']['s_correct_yield']['value'] is None
    failed=tuple(replace(s,scope_status='failed',cosines=None,scope_identity_json=None) for s in scores)
    assert evaluate_panel(panel,failed)['bootstrap']['intervals']['u_false_acceptance']['observed'] is None


def test_multisource_mixed_bootstrap_all_four_contrasts_independent():
    panel,scores=panel_and_scores(12,4,mixed=True)
    rows=[]; changed=[]; held=[]
    for i,(row,score) in enumerate(zip(panel.rows,scores)):
        source='source-a' if row.component_id=='generated:mixed' or i%2==0 else 'source-b'
        item=dict(json.loads(row.original_item_json),dataset_id=source)
        rows.append(replace(row,source_id=source,original_item_json=canonical(item)))
        top=.55+.1*(i%4); label=(i+(i%3==0))%3
        p=[(1-top)/2]*3;p[label]=top
        cosine=.1+.045*(15-i)
        changed.append(replace(score,probabilities=tuple(p),predicted_label=LABELS[label],
            cosines=tuple([cosine]*3+[.2]*7)))
        if row.scope=='S':
            held.append(dict(item,labels=list(LABELS),probabilities=p,predicted_label=LABELS[label],
                fold=row.fold,arm='cross_source',synthetic=False))
    changed[0]=replace(changed[0],scope_status='failed',cosines=None,scope_identity_json=None)
    panel=DeclaredPanel(tuple(rows),canonical(panel_inputs(tuple(rows),held_rows=tuple(held),generated=True)),True)
    changed=[replace(score,specialist_identity_json=cached_identity(panel,row)) if row.scope=='S' else score
             for row,score in zip(rows,changed)]
    scored=diagnostic_scores(panel,tuple(changed)); result=paired_bootstrap(panel,scored)
    # Independent sampling, selection and ratios: no production bootstrap/metrics helper.
    groups={source:sorted({r.component_id for r in rows if r.source_id==source}) for source in ('source-a','source-b')}
    lookup={r['sample_id']:r for r in scored['rows']}; rng=random.Random(20261007)
    oracle={k:[] for k in result['series']}
    for _ in range(10000):
        draw=[]
        for source in sorted(groups):
            for occurrence in range(len(groups[source])):
                component=groups[source][rng.randrange(len(groups[source]))]
                for row in rows:
                    if row.component_id==component:
                        value=dict(lookup[row.sample_id]); value['tie']=tuple(value['tie'])+(source,occurrence)
                        draw.append(value)
        k=math.floor(.9*sum(r['scope']=='S' for r in draw)); selected={}; feasible=True
        for arm in ('candidate','msp'):
            available=sorted([i for i,r in enumerate(draw) if r['scope']=='S' and r['scores'][arm] is not None],
                             key=lambda i:(-draw[i]['scores'][arm],draw[i]['tie']))
            feasible &= len(available)>=k
            accepted=set(available[:k])
            if feasible and k:
                boundary=draw[available[k-1]]
                accepted.update(i for i,r in enumerate(draw) if r['scope']=='U' and r['scores'][arm] is not None
                    and (r['scores'][arm]>boundary['scores'][arm] or
                         r['scores'][arm]==boundary['scores'][arm] and r['tie']<=boundary['tie']))
            selected[arm]=accepted
        for weighted in (False,True):
            for metric in ('s_risk','u_false_acceptance'):
                values=[]
                for arm in ('candidate','msp'):
                    weight=lambda i:draw[i]['weight'] if weighted else 1
                    if metric=='s_risk':
                        denominator=sum(weight(i) for i in selected[arm] if draw[i]['scope']=='S')
                        numerator=sum(weight(i) for i in selected[arm] if draw[i]['scope']=='S' and draw[i]['correct'] is False)
                    else:
                        denominator=sum(weight(i) for i,r in enumerate(draw) if r['scope']=='U')
                        numerator=sum(weight(i) for i in selected[arm] if draw[i]['scope']=='U')
                    values.append(numerator/denominator if feasible and denominator else None)
                name=('weighted_' if weighted else '')+metric
                oracle[name].append(None if None in values else values[0]-values[1])
    for key,series in oracle.items():
        assert result['series'][key]==pytest.approx(series)
        assert result['intervals'][key]['defined']==sum(x is not None for x in series)
        valid=sorted(x for x in series if x is not None)
        if len(valid)<9500:
            assert result['intervals'][key]['ci95'] is None
        else:
            def q(p):
                position=(len(valid)-1)*p;lo=math.floor(position);hi=math.ceil(position)
                return valid[lo]+(valid[hi]-valid[lo])*(position-lo)
            assert result['intervals'][key]['ci95']==pytest.approx([q(.025),q(.975)])
    assert any(x is None for x in oracle['s_risk'])
    assert len({x for x in oracle['weighted_s_risk'] if x is not None})>5


def test_declared_group_support_and_conditional_denominators_visible():
    panel,scores=panel_and_scores(mixed=True)
    scores=(replace(scores[0],scope_status='failed',cosines=None,scope_identity_json=None),)+scores[1:]
    result=evaluate_panel(panel,scores)
    assert result['group_support']['generated-source']['scored_groups']==4
    assert result['group_support']['generated-source']['sizes']==[1,1,1,2]
    point=result['points']['candidate']['0.9']
    assert point['conditional']['score_valid_supported']==3
    assert point['conditional']['unknown_correctness_supported']==0


@pytest.mark.parametrize('change',['vector','producer'])
def test_saved_supported_evidence_cannot_be_substituted(change):
    panel,scores=panel_and_scores()
    if change=='vector':
        scores=(replace(scores[0],probabilities=(.1,.8,.1),predicted_label='late_blight'),)+scores[1:]
    else:
        scores=(replace(scores[0],specialist_identity_json=canonical({'wrong':'producer'})),)+scores[1:]
    with pytest.raises(ValueError):
        diagnostic_scores(panel,scores)
