"""Independent, metadata-only audit of the full v2 development comparison.

No torch/PIL imports, training, model allocation, winner selection or test access.
"""
import hashlib
import json
import math
from pathlib import Path

LABELS=('early_blight','late_blight','leaf_mold')
CONDITIONS=('equal_uniform','balanced_uniform','equal_guided','balanced_guided','balanced_shuffled')
SEEDS=(17,29,43)
METHOD='leaflab_balanced_context_guidance_v2'


def require(ok,message):
    if not ok:raise ValueError(message)


def stats(rows):
    require(bool(rows) and all(r['truth'] in LABELS and r['label'] in (*LABELS,None) for r in rows),'invalid labels')
    classes={}
    for label in LABELS:
        support=sum(r['truth']==label for r in rows)
        predicted=sum(r['label']==label for r in rows)
        correct=sum(r['truth']==r['label']==label for r in rows)
        require(support>0,'missing class support')
        classes[label]=dict(rows=support,correct=correct,recall=correct/support,f1=2*correct/(support+predicted))
    correct=sum(r['truth']==r['label'] for r in rows)
    return dict(rows=len(rows),correct=correct,invalid=sum(r['label'] is None for r in rows),
        accuracy=correct/len(rows),macro_recall=sum(v['recall'] for v in classes.values())/3,
        macro_f1=sum(v['f1'] for v in classes.values())/3,by_class=classes)


def spread(values):
    return dict(mean=sum(values)/len(values),min=min(values),max=max(values))


def summarize(manifest,results):
    require(manifest.get('kind')=='real','real development manifest required')
    items=manifest['items'];ids=[r['image_id'] for r in items]
    require(len(ids)==len(set(ids)),'duplicate image identity')
    require(all(r['role'] in ('fit','audit','calibration') and r['label_id'] in LABELS for r in items),'unexpected split or label')
    fit=[r for r in items if r['role']=='fit'];evaluation=[r for r in items if r['role']!='fit']
    require(len(fit)==580 and len(evaluation)==138,'frozen cohort differs')
    require([sum(r['label_id']==c for r in fit) for c in LABELS]==[102,373,105],'Fit class counts differ')
    require([sum(r['label_id']==c for r in evaluation) for c in LABELS]==[14,101,23],'development class counts differ')
    require(sum(r['role']=='audit' for r in evaluation)==19,'audit support differs')
    names={f'{seed}-{condition}' for seed in SEEDS for condition in CONDITIONS}
    require(set(results)==names,'all fifteen runs required')
    expected=[(r['image_id'],r['label_id'],r['role'],r['dataset_id']) for r in evaluation]
    computed={};conditions={}
    for seed in SEEDS:
        for condition in CONDITIONS:
            name=f'{seed}-{condition}';value=results[name];summary=value['summary'];rows=value['predictions']
            require([(r['image_id'],r['truth'],r['role'],r['dataset_id']) for r in rows]==expected,'prediction pairing differs')
            require(all(r['method']==METHOD and r['condition']==condition and r['seed']==seed for r in rows),'prediction method identity differs')
            require(all(type(r['raw']) is str and r['label']==(r['raw'] if r['raw'] in LABELS else None)
                        for r in rows),'exact raw-label parser differs')
            require(summary['seed']==seed and summary['condition']==condition and summary['train_examples']==1740
                    and summary['checkpoint_readback']=='pass','incomplete training/checkpoint')
            require(all(type(summary[k]) in (int,float) and math.isfinite(summary[k]) and summary[k]>=0
                        for k in ('train_seconds','evaluation_seconds')),'invalid timing')
            actual=stats(rows)
            require(all(summary[k]==v for k,v in actual.items()),'reported metrics differ from predictions')
            for field,key in (('role','by_role'),('dataset_id','by_dataset')):
                groups={g:stats([r for r in rows if r[field]==g]) for g in sorted({r[field] for r in rows})}
                require(summary[key]==groups,'subgroup metrics differ')
            computed[name]=actual
    for condition in CONDITIONS:
        values=[computed[f'{seed}-{condition}'] for seed in SEEDS]
        conditions[condition]=dict(seeds=list(SEEDS),
            **{k:spread([v[k] for v in values]) for k in ('accuracy','macro_recall','macro_f1')},
            recall={c:spread([v['by_class'][c]['recall'] for v in values]) for c in LABELS},
            per_seed={str(seed):computed[f'{seed}-{condition}'] for seed in SEEDS})
    contrasts={}
    for a,b in [('balanced_guided','balanced_uniform'),('balanced_guided','balanced_shuffled'),
                ('equal_guided','equal_uniform'),('balanced_uniform','equal_uniform'),
                ('balanced_guided','equal_guided'),('balanced_guided','equal_uniform')]:
        deltas={};pairs={}
        for seed in SEEDS:
            aa,bb=computed[f'{seed}-{a}'],computed[f'{seed}-{b}']
            deltas[str(seed)]={k:aa[k]-bb[k] for k in ('accuracy','macro_recall','macro_f1')}
            deltas[str(seed)]['recall']={c:aa['by_class'][c]['recall']-bb['by_class'][c]['recall'] for c in LABELS}
            counts=dict(improved=0,regressed=0,both_correct=0,both_wrong=0)
            for x,y in zip(results[f'{seed}-{a}']['predictions'],results[f'{seed}-{b}']['predictions']):
                xx,yy=x['label']==x['truth'],y['label']==y['truth']
                counts['both_correct' if xx and yy else 'both_wrong' if not xx and not yy else 'improved' if xx else 'regressed']+=1
            pairs[str(seed)]=counts
        contrasts[a+'_vs_'+b]=dict(per_seed=deltas,paired=pairs,
            **{k:spread([v[k] for v in deltas.values()]) for k in ('accuracy','macro_recall','macro_f1')},
            recall={c:spread([v['recall'][c] for v in deltas.values()]) for c in LABELS})
    cases=[dict(image_id=r['image_id'],truth=r['label_id'],role=r['role'],dataset=r['dataset_id'],
        predictions={str(seed):{c:results[f'{seed}-{c}']['predictions'][i]['label'] for c in CONDITIONS} for seed in SEEDS})
        for i,r in enumerate(evaluation)]
    return dict(schema='leaflab_balanced_results_v2',available=True,kind='real',held_test=False,
        runs=15,evaluation_rows=138,fit_images=580,seeds=list(SEEDS),conditions=conditions,
        contrasts=contrasts,cases=cases,limitations=[
            'Exposed development data, not an untouched test.',
            'Three adapter seeds reuse the same 138 photos and frozen scorer; they are not independent cohorts.',
            'No automatic winner or deployment promotion; gains and class regressions must both be reported.'])


