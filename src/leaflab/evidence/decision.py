"""Historical decision evidence. Reads only pinned, bounded JSON metadata."""
from copy import deepcopy
import html
import json
import math
from pathlib import Path, PurePosixPath
import re

from leaflab.storage.errors import StorageError
from leaflab.storage.files import read_bytes, safe_path

CORE='outputs/reports/2026-09-27_leaf_core_comparison.json'
CORE_SHA='7c2677c0052036ce008a3a55b8b4a9dad8d47e491ff1a23c121595283e21a8f2'
SOURCES={
    'presentation':'outputs/reports/2026-09-25_leaf_presentation_evidence.json',
    'comparison':'outputs/reports/2026-09-24_leaf_model_comparison.json',
    'dino':'outputs/analysis/dino_followup_audit_20260926/comparison_audit.json',
    'cpu_b':'outputs/leaf_adaptation/followup_laptop_b_20260926/cpu_b.json',
    'cpu_compact':'outputs/leaf_reference/deployment_20260924/cpu_benchmark.json',
}
PANELS=(('plantcity','PlantCity',842),('plantseg','PlantSeg',39),('imtiaz','Imtiaz',59))
CONDITIONS=(('cross_source','cross_source_mean','Compact cross-source: three-seed mean'),
    ('dino_b','dino_b_mean','DINO B: three-seed mean'),
    ('qwen_pretrained','qwen_pretrained','Qwen3-VL-4B pretrained'),
    ('qwen_lora','qwen_lora','Qwen3-VL-4B LoRA'),
    ('qwen8b_pretrained','qwen8b_pretrained','Qwen3-VL-8B pretrained'),
    ('qwen8b_lora','qwen8b_lora','Qwen3-VL-8B LoRA'))
LIMITATIONS=[
    'Historical recorded evidence, not a live benchmark or an automatic model recommendation.',
    'PlantCity, PlantSeg and Imtiaz are separate already-examined populations; no pooled headline or untouched-test claim.',
    'Accuracy and macro-F1 are fractions; invalid outputs stay in the governed denominator. Macro-F1 uses all three labels.',
    'Three-training-seed sample SD is not a confidence interval. A seed mean is not the selected executable checkpoint.',
    'CPU timings have different panels and scopes; no direct speed ranking. Missing measurements are null, not zero.',
    'local_cpu identifies the supported adapter, not current asset availability or permission to run it; recorded_only conditions are not executable here.',
    'Imtiaz has one leaf-mold example; per-source evidence does not establish field diagnostic validity.',
]


def _require(condition):
    if not condition: raise ValueError('Evidence contract differs.')


def _read_document(root,path,sha):
    _require(path in (CORE,*SOURCES.values()) and re.fullmatch('[0-9a-f]{64}',sha) is not None)
    raw=read_bytes(safe_path(Path(root).absolute())/path,2*1024**2,sha)
    def unique(pairs):
        result={}
        for key,value in pairs:
            _require(key not in result);result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite metadata')))


def _pointer(document,pointer):
    _require(type(pointer) is str and (not pointer or pointer.startswith('/')))
    if not pointer: return document
    for part in pointer[1:].split('/'):
        part=part.replace('~1','/').replace('~0','~')
        document=document[int(part)] if type(document) is list else document[part]
    return document


def _number(value,maximum=None):
    _require(type(value) in (float,int) and math.isfinite(value) and value>=0
             and (maximum is None or value<=maximum))
    return value


def _blank(key,name,model_id=None,execution='recorded_only'):
    return dict(id=key,model_id=model_id or key,name=name,aggregation=None,accuracy=None,macro_f1=None,
        accuracy_sd=None,macro_f1_sd=None,seed=None,seeds=None,execution=execution,
        checkpoint_bytes=None,checkpoint_sha256=None,cpu_p95_ms=None,cpu_scope=None,
        evidence_refs=[],limitations=[],status='unavailable')


