"""Truth-aware offline accounting, never an inference-time selection policy."""
import re
from leaflab.studies._frozen.score.protocol import LABELS, require, digest
from leaflab.studies._frozen.score.analysis import vector, predict, metrics, contrast
from .protocol import validate_protocol, NAMES, RULES
from .interactions import partner_dependence, across_seeds, fixed_disease_contrasts, FIXED_DISEASE_SCHEMA
from leaflab.recognition.geometry import iou


def validate_exports(protocol,exports,*,complete=True):
    require(set(exports)==set(NAMES),'three equal-uniform exports required')
    expected=[(r['image_id'],p) for r in protocol['photos'] for p in r['pool']['pairs']]
    pixel_pins={};token_counts=None
    for name in NAMES:
        rows=exports[name]
        actual=[(r['image_id'],r['pair']) for r in rows]
        if complete:require(actual==expected,'missing/duplicate/unordered pair scores')
        else:
            keys={(i,tuple(p)) for i,p in actual}
            require(len(keys)==len(actual) and actual==[(i,p) for i,p in expected if (i,tuple(p)) in keys],
                    'invalid/duplicate/unordered partial pair scores')
        for row in rows:
            require(set(row)=={'image_id','pair','scores','token_counts','view_sha256'},'score fields differ')
            vector(row['scores']);require(all(s<=0 for s in row['scores']),'invalid positive log probability')
            counts=row['token_counts']
            require(isinstance(counts,list) and len(counts)==3
                    and all(type(n) is int and 2<=n<=33 for n in counts),'answer token counts differ')
            if token_counts is None:token_counts=counts
            require(counts==token_counts,'answer lengths changed across pairs or checkpoints')
            hashes=row['view_sha256']
            require(isinstance(hashes,list) and len(hashes)==3
                    and all(isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s) for s in hashes),'invalid view identity')
            for index,sha in zip([-1,*row['pair']],hashes):
                key=(row['image_id'],index)
                require(pixel_pins.setdefault(key,sha)==sha,'view pixels changed across pairs or seeds')


def paired(truths,changed,original):
    result=dict(fixed=0,regressed=0,both_correct=0,both_wrong=0)
    for t,c,o in zip(truths,changed,original):
        result['both_correct' if c==t and o==t else 'both_wrong' if c!=t and o!=t
               else 'fixed' if c==t else 'regressed']+=1
    return result


def partial_coverage(protocol,exports):
    """Coverage/lower bounds only; missing outputs never become negative evidence."""
    validate_protocol(protocol);require(set(exports)<=set(NAMES),'unexpected partial checkpoint')
    values={n:exports.get(n,[]) for n in NAMES};validate_exports(protocol,values,complete=False)
    by_checkpoint={};planned=sum(len(p['pool']['pairs']) for p in protocol['photos'])
    for name,rows in values.items():
        indexed={}
        for row in rows:indexed.setdefault(row['image_id'],{})[tuple(row['pair'])]=predict(row['scores'],[0,0,0])
        rules={r:dict(planned=len(protocol['photos']),available=0,unavailable=0,
                      paired_with_original=0,fixed_observed=0,regressed_observed=0) for r in RULES}
        corrected=lower_bound=full=0
        for photo in protocol['photos']:
            preds=indexed.get(photo['image_id'],{});truth=photo['label_id'];base=preds.get((0,1))
            any_correct=truth in preds.values();lower_bound+=any_correct
            corrected+=base is not None and base!=truth and any_correct
            full+=len(preds)==len(photo['pool']['pairs'])
            for rule,counts in rules.items():
                pred=preds.get(tuple(photo['pool']['rules'][rule]))
                counts['available']+=pred is not None;counts['unavailable']+=pred is None
                if pred is not None and base is not None:
                    counts['paired_with_original']+=1
                    counts['fixed_observed']+=pred==truth and base!=truth
                    counts['regressed_observed']+=pred!=truth and base==truth
        by_checkpoint[name]=dict(planned_photos=len(protocol['photos']),planned_pairs=planned,evaluated_pairs=len(rows),
            photos_with_any_pair=len(indexed),fully_scored_photos=full,observed_corrected_original_errors=corrected,
            opportunity_lower_bound_photo_count=lower_bound,rules=rules)
    return dict(schema='leaflab_crop_partial_coverage_v1',complete=False,protocol_sha256=digest(protocol),
        no_opportunity_conclusion_allowed=False,full_population_performance_metrics_available=False,
        caution='Observed correct pairs are lower bounds; missing pairs and missing originals are unavailable, not incorrect.',
        by_checkpoint=by_checkpoint)


