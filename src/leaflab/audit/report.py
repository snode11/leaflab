"""Descriptive per-source paired metrics. No fitting or automatic winner selection."""
import copy
from itertools import combinations,permutations
from . import protocol as p

NOTICE=('Exploratory development audit, not an independent test or diagnosis. '
    'Masking may create artifacts; equal area does not match shape or texture. '
    'Label changes measure sensitivity, not biological causality. Missing and invalid outputs stay visible. '
    'Whole-leaf groups, not transformed views, are the unit for future uncertainty estimates.')


def _recognition(rows):
    valid=[(x['label'],x['original']) for x in rows if x['original'] is not None]
    recalls={label:(sum(a==b==label for a,b in valid)/sum(x['label']==label for x in rows)
                    if any(x['label']==label for x in rows) else None) for label in p.LABELS}
    f1=[]
    for label in p.LABELS:
        if not any(x['label']==label for x in rows):continue
        tp=sum(a==b==label for a,b in valid);fp=sum(a!=label and b==label for a,b in valid)
        fn=sum(x['label']==label and x['original']!=label for x in rows)
        f1.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    correct=sum(a==b for a,b in valid)
    return dict(total=len(rows),valid=len(valid),correct=correct,accuracy=correct/len(rows),
        macro_f1_supported=sum(f1)/len(f1) if f1 else None,recall=recalls,
        supported_classes=len(f1),unanswered=len(rows)-len(valid))


def build_report(bundle,records):
    b=p.validate_bundle(bundle);binding=p.digest(b);slots={s['id']:s for s in b['slots']};indexed={}
    for row in records:
        p.require(type(row) is dict and row['slot_id'] in slots and row['slot_id'] not in indexed,'Duplicate or unknown output slot')
        s=slots[row['slot_id']]
        p.require(row['bundle_sha256']==binding and row['image_sha256']==s['image_sha256'] and row['prompt_sha256']==s['prompt_sha256'],'Prediction binding differs')
        p.require(row['status'] in ('returned','failed'),'Unknown prediction status')
        if row['status']=='returned':p.require(type(row['raw_text']) is str and len(row['raw_text'].encode())<=32768)
        else:p.require(row['raw_text'] is None,'Failed output cannot carry an answer')
        indexed[s['id']]=row
    counts=dict(expected=len(slots),returned=0,invalid=0,failed=0,missing=0)
    items={x['id']:{**copy.deepcopy(x),'results':[]} for x in b['items']}
    by_key={}
    for s in b['slots']:
        row=indexed.get(s['id']);status=row['status'] if row else 'missing';raw=row['raw_text'] if row else None
        parsed=p.parse(raw,s) if status=='returned' else None
        counts[status]+=1
        if status=='returned' and parsed is None:counts['invalid']+=1
        result={**copy.deepcopy(s), 'status':status,'raw_text':raw,'parsed_label':parsed,
                'parser_status':'valid' if parsed is not None else 'invalid' if status=='returned' else status}
        items[s['item_id']]['results'].append(result)
        by_key[(s['item_id'],s['condition'],s['variant'],tuple(s['order']),s['answer_format'])]=parsed
    def answer(item,condition,variant='original',order=p.LABELS,fmt='names'):
        return by_key[(item,condition,variant,tuple(order),fmt)]
    summaries=[]
    for c in b['conditions']:
        for source in sorted({x['source'] for x in b['items']}):
            selected=[x for x in b['items'] if x['source']==source];rows=[];matched=[];sens={v:[] for v in p.variants(b['protocol']) if v!='original'};orders=[];ids=[]
            for item in selected:
                key=item['id'];original=answer(key,c['id']);rows.append(dict(label=item['label'],original=original))
                changed={v:answer(key,c['id'],v) for v in sens}
                for v,other in changed.items():
                    if original is not None and other is not None:sens[v].append(other!=original)
                if original is not None and changed['disease_removed'] is not None and changed['control_removed'] is not None:
                    matched.append(int(changed['disease_removed']!=original)-int(changed['control_removed']!=original))
                predictions=[answer(key,c['id'],order=order) for order in permutations(p.LABELS)]
                if all(v is not None for v in predictions):orders.append(len(set(predictions))==1)
                mapped=answer(key,c['id'],fmt='ids')
                if mapped is not None and original is not None:ids.append(mapped==original)
            summaries.append(dict(condition=c['id'],source=source,leaf_groups=len({x['group_id'] for x in selected}),
                recognition=_recognition(rows),evidence=dict(matched_pairs=len(matched),disease_minus_control_flip=sum(matched)/len(matched) if matched else None),
                sensitivity={v:dict(pairs=len(values),flips=sum(values),rate=sum(values)/len(values) if values else None) for v,values in sens.items()},
                option_order=dict(complete_leaves=len(orders),consistent_leaves=sum(orders)),
                answer_ids=dict(pairs=len(ids),same_label=sum(ids))))
    comparisons=[]
    for a,c in combinations(b['conditions'],2):
        for source in sorted({x['source'] for x in b['items']}):
            outcomes=[];evidence_deltas=[];corrected_evidence=dict(higher=0,same=0,lower=0)
            for item in b['items']:
                if item['source']!=source:continue
                before=answer(item['id'],a['id']);after=answer(item['id'],c['id'])
                if before is not None and after is not None:outcomes.append((before==item['label'],after==item['label']))
                six=[answer(item['id'],condition,variant) for condition in (a['id'],c['id'])
                     for variant in ('original','disease_removed','control_removed')]
                if all(value is not None for value in six):
                    bo,bd,bc,ao,ad,ac=six
                    delta=(int(ad!=ao)-int(ac!=ao))-(int(bd!=bo)-int(bc!=bo))
                    evidence_deltas.append(delta)
                    if bo!=item['label'] and ao==item['label']:
                        corrected_evidence['higher' if delta>0 else 'lower' if delta<0 else 'same']+=1
            comparisons.append(dict(before=a['id'],after=c['id'],source=source,matched_originals=len(outcomes),
                corrected=sum(not x and y for x,y in outcomes),regressed=sum(x and not y for x,y in outcomes),
                unchanged_correct=sum(x and y for x,y in outcomes),unchanged_wrong=sum(not x and not y for x,y in outcomes),
                paired_evidence=dict(leaves=len(evidence_deltas),after_minus_before=sum(evidence_deltas)/len(evidence_deltas) if evidence_deltas else None,
                                     corrected_originals=corrected_evidence)))
    notice=NOTICE
    if b['protocol']==p.AUTO_PROTOCOL:
        notice+=' Published disease annotations only, without new human review. Control pixels outside annotations are not verified healthy; whole-leaf/background effects are not measured.'
    return dict(schema_version=1,protocol=b['protocol'],kind=b['kind'],scope=b['scope'],bundle_sha256=binding,
        status='complete' if not counts['missing'] and not counts['failed'] else 'incomplete',counts=counts,
        conditions=copy.deepcopy(b['conditions']),items=list(items.values()),summaries=summaries,comparison=comparisons,
        notice=notice,selection='All manifest leaves; browsing filters never change summary/export populations.')