def build_decision_evidence(legacy_root):
    """No inference, asset probing, archive access, current timestamps, or writes."""
    snapshot=dict(schema_version=1,status='unavailable',units='fraction',datasets=[],models=[],limitations=list(LIMITATIONS))
    try:
        core=_read_document(legacy_root,CORE,CORE_SHA)
        _require(core['schema_version']==1 and core['labels']==['early_blight','late_blight','leaf_mold'])
        for dataset,_,n in PANELS: _require(core['datasets'][dataset]['n_images']==n)
    except (OSError,StorageError,ValueError,TypeError,KeyError):
        snapshot['limitations'].append('Accepted evidence metadata is missing, malformed, unsafe or changed; no numeric evidence published.')
        return snapshot
    documents={}
    def resolve(binding):
        key=binding['source'];_require(key in SOURCES)
        source=core['sources'][key]
        _require(source['path']==SOURCES[key])
        if key not in documents: documents[key]=_read_document(legacy_root,source['path'],source['sha256'])
        return _pointer(documents[key],binding['pointer'])
    def refs(bindings):
        out=[dict(path=CORE,sha256=CORE_SHA,pointer='')]
        for binding in bindings:
            source=core['sources'][binding['source']]
            entry=dict(path=source['path'],sha256=source['sha256'],pointer=binding['pointer'])
            if entry not in out: out.append(entry)
        return out
    def bound(record,fields):
        bindings=[]
        for field in fields:
            binding=record['bindings'][field]
            _require(resolve(binding)==record[field]);bindings.append(binding)
        return bindings
    # Timing/storage are selected-state engineering evidence, never attached to seed means.
    for model,name,timing_id in (('compact','Compact selected cross-source','compact_classifier'),
                                  ('dino','DINO B selected','dino_b')):
        item=_blank(model,name,model,'local_cpu')
        try:
            selected=core['primary_checkpoints'][model]
            bindings=bound(selected,('checkpoint_bytes','checkpoint_sha256','seed'))
            _require(type(selected['checkpoint_bytes']) is int and selected['checkpoint_bytes']>0
                     and type(selected['seed']) is int and re.fullmatch('[0-9a-f]{64}',selected['checkpoint_sha256']))
            item.update(checkpoint_bytes=selected['checkpoint_bytes'],checkpoint_sha256=selected['checkpoint_sha256'],
                        seed=selected['seed'],status='available',evidence_refs=refs(bindings))
            timing=core['timing'][timing_id];binding=core['timing_bindings'][timing_id]
            _require(resolve(binding)==timing)
            p95=_number(timing['p95_seconds'])*1000 if model=='compact' else _number(timing['end_to_end_ms']['p95'])
            scope=('Historical compact source-image hashes + decode + ten views + FP32 forward; load/warmup excluded.'
                   if model=='compact' else 'Historical DINO B 12-source-image panel, two passes: preprocessing + forward; separate from compact scope.')
            item.update(cpu_p95_ms=p95,cpu_scope=scope,evidence_refs=refs(bindings+[binding]))
        except (OSError,StorageError,ValueError,TypeError,KeyError,IndexError):
            item['limitations'].append('Some selected-model size/runtime metadata is unavailable or conflicts; absent measurements remain null.')
        snapshot['models'].append(item)
    for condition,key,name in CONDITIONS:
        if condition.startswith('qwen'):
            model=_blank(key,name)
            model['limitations']=['Historical comparison only; no local runtime, checkpoint size or CPU timing admitted here.']
            snapshot['models'].append(model)
    for dataset,name,n in PANELS:
        panel=dict(id=dataset,name=name,n_images=n,scope=('Previously examined PlantSeg test panel' if dataset=='plantseg'
                   else 'Previously examined external descriptive panel'),rows=[])
        for model in ('compact','dino'):
            info=next(x for x in snapshot['models'] if x['id']==model)
            row=_blank(model+'_selected',info['name'],model,'local_cpu')
            try:
                selected=core['primary_checkpoints'][model]
                values=selected['metrics'][dataset]
                bindings=bound(values,('accuracy','macro_f1','correct','n'))
                _require(values['n']==n and type(values['correct']) is int and 0<=values['correct']<=n
                         and abs(values['accuracy']-values['correct']/n)<1e-12)
                bindings+=bound(selected,('seed','checkpoint_sha256'))
                row.update(accuracy=_number(values['accuracy'],1),macro_f1=_number(values['macro_f1'],1),
                    seed=selected['seed'],aggregation='single_selected_checkpoint',status='available',evidence_refs=refs(bindings))
                for key in ('checkpoint_bytes','checkpoint_sha256','cpu_p95_ms','cpu_scope'):
                    row[key]=info[key]
                row['evidence_refs']+= [r for r in info['evidence_refs'] if r not in row['evidence_refs']]
                row['limitations']=list(info['limitations'])
            except (OSError,StorageError,ValueError,TypeError,KeyError,IndexError):
                row['limitations']=['Selected-checkpoint numeric authority missing or conflicting; no result substituted.']
            panel['rows'].append(row)
        for condition,key,name in CONDITIONS:
            row=_blank(key,name)
            try:
                matches=[r for r in core['rows'] if r['dataset_id']==dataset and r['condition_id']==condition]
                _require(len(matches)==1);value=matches[0]
                bindings=bound(value,('accuracy','macro_f1','accuracy_sample_sd','macro_f1_sample_sd','n_images'))
                _require(value['n_images']==n)
                repeated=condition in ('cross_source','dino_b')
                _require(value['aggregation']==('three_training_seed_mean_sample_sd' if repeated else 'single_retained_condition'))
                if repeated:
                    _require(type(value['seeds']) is list and len(value['seeds'])==3 and len(set(value['seeds']))==3)
                    for field in ('accuracy_sample_sd','macro_f1_sample_sd'): _number(value[field],1)
                else: _require(value['accuracy_sample_sd'] is None and value['macro_f1_sample_sd'] is None)
                row.update(accuracy=_number(value['accuracy'],1),macro_f1=_number(value['macro_f1'],1),
                    accuracy_sd=value['accuracy_sample_sd'],macro_f1_sd=value['macro_f1_sample_sd'],
                    aggregation=value['aggregation'],seed=value.get('seed'),seeds=deepcopy(value.get('seeds')),
                    status='available',evidence_refs=refs(bindings),limitations=['Historical condition, not a runnable local checkpoint.'])
            except (OSError,StorageError,ValueError,TypeError,KeyError,IndexError):
                row['limitations']=['Historical numeric authority missing or conflicting; values unavailable.']
            panel['rows'].append(row)
        snapshot['datasets'].append(panel)
    for model in snapshot['models']:
        if model['execution']=='recorded_only':
            rows=[r for p in snapshot['datasets'] for r in p['rows'] if r['id']==model['id'] and r['status']=='available']
            if rows:
                model['status']='available'
                model['evidence_refs']=list({json.dumps(ref,sort_keys=True):ref for r in rows for ref in r['evidence_refs']}.values())
    snapshot['status']='available' if all(r['status']=='available' for p in snapshot['datasets'] for r in p['rows']) else 'partial'
    return snapshot