def summarize(cases):
    truths=[c['truth'] for c in cases];base=[c['original'] for c in cases]
    oracle=[t if c['correct_pairs'] else o for t,o,c in zip(truths,base,cases)]
    rules={}
    for rule in RULES:
        pred=[c['rules'][rule] for c in cases]
        rules[rule]=dict(metrics=metrics(truths,pred),**contrast(truths,pred,base),
            by_class={label:paired([t for t in truths if t==label],
                [p for t,p in zip(truths,pred) if t==label],[b for t,b in zip(truths,base) if t==label]) for label in LABELS})
    errors=[c for c in cases if c['original']!=c['truth']]
    correctable=lambda c,n:any(p['correct'] and p['replacement_count']==n for p in c['pairs'])
    return dict(original=metrics(truths,base),oracle_correctness=metrics(truths,oracle),rules=rules,
        archived_greedy=metrics(truths,[c['archived_greedy'] for c in cases]),
        scoring_vs_archived=contrast(truths,base,[c['archived_greedy'] for c in cases]),
        recoverable_original_errors=sum(c['original']!=c['truth'] and c['correct_pairs']>0 for c in cases),
        original_correct_with_harmful_alternative=sum(c['original']==c['truth'] and c['correct_pairs']<c['pair_count'] for c in cases),
        replacement_opportunity=dict(one_replacement_correctable=sum(correctable(c,1) for c in errors),
            two_replacement_correctable=sum(correctable(c,2) for c in errors),
            requires_two_replacements=sum(correctable(c,2) and not correctable(c,1) for c in errors)),
        recoverable_with_original_iou=sum(any(p['correct'] and p['satisfies_original_iou'] for p in c['pairs']) for c in errors),
        recoverable_only_with_relaxed_iou=sum(c['correct_pairs']>0 and not any(p['correct'] and p['satisfies_original_iou'] for p in c['pairs']) for c in errors),
        oracle_errors_missed_by_rule={rule:sum(c['correct_pairs']>0 and c['rules'][rule]!=c['truth'] for c in errors) for rule in RULES},
        oracle_errors_missed_by_all_rules=sum(c['correct_pairs']>0 and all(c['rules'][r]!=c['truth'] for r in RULES) for c in errors),
        slot_controlled_partner_effects=dict(eligible=sum(c['partner_dependence']['eligible_comparisons'] for c in cases),
            reversals=sum(len(c['partner_dependence']['reversals']) for c in cases),
            photos_with_reversal=sum(bool(c['partner_dependence']['reversals']) for c in cases),
            correctness_reversals=sum(sum(r['correctness_reversal'] for r in c['partner_dependence']['reversals']) for c in cases)),
        opportunity_by_class={label:dict(support=sum(t==label for t in truths),
            original_errors=sum(c['truth']==label and c['original']!=label for c in cases),
            recoverable=sum(c['truth']==label and c['original']!=label and c['correct_pairs']>0 for c in cases),
            original_correct_with_harm=sum(c['truth']==label and c['original']==label
                and c['correct_pairs']<c['pair_count'] for c in cases)) for label in LABELS})


def analyze(protocol,exports):
    validate_protocol(protocol);validate_exports(protocol,exports)
    cases=[];by_checkpoint={}
    for name in NAMES:
        indexed={}
        for row in exports[name]:indexed.setdefault(row['image_id'],[]).append(row)
        greedy={r['image_id']:r['label'] for r in protocol['parent']['archived_greedy'][name]}
        local=[]
        for photo in protocol['photos']:
            rows=indexed[photo['image_id']];truth=photo['label_id'];truth_index=LABELS.index(truth)
            pred=[predict(r['scores'],[0,0,0]) for r in rows]
            margins=[r['scores'][truth_index]-max(s for i,s in enumerate(r['scores']) if i!=truth_index) for r in rows]
            partner=partner_dependence({tuple(r['pair']):m for r,m in zip(rows,margins)},
                                       {tuple(r['pair']):p==truth for r,p in zip(rows,pred)})
            rules={k:pred[photo['pool']['pairs'].index(p)] for k,p in photo['pool']['rules'].items() if k!='original'}
            case=dict(checkpoint=name,image_id=photo['image_id'],truth=truth,source=photo['dataset_id'],
                original=pred[0],archived_greedy=greedy[photo['image_id']],rules=rules,
                pair_count=len(rows),correct_pairs=pred.count(truth),correct_pair_fraction=pred.count(truth)/len(rows),
                partner_dependence=partner,
                fixed_disease_interactions=fixed_disease_contrasts(
                    {tuple(r['pair']):r['scores'] for r in rows},truth_index,len(photo['pool']['boxes'])),
                pairs=[dict(pair=r['pair'],prediction=p,correct=p==truth,truth_margin=m,margin_delta=m-margins[0],
                            replacement_count=2-len(set(r['pair']) & {0,1}),
                            iou=iou(*(photo['pool']['boxes'][i] for i in r['pair'])),
                            satisfies_original_iou=iou(*(photo['pool']['boxes'][i] for i in r['pair']))<=.25)
                       for r,p,m in zip(rows,pred,margins)])
            cases.append(case);local.append(case)
        by_checkpoint[name]=dict(pooled=summarize(local),by_source={source:summarize([c for c in local if c['source']==source])
                            for source in sorted({c['source'] for c in local})})
    return dict(schema='leaflab_crop_opportunity_results_v1',kind=protocol['kind'],held_test=False,
        exploratory_analysis_extensions=[FIXED_DISEASE_SCHEMA],
        protocol_sha256=digest(protocol),scores_sha256=digest(exports),training_updates=0,oracle_deployable=False,
        unique_photos=len(protocol['photos']),repeated_seeds_are_independent_photos=False,
        by_checkpoint=by_checkpoint,cases=cases,cross_seed_consistency=across_seeds(cases),limitations=protocol['limitations'])
