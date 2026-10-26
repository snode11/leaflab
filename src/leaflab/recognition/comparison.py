"""Read verified saved prediction JSON; no image, tensor or model execution."""
import hashlib
import json
import math
from pathlib import Path

RELATIVE=Path('outputs/leaf_recognition/automatic_20261013/completed')
CONDITIONS=('whole_lora','grid_lora','random_lora','visual_lora','region_lora')
LABELS=('early_blight','late_blight','leaf_mold')

def require(value,message):
    if not value: raise ValueError(message)

def summarize(manifest,results):
    require(manifest.get('kind')=='real' and set(results)==set(CONDITIONS),'incomplete real comparison')
    items=manifest['items'];ids=[r['image_id'] for r in items]
    require(len(ids)==len(set(ids)),'duplicate image identity')
    require(all(r['role'] in ('fit','audit','calibration') for r in items),'held test is not admitted here')
    evaluation=[r for r in items if r['role']!='fit']
    require(bool(evaluation),'empty comparison')
    expected=[(r['image_id'],r['role'],r['label_id']) for r in evaluation]
    conditions={}
    for c in CONDITIONS:
        v=results[c];rows=v['rows']
        require([(r['image_id'],r['role'],r['truth']) for r in rows]==expected,'prediction pairing mismatch')
        require(all(r['truth'] in LABELS and r['label'] in (*LABELS,None) for r in rows),'unknown label')
        correct=sum(r['label']==r['truth'] for r in rows);invalid=sum(r['label'] is None for r in rows)
        require(v['correct']==correct and v['invalid']==invalid,'summary count mismatch')
        require(all(isinstance(v[k],(int,float)) and math.isfinite(v[k]) and v[k]>=0 for k in ('train_seconds','evaluation_seconds')),'invalid timing')
        groups={}
        for field,key in (('role','by_role'),('dataset_id','by_dataset'),('label_id','by_class')):
            grouped={}
            for item,row in zip(evaluation,rows):
                cell=grouped.setdefault(item[field],dict(correct=0,rows=0))
                cell['rows']+=1;cell['correct']+=int(row['label']==row['truth'])
            groups[key]=grouped
        conditions[c]=dict(correct=correct,rows=len(rows),accuracy=correct/len(rows),invalid=invalid,
            balanced_accuracy=sum(v['correct']/v['rows'] for v in groups['by_class'].values())/len(groups['by_class']),
            train_seconds=v['train_seconds'],evaluation_seconds=v['evaluation_seconds'],**groups)
    pairs={}
    for other in ('whole','grid','random','visual'):
        counts=dict(improved=0,regressed=0,both_correct=0,both_wrong=0)
        for a,b in zip(results['region_lora']['rows'],results[other+'_lora']['rows']):
            aa=a['label']==a['truth'];bb=b['label']==b['truth']
            counts['both_correct' if aa and bb else 'both_wrong' if not aa and not bb else 'improved' if aa else 'regressed']+=1
        pairs['region_vs_'+other]=counts
    cases=[dict(image_id=item['image_id'],dataset=item['dataset_id'],role=item['role'],truth=item['label_id'],
        predictions={c:results[c]['rows'][i]['label'] for c in CONDITIONS}) for i,item in enumerate(evaluation)]
    return dict(available=True,kind='real',schema='leaflab_saved_comparison_v1',held_test=False,
        evaluation_rows=len(evaluation),fit_images=len(items)-len(evaluation),
        conditions=conditions,paired=pairs,cases=cases,
        limitations=['Development comparison, not a held-out test.',
            'One training seed; no demonstrated generalization improvement.',
            'Baseline and controls used different execution kernels; timings are not a matched benchmark.',
            'Saved predictions are not live analysis of a new upload.'])

def read_comparison(project):
    root=Path(project)/RELATIVE
    if not root.exists():return dict(available=False)
    require(root.resolve()==root.absolute(),'unsafe comparison directory')
    names=['manifest.json','final-bundle-readback.json']+[c+'.json' for c in CONDITIONS]
    pinpath=root/'source-pins.json'
    require(pinpath.is_file() and not pinpath.is_symlink() and pinpath.stat().st_size<32768,'missing comparison pins')
    pins=json.loads(pinpath.read_text());values={}
    for name in names:
        path=root/name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size<2*1024**2,'invalid saved prediction file')
        raw=path.read_bytes();pin=pins[name]
        require(len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],'saved prediction checksum mismatch')
        values[name]=json.loads(raw)
    receipt=values['final-bundle-readback.json']
    require(receipt.get('kind')=='real' and receipt.get('held_test') is False and
        receipt.get('checkpoint_tensor_validation')=='all_five_finite_and_provenance_pass','bundle validation missing')
    result=summarize(values['manifest.json'],{c:values[c+'.json'] for c in CONDITIONS})
    result['manifest_sha256']=receipt['manifest_sha256']
    return result