def _safe_export(value):
    """Reject private paths/secrets rather than emitting hidden source content."""
    if type(value) is dict:
        for key,item in value.items():
            _require(type(key) is str)
            if key=='path':
                _require(type(item) is str and item in (CORE,*SOURCES.values()))
            _safe_export(item)
    elif type(value) is list:
        for item in value: _safe_export(item)
    elif type(value) is str:
        _require(not re.search(r'/(?:Users|home|root)/|[A-Za-z]:[\\/]|sk-[A-Za-z0-9_-]{8,}|-----BEGIN .*PRIVATE KEY',value))
    elif type(value) in (int,float): _require(math.isfinite(value))
    else: _require(value is None or type(value) is bool)


def render_decision_report(snapshot,*,dataset_id,format='html'):
    """Export only one selected population; no photos, scripts, remote assets or rankings."""
    _require(format in ('html','json') and type(snapshot) is dict and snapshot.get('schema_version')==1)
    panels=[p for p in snapshot['datasets'] if p['id']==dataset_id]
    _require(len(panels)==1)
    exported=dict(schema_version=1,status=snapshot['status'],units='fraction',datasets=deepcopy(panels),
                  models=deepcopy(snapshot['models']),limitations=deepcopy(snapshot['limitations']))
    _safe_export(exported)
    if format=='json':
        return (json.dumps(exported,sort_keys=True,ensure_ascii=True,allow_nan=False,indent=2)+'\n').encode()
    escape=lambda x:html.escape(str(x),quote=True)
    panel=panels[0]
    output=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Historical model decision evidence</title>',
        '<body><h1>Historical model decision evidence</h1>',
        f'<h2>{escape(panel["name"])} — {panel["n_images"]} images</h2><p>{escape(panel["scope"])}</p>',
        '<p>Accuracy/F1/SD below are percentages; SD is across training seeds, not a confidence interval. No automatic winner.</p>',
        '<table><thead><tr><th>Condition</th><th>Aggregation / seed</th><th>Accuracy %</th><th>Macro-F1 %</th><th>Accuracy SD</th><th>F1 SD</th><th>Execution</th><th>Checkpoint bytes</th><th>CPU p95 ms</th></tr></thead><tbody>']
    for row in panel['rows']:
        metric=lambda key:'Unavailable' if row[key] is None else f'{100*row[key]:.4f}'
        values=[row['name'],f'{row["aggregation"]} / {row["seed"] or row["seeds"] or "not recorded"}',
                *(metric(k) for k in ('accuracy','macro_f1','accuracy_sd','macro_f1_sd')),
                row['execution'],row['checkpoint_bytes'] if row['checkpoint_bytes'] is not None else 'Unavailable',
                row['cpu_p95_ms'] if row['cpu_p95_ms'] is not None else 'Unavailable']
        output.append('<tr>'+''.join('<td>'+escape(x)+'</td>' for x in values)+'</tr>')
    output.append('</tbody></table><h2>Scope and evidence</h2>')
    for row in panel['rows']:
        output.append('<h3>'+escape(row['name'])+'</h3><p>'+escape(row['cpu_scope'] or 'CPU timing not available')+'</p><ul>')
        for note in row['limitations']: output.append('<li>'+escape(note)+'</li>')
        for ref in row['evidence_refs']:
            output.append('<li>'+escape(ref['path']+' '+ref['pointer']+' SHA-256 '+ref['sha256'])+'</li>')
        output.append('</ul>')
    output.append('<h2>Limitations</h2><ul>'+''.join('<li>'+escape(x)+'</li>' for x in exported['limitations'])+'</ul></body></html>')
    return '\n'.join(output).encode()