def check_completed(completed,results,report):
    require(completed.get('method')==METHOD and completed.get('kind')=='real'
            and completed.get('held_test') is False and completed.get('seeds')==list(SEEDS)
            and completed.get('epochs')==3,'completed protocol differs')
    require(completed['runs']==[results[f'{seed}-{c}']['summary'] for seed in SEEDS for c in CONDITIONS],'completed run summaries differ')
    expected={c:dict(seeds=list(SEEDS),**{k:report['conditions'][c][k] for k in ('accuracy','macro_recall','macro_f1')},
                    early_blight_recall=report['conditions'][c]['recall']['early_blight']) for c in CONDITIONS}
    require(completed['aggregate']==expected,'completed aggregates differ')
    expected_pairs={str(s):{f'balanced_guided_vs_{c}':report['contrasts'][f'balanced_guided_vs_{c}']['paired'][str(s)]
        for c in CONDITIONS if c!='balanced_guided'} for s in SEEDS}
    require(completed['paired']==expected_pairs,'completed paired counts differ')
    primary=report['contrasts']['balanced_guided_vs_balanced_uniform']['per_seed']
    expected_primary={str(s):{**{k:primary[str(s)][k] for k in ('macro_recall','macro_f1','accuracy')},
        'early_blight_recall':primary[str(s)]['recall']['early_blight']} for s in SEEDS}
    require(completed['primary_deltas']==expected_primary,'completed primary differences differ')


def read_pinned(root,name,pin):
    root=Path(root).absolute();path=root/name
    require(Path(name).name==name and path.is_file() and not path.is_symlink()
            and path.resolve()==path and path.stat().st_size<=2*1024**2,'unsafe saved JSON')
    raw=path.read_bytes()
    require(len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],'saved JSON checksum differs')
    return json.loads(raw)
