"""Generated metadata fixtures only; no real checkpoint or image execution."""
import copy
import hashlib
import importlib.util
import json
import pytest

LABELS=('early_blight','late_blight','leaf_mold')
CONDITIONS=('equal_uniform','balanced_uniform','equal_guided','balanced_guided','balanced_shuffled')
SEEDS=(17,29,43)

def api():
    assert importlib.util.find_spec('leaflab.recognition.balanced_results'), 'independent v2 result audit missing'
    from leaflab.recognition import balanced_results
    return balanced_results

def fixture():
    items=[]
    for label,count in zip(LABELS,(102,373,105)):
        items.extend(dict(image_id=f'fit-{label}-{i}',label_id=label,role='fit',dataset_id='generated') for i in range(count))
    for label,count,audit in zip(LABELS,(14,101,23),(4,11,4)):
        items.extend(dict(image_id=f'eval-{label}-{i}',label_id=label,role='audit' if i<audit else 'calibration',dataset_id='plantseg' if i<audit else 'plantvillage') for i in range(count))
    manifest=dict(kind='real',items=items)
    results={}
    for seed in SEEDS:
        for condition in CONDITIONS:
            rows=[dict(image_id=r['image_id'],truth=r['label_id'],label=r['label_id'],role=r['role'],dataset_id=r['dataset_id'],condition=condition,seed=seed,method='leaflab_balanced_context_guidance_v2') for r in items if r['role']!='fit']
            # Guided gains one Early Blight but loses two Late Blight examples.
            rows[0]['label']='late_blight'
            if condition=='balanced_guided':
                rows[0]['label']='early_blight';rows[14]['label']='early_blight';rows[15]['label']='early_blight'
            for r in rows:r['raw']=r['label']
            from leaflab.recognition.balanced_run import metrics
            summary=dict(metrics(rows),seed=seed,condition=condition,train_examples=1740,checkpoint_readback='pass',train_seconds=1.,evaluation_seconds=1.)
            summary['by_role']={g:metrics([r for r in rows if r['role']==g]) for g in ('audit','calibration')}
            summary['by_dataset']={g:metrics([r for r in rows if r['dataset_id']==g]) for g in ('plantseg','plantvillage')}
            results[f'{seed}-{condition}']=dict(summary=summary,predictions=rows)
    return manifest,results

def test_complete_three_seed_audit_reports_all_classes_and_tradeoff():
    a=api();manifest,results=fixture();out=a.summarize(manifest,results)
    assert out['runs']==15 and out['evaluation_rows']==138 and out['held_test'] is False
    assert set(out['conditions'])==set(CONDITIONS)
    guided=out['conditions']['balanced_guided']
    assert set(guided['recall'])==set(LABELS)
    assert guided['recall']['early_blight']['mean']==1
    primary=out['contrasts']['balanced_guided_vs_balanced_uniform']
    assert primary['accuracy']['mean']<0 and primary['macro_recall']['mean']>0
    assert primary['recall']['late_blight']['mean']<0
    assert primary['paired']['17']==dict(improved=1,regressed=2,both_correct=135,both_wrong=0)
    assert len(out['cases'])==138 # Three seeds are not 414 independent photos.

@pytest.mark.parametrize('change',['missing','duplicate','order','label','seed','role','count','macro','fit','checkpoint','nan','raw'])
def test_corruption_or_partial_queue_cannot_publish(change):
    a=api();manifest,results=fixture();value=results['17-balanced_guided']
    if change=='missing':results.pop('43-balanced_shuffled')
    elif change=='duplicate':manifest['items'][-1]['image_id']=manifest['items'][-2]['image_id']
    elif change=='order':value['predictions'].reverse()
    elif change=='label':value['predictions'][0]['label']='unknown'
    elif change=='seed':value['predictions'][0]['seed']=29
    elif change=='role':value['predictions'][0]['role']='test'
    elif change=='count':value['summary']['correct']+=1
    elif change=='macro':value['summary']['macro_recall']=1.
    elif change=='fit':value['summary']['train_examples']=580
    elif change=='checkpoint':value['summary']['checkpoint_readback']='unknown'
    elif change=='raw':value['predictions'][0]['raw']=' '+value['predictions'][0]['label']
    else:value['summary']['train_seconds']=float('nan')
    with pytest.raises(ValueError):a.summarize(manifest,results)

@pytest.mark.parametrize('change',['aggregate','paired','primary'])
def test_completed_aggregate_is_checked_not_trusted(change):
    a=api();manifest,results=fixture();report=a.summarize(manifest,results)
    completed=dict(method=a.METHOD,kind='real',held_test=False,seeds=list(SEEDS),epochs=3,
        runs=[results[f'{seed}-{c}']['summary'] for seed in SEEDS for c in CONDITIONS],
        aggregate={c:{'seeds':list(SEEDS),**{k:report['conditions'][c][k] for k in ('accuracy','macro_recall','macro_f1')},'early_blight_recall':report['conditions'][c]['recall']['early_blight']} for c in CONDITIONS})
    completed['paired']={str(s):{f'balanced_guided_vs_{c}':report['contrasts'][f'balanced_guided_vs_{c}']['paired'][str(s)]
        for c in CONDITIONS if c!='balanced_guided'} for s in SEEDS}
    primary=report['contrasts']['balanced_guided_vs_balanced_uniform']['per_seed']
    completed['primary_deltas']={str(s):{**{k:primary[str(s)][k] for k in ('macro_recall','macro_f1','accuracy')},
        'early_blight_recall':primary[str(s)]['recall']['early_blight']} for s in SEEDS}
    completed=copy.deepcopy(completed)
    a.check_completed(completed,results,report)
    if change=='aggregate':completed['aggregate']['balanced_guided']['accuracy']['mean']=1.
    elif change=='paired':completed['paired']['17']['balanced_guided_vs_balanced_uniform']['improved']=99
    else:completed['primary_deltas']['17']['macro_recall']=1.
    with pytest.raises(ValueError):a.check_completed(completed,results,report)

def test_json_archive_reader_requires_exact_pins(tmp_path):
    a=api();root=tmp_path/'saved';root.mkdir()
    raw=b'{"real": false}';(root/'data.json').write_bytes(raw)
    pin=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    assert a.read_pinned(root,'data.json',pin)=={'real':False}
    (root/'data.json').write_bytes(b'{}')
    with pytest.raises(ValueError):a.read_pinned(root,'data.json',pin)
    with pytest.raises(ValueError):a.read_pinned(root,'../data.json',pin)
