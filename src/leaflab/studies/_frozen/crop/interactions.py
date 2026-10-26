"""Descriptive, truth-informed partner effects with fixed crop-slot controls."""
from itertools import combinations
from leaflab.studies._frozen.score.protocol import require, LABELS
from leaflab.studies._frozen.score.analysis import vector
from .protocol import NAMES

FIXED_DISEASE_SCHEMA='fixed_disease_contrasts_v1'
REPORTING_EPSILON=1e-6  # Descriptive nats bucket, NOT an estimate of model noise.


def fixed_disease_contrasts(scores,truth_index,candidate_count):
    """Exploratory difference-in-differences; no extra inference or new policy."""
    require(type(truth_index) is int and 0<=truth_index<3,'invalid truth index')
    require(type(candidate_count) is int and 2<=candidate_count<=6,'invalid candidate count')
    for pair,values in scores.items():
        require(isinstance(pair,tuple) and len(pair)==2 and all(type(i) is int for i in pair)
                and 0<=pair[0]<pair[1]<candidate_count,'invalid ordered pair')
        vector(values);require(all(v<=0 for v in values),'invalid positive log probability')
    rivals=[i for i in range(3) if i!=truth_index];rows=[];unavailable=[];planned=0
    for quad in combinations(range(candidate_count),4):
        for focal,partners,slot in ((quad[:2],quad[2:],0),(quad[2:],quad[:2],1)):
            a,b=focal;x,y=partners
            pairs=[tuple(sorted(p)) for p in ((a,x),(b,x),(a,y),(b,y))]
            planned+=1;identity=dict(crops=[a,b,x,y],focal_slot=slot)
            missing=[list(p) for p in pairs if p not in scores]
            if missing:
                unavailable.append(dict(**identity,missing_pairs=missing));continue
            deltas=[]
            for k in rivals:
                ax,bx,ay,by=[scores[p][truth_index]-scores[p][k] for p in pairs]
                deltas.append([ax-bx,ay-by])
            rows.append(dict(**identity,delta_by_competitor=deltas,
                             interaction_by_competitor=[dx-dy for dx,dy in deltas]))
    return dict(schema=FIXED_DISEASE_SCHEMA,competing_labels=[LABELS[k] for k in rivals],
        planned_contrasts=planned,contrasts=rows,unavailable=unavailable,
        reporting_epsilon_nats=REPORTING_EPSILON,
        above_reporting_epsilon_by_competitor=[sum(abs(r['interaction_by_competitor'][k])>REPORTING_EPSILON
            for r in rows) if rows else None for k in range(2)],
        materiality_established=False,
        caution='Reporting epsilon is not a model-noise, significance or usefulness threshold; raw residuals alone do not prove beneficial complementarity.')


def partner_dependence(margins,correct):
    indices=sorted({i for pair in margins for i in pair});reversals=[];eligible=0
    for quad in combinations(indices,4):
        # Both focal crops must retain one slot; both partners retain the other.
        for focal,partners,slot in ((quad[:2],quad[2:],0),(quad[2:],quad[:2],1)):
            a,b=focal;x,y=partners
            pairs=[tuple(sorted(p)) for p in ((a,x),(b,x),(a,y),(b,y))]
            eligible+=1;ax,bx,ay,by=(margins[p] for p in pairs)
            dx,dy=ax-bx,ay-by
            if not (dx>0 and dy<0 or dx<0 and dy>0):continue
            ca,cb,cc,cd=(correct[p] for p in pairs)
            correctness_reversal=(ca and not cb and cd and not cc) or (cb and not ca and cc and not cd)
            reversals.append(dict(focal=list(focal),partners=list(partners),focal_slot=slot,
                delta_by_partner=[dx,dy],smallest_absolute_delta=min(abs(dx),abs(dy)),
                compared_pairs=[list(p) for p in pairs],correctness_reversal=bool(correctness_reversal)))
    return dict(eligible_comparisons=eligible,reversals=reversals,numeric_threshold=0,
        complementarity_proven=False,
        caution='Strict sign changes are descriptive; small differences may be numerical sensitivity, not useful complementarity.')


def across_seeds(cases):
    grouped={}
    for case in cases:grouped.setdefault(case['image_id'],[]).append(case)
    rows=[]
    for image_id,values in grouped.items():
        require(len(values)==3 and {v['checkpoint'] for v in values}==set(NAMES),'three-seed consistency coverage differs')
        pair_sets=[{tuple(p['pair']) for p in c['pairs'] if p['correct']} for c in values]
        signatures=[];useful_signatures=[]
        for case in values:
            signs=set();useful=set()
            for r in case['partner_dependence']['reversals']:
                signature=(*r['focal'],*r['partners'],r['focal_slot'],r['delta_by_partner'][0]>0)
                signs.add(signature)
                if r['correctness_reversal']:useful.add(signature)
            signatures.append(signs);useful_signatures.append(useful)
        fixed_signatures=[]
        for case in values:
            extension=case.get('fixed_disease_interactions')
            if extension is None:continue
            signs=set()
            for r in extension['contrasts']:
                for label,residual in zip(extension['competing_labels'],r['interaction_by_competitor']):
                    if abs(residual)>REPORTING_EPSILON:
                        signs.add((*r['crops'],r['focal_slot'],label,residual>0))
            fixed_signatures.append(signs)
        rows.append(dict(image_id=image_id,source=values[0]['source'],truth=values[0]['truth'],
            original_wrong_seed_count=sum(v['original']!=v['truth'] for v in values),
            opportunity_seed_count=sum(v['original']!=v['truth'] and v['correct_pairs']>0 for v in values),
            correct_pair_intersection=[list(p) for p in sorted(set.intersection(*pair_sets))],
            correct_pair_union=[list(p) for p in sorted(set.union(*pair_sets))],
            same_orientation_reversals_all_three=len(set.intersection(*signatures)),
            same_orientation_correctness_reversals_all_three=len(set.intersection(*useful_signatures)),
            same_sign_fixed_disease_residuals_all_three=len(set.intersection(*fixed_signatures)) if len(fixed_signatures)==3 else None,
            independent_confirmation=False,learnability_proven=False))
    return rows
