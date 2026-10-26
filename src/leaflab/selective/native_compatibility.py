"""Finite CPU compatibility evidence, never scientific collection or app admission."""
import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import time

from leaflab.inference.contracts import canonical
from leaflab.storage.files import directory, write_blob
from leaflab.storage.errors import StorageError
from .contracts import TASK_TEXTS, CONTRAST_TEXTS, probabilities
from .native_inputs import NativePreparation, prepare_native_inputs, write_preparation, load_preparation, _read, _path
from .validation_inputs import require, sha, decode
from .validation_outputs import Journal, encoded, jsonl
from .validation_runner import _Session, _guard, _unit, _counts, StopCollection, sample_resources

COMPATIBILITY_LIMITS=dict(total_seconds=600,rss_bytes=4*2**30,output_bytes=8*2**20,min_free_bytes=15*2**30)
# Main may issue one exact canonical record after review. JSON/env/CLI cannot add it.
COMPATIBILITY_ADMISSIONS=()
NAMES=('inputs.json','arrivals.jsonl','evidence.jsonl','runtime.json','manifest.json')


def compatibility_admission(preparation_root,output_root):
    preparation_root=Path(preparation_root);output_root=Path(output_root)
    require(preparation_root.is_absolute() and output_root.is_absolute(),'absolute_compatibility_roots')
    for raw in COMPATIBILITY_ADMISSIONS:
        record=decode(raw)
        require(canonical(record)==raw,'canonical_admission_required')
        if record['preparation_root']==str(preparation_root) and record['output_root']==str(output_root):
            require(record['limits']==COMPATIBILITY_LIMITS and record['operator'],'compatibility_binding')
            return record
    raise ValueError('compatibility_unavailable')


def _native_spec(spec):
    require(type(spec.get('admission')) is dict and canonical(spec['admission']) in COMPATIBILITY_ADMISSIONS,
            'compatibility_unavailable')
    record=spec['admission']
    require(record['legacy_root']==spec['legacy_root'] and record['input_sha256']==spec['input_sha256']
            and record['runtime']==spec['runtime'] and record['limits']==COMPATIBILITY_LIMITS,
            'compatibility_binding')
    require(record['scope_pins']==spec['scope'],'compatibility_binding')
    if spec['kind']=='fold':
        expected=next((b for b in record['fold_bindings'] if b['fold']==spec['fold']),None)
        require(expected is not None and canonical(expected)==canonical(spec['binding']),'compatibility_binding')


def validate_loaded_identity(spec,value):
    """Validate expected pins before the worker can acknowledge a successful load."""
    require(type(value) is dict,'loaded_identity_required')
    if spec['kind']=='fold':
        require(canonical(value)==canonical(spec['binding']['metadata']),'fold_identity_changed')
        return
    p=spec['scope'];r=spec['runtime']
    require(value.get('schema_version')==1 and value.get('model_id')=='ViT-B-32'
            and value.get('model_revision')=='laion2b_s34b_b79k' and value.get('dimensions')==512)
    require(value.get('checkpoint_sha256')==p['checkpoint_sha256']
            and value.get('checkpoint_bytes')==p['checkpoint_bytes'],'scope_checkpoint_changed')
    require(value.get('tokenizer')==dict(name='ViT-B-32',context_length=77,
        config_sha256=p['config_sha256'],bpe_sha256=p['bpe_sha256']),'scope_tokenizer_changed')
    require(value.get('producer')==dict(adapter_version='openclip-retrieval-v1',
        source_sha256=p.get('source_sha256',{})),'scope_source_changed')
    require(value.get('runtime')==dict(python=r['python'],torch=r['packages']['torch'],
        open_clip=r['packages']['open-clip-torch'],device='cpu',precision='float32',batch_size=1,threads=2),
        'scope_runtime_changed')
    # The unchanged original session verifies the complete native preprocessing config.
    preprocessing=value.get('preprocessing')
    require(type(preprocessing) is dict and type(preprocessing.get('native')) is dict
            and preprocessing['native'] and preprocessing.get('transform')=='native-eval'
            and preprocessing.get('orientation')=='EXIF-transpose-once-before-RGB','native_preprocess_required')


class ScopeCompatibilitySession:
    def __init__(self,spec):
        _native_spec(spec)
        self.spec=spec;self.session=None
    def __enter__(self):
        from leaflab.assistant.retrieval import RetrievalSession
        self.session=RetrievalSession(Path(self.spec['legacy_root']))
        self.session.__enter__()
        return self
    def identity(self):return self.session.identity()
    def encode_text(self,text):return self.session.encode_text(text)
    def encode_image(self,data):return self.session.encode_image(data)
    def __exit__(self,*args):
        if self.session is not None:self.session.__exit__(*args)


class FoldCompatibilitySession:
    def __init__(self,spec):
        _native_spec(spec)
        self.spec=spec;self.adapter=None;self.torch=None;self.previous_threads=None
    def __enter__(self):
        from .fold_adapter import FoldAdapter
        from experiments.leaf_reference.cross_source_train import load_cross_source, _predict, _device
        import torch
        self.torch=torch;self.previous_threads=torch.get_num_threads();torch.set_num_threads(2)
        def predictor(model,records,metadata,device,deadline):
            return _predict(model,records,metadata,_device('cpu'),deadline)
        self.adapter=FoldAdapter(self.spec['binding'],loader=load_cross_source,predictor=predictor)
        try:self.adapter.__enter__()
        except BaseException:
            self.__exit__(None,None,None);raise
        return self
    def identity(self):return json.loads(self.adapter.binding_json)['metadata']
    def predict(self,record,*,deadline):
        value=self.adapter.predict(record,deadline=deadline)
        require(value['reference_label'] is None and value['original_annotation']==record['item']['label_id'])
        return {k:value[k] for k in ('probabilities','predicted_label','identity')}
    def __exit__(self,*args):
        try:
            if self.adapter is not None:self.adapter.__exit__(*args)
        finally:
            if self.torch is not None and self.previous_threads is not None:
                self.torch.set_num_threads(self.previous_threads)
            self.adapter=self.torch=None


def compatibility_worker(pipe,factory,spec):
    session=None
    try:
        session=factory(spec);session.__enter__()
        value=session.identity();validate_loaded_identity(spec,value)
        pipe.send(('loaded',value))
        while True:
            kind,payload=pipe.recv()
            if kind=='close':
                session.__exit__(None,None,None);session=None;pipe.send(('closed',None));return
            try:
                if kind=='texts':value=[session.encode_text(t) for t in TASK_TEXTS+CONTRAST_TEXTS]
                elif kind=='image':value=session.encode_image(payload)
                elif kind=='predict':value=session.predict(payload['record'],deadline=payload['deadline'])
                else:raise ValueError('unknown_operation')
                canonical(value);pipe.send(('result',value))
            except Exception:pipe.send(('failed',None))
    except (Exception,KeyboardInterrupt):
        pass  # No external message, traceback, path or credential is retained.
    finally:
        if session is not None:
            try:session.__exit__(None,None,None)
            except Exception:pass
        pipe.close()


@dataclass(frozen=True)
class _Probe:
    rows: tuple
    input_json: str


def _inputs(preparation,admission=None):
    return dict(artifact_kind='selective-cpu-compatibility',scientific_execution=False,policy_activation=False,
        preparation_sha256=preparation.input_sha256,panel=decode(preparation.panel.input_json),
        bindings=decode(preparation.bindings_json),compatibility_ids=list(preparation.compatibility_ids),
        limits=COMPATIBILITY_LIMITS,task_texts=list(TASK_TEXTS),contrast_texts=list(CONTRAST_TEXTS),
        compatibility_admission=admission)


def _validate(preparation,arrivals,evidence,runtime,complete):
    ids=preparation.compatibility_ids;rows={r.sample_id:r for r in preparation.panel.rows}
    reference_fields=('sample_id','scope','source_id','component_id','original_group_id','fold','true_label','scope_reason')
    require(all(type(a) is dict and set(a)==set(reference_fields)|{'scope_status','specialist_status'}
                for a in arrivals),'compatibility_arrival_shape')
    require(len(arrivals)==len(evidence)==len(ids) and {r['sample_id'] for r in arrivals}==set(ids)
            and {r['sample_id'] for r in evidence}==set(ids),'compatibility_subset_changed')
    a={r['sample_id']:r for r in arrivals}
    for e in evidence:
        row=rows[e['sample_id']];arrival=a[row.sample_id]
        require(row.scope=='U' and arrival['scope']=='U' and arrival['true_label'] is None
                and e['reference_label'] is None and e['original_annotation']==decode(row.original_item_json)['label_id'])
        for key in reference_fields:
            expected=getattr(row,key)
            require(type(arrival[key]) is type(expected) and arrival[key]==expected,'compatibility_arrival_changed')
        for key in ('scope_status','specialist_status'):require(arrival[key]==e[key])
        if e['scope_status']=='success':
            require(type(e['cosines']) is list and len(e['cosines'])==10
                and all(type(v) in (int,float) and math.isfinite(v) and abs(v)<=1.00001 for v in e['cosines']))
            validate_loaded_identity(dict(kind='scope',scope=decode(preparation.bindings_json)['scope'],
                runtime=decode(preparation.bindings_json)['runtime']),decode(e['scope_identity_json']))
        else:require(e['cosines'] is None and e['scope_identity_json'] is None)
        if e['specialist_status']=='success':
            p=probabilities(e['probabilities']);require(e['predicted_label']==('early_blight','late_blight','leaf_mold')[max(range(3),key=p.__getitem__)])
            binding=next(b for b in decode(preparation.bindings_json)['folds'] if b['fold']==row.fold)
            validate_loaded_identity(dict(kind='fold',binding=binding),decode(e['specialist_identity_json']))
        else:require(e['probabilities'] is None and e['predicted_label'] is None and e['specialist_identity_json'] is None)
    require(type(complete) is bool and runtime['complete'] is complete and runtime['counts']==_counts(runtime['events']))
    if complete:
        events=runtime['events'];cleanup=runtime.get('cleanup_events',[])
        folds=sorted({rows[i].fold for i in ids})
        require(runtime['stop_reason'] is None and runtime['cleanup_known'] is True)
        loads=[e for e in events if e['kind'] in ('scope_load','fold_load')]
        require(len(loads)==len(cleanup)==1+len(folds) and loads[0]['kind']=='scope_load'
            and [e['fold'] for e in loads[1:]]==folds)
        for event,c in zip(loads,cleanup):
            require(event['status']=='success' and c['load_attempt_id']==event['attempt_id']
                and c['kind']==event['kind'] and c['fold']==event['fold']
                and type(c['pid']) is int and c['pid']>0 and c['worker_reaped'] is True
                and c['producer_close_acknowledged'] is True,'compatibility_cleanup_unknown')
        require([e['attempt_id'] for e in events]==list(range(len(events))))
        require(all(e['status'] in ('success','failed','invalid_image','invalid_score') for e in events))
        require(runtime['counts']['scope_loads']==1 and runtime['counts']['text_encodes']==10
                and runtime['counts']['image_attempts']==len(ids)
                and runtime['counts']['specialist_attempts']==len(ids)
                and runtime['counts']['image_completed']==len(ids)
                and runtime['counts']['specialist_completed']==len(ids),'compatibility_phase_failed')


def _reuse(preparation,root,admission):
    require({p.name for p in root.iterdir()}==set(NAMES),'compatibility_projection_set')
    raw=_read(root/'manifest.json',65536);m=decode(raw)
    require(raw==encoded(m) and m['artifact_kind']=='selective-cpu-compatibility'
        and m['scientific_execution'] is False and m['policy_activation'] is False
        and m['complete'] is True and m['input_sha256']==preparation.input_sha256,'completed_compatibility_required')
    require(set(m['output_hashes'])==set(m['output_bytes'])==set(NAMES[:-1]))
    projections={}
    for name in NAMES[:-1]:
        projections[name]=_read(root/name,COMPATIBILITY_LIMITS['output_bytes'],m['output_hashes'][name])
        require(len(projections[name])==m['output_bytes'][name])
    require(sum(map(len,projections.values()))+len(raw)<=COMPATIBILITY_LIMITS['output_bytes'])
    require(projections['inputs.json']==encoded(_inputs(preparation,admission)),'compatibility_inputs_changed')
    arrivals=[decode(v) for v in projections['arrivals.jsonl'].splitlines()]
    evidence=[decode(v) for v in projections['evidence.jsonl'].splitlines()]
    runtime=decode(projections['runtime.json'])
    require(projections['arrivals.jsonl']==jsonl(arrivals) and projections['evidence.jsonl']==jsonl(evidence)
            and projections['runtime.json']==encoded(runtime),'compatibility_noncanonical')
    _validate(preparation,arrivals,evidence,runtime,True)
    return dict(m,reused=True,arrivals=arrivals,evidence=evidence,runtime=runtime)


def collect_compatibility(preparation,output_root,*,scope_factory,fold_factory,read_image,monitor,cancelled,
                          clock=time.monotonic,started_monotonic=None,admission=None):
    """Private generated-boundary seam. Public native use additionally requires code admission."""
    started=clock() if started_monotonic is None else started_monotonic
    require(type(preparation) is NativePreparation and not preparation.panel.generated)
    root=Path(output_root)
    if (root/'manifest.json').exists():return _reuse(preparation,root,admission)
    bindings=decode(preparation.bindings_json);rows={r.sample_id:r for r in preparation.panel.rows}
    selected=tuple(rows[i] for i in preparation.compatibility_ids)
    require(0<len(selected)<=3 and all(r.scope=='U' for r in selected)
            and [r.fold for r in selected]==sorted({r.fold for r in selected}))
    input_json=canonical(_inputs(preparation,admission))
    require(len(input_json.encode())+1<COMPATIBILITY_LIMITS['output_bytes'],'evidence_limit')
    journal=Journal(root,_Probe(selected,input_json))
    journal.runtime['started_monotonic']=started
    evidence={r.sample_id:dict(sample_id=r.sample_id,scope_status='not_attempted',specialist_status='not_attempted',
        cosines=None,probabilities=None,predicted_label=None,scope_identity_json=None,specialist_identity_json=None,
        original_annotation=decode(r.original_item_json)['label_id'],reference_label=None) for r in selected}
    deadline=started+COMPATIBILITY_LIMITS['total_seconds'];session=None
    base=dict(legacy_root=bindings['legacy_root'],runtime=bindings['runtime'],scope=bindings['scope'],
        input_sha256=preparation.input_sha256,admission=admission)
    def session_for(factory,spec):
        return _Session(factory,dict(base,**spec),journal=journal,monitor=monitor,cancelled=cancelled,
            clock=clock,deadline=deadline,limits=COMPATIBILITY_LIMITS,worker_target=compatibility_worker)
    try:
        _guard(None,monitor,journal,deadline,clock,cancelled,COMPATIBILITY_LIMITS)
        session=session_for(scope_factory,dict(kind='scope'))
        vectors=session.request('texts',None,stage='scope_text',count=10)
        require(type(vectors) is list and len(vectors)==10,'text_phase_failed')
        for vector in vectors:_unit(vector)
        for row in selected:
            _guard(session.process.pid,monitor,journal,deadline,clock,cancelled,COMPATIBILITY_LIMITS)
            data=read_image(row)
            require(type(data) is bytes and 0<len(data)<=8*2**20 and sha(data)==row.image_sha256,'image_identity_changed')
            v=session.request('image',data,stage='scope_image',sample_id=row.sample_id)
            if v is None:raise StopCollection('scope_image_failed')
            evidence[row.sample_id].update(scope_status='success',cosines=[sum(a*b for a,b in zip(v,t)) for t in vectors],
                scope_identity_json=session.identity)
        session.close(normal=True);session=None
        for row in selected:
            binding=next(b for b in bindings['folds'] if b['fold']==row.fold)
            session=session_for(fold_factory,dict(kind='fold',fold=row.fold,binding=binding))
            item=decode(row.original_item_json)
            record=dict(item=item,scope='U',path=str(_path(Path(preparation.image_root),item['image_path'])))
            value=session.request('predict',dict(record=record,deadline=deadline),stage='specialist',sample_id=row.sample_id)
            if value is None:raise StopCollection('specialist_failed')
            evidence[row.sample_id].update(specialist_status='success',probabilities=value['probabilities'],
                predicted_label=value['predicted_label'],specialist_identity_json=session.identity)
            session.close(normal=True);session=None
        _guard(None,monitor,journal,deadline,clock,cancelled,COMPATIBILITY_LIMITS)
        journal.runtime['complete']=True
    except (StopCollection,ValueError,OSError,StorageError) as error:
        journal.runtime['stop_reason']=str(error) if isinstance(error,StopCollection) else 'integrity_failure'
    except KeyboardInterrupt:
        journal.runtime['stop_reason']='cancelled'
    finally:
        if session is not None:
            try:session.close()
            except StopCollection:journal.runtime['stop_reason']='cleanup_unknown'
        journal.runtime['counts']=_counts(journal.runtime['events'])
        for i,e in evidence.items():
            for key in ('scope_status','specialist_status'):e[key]=journal.arrivals[i][key]
        journal.save()
    arrivals=list(journal.arrivals.values());values=list(evidence.values());runtime=journal.runtime
    _validate(preparation,arrivals,values,runtime,runtime['complete'])
    write_blob(root/'evidence.jsonl',jsonl(values))
    projections={name:_read(root/name,COMPATIBILITY_LIMITS['output_bytes']) for name in NAMES[:-1]}
    m=dict(artifact_kind='selective-cpu-compatibility',scientific_execution=False,policy_activation=False,
        complete=runtime['complete'],input_sha256=preparation.input_sha256,
        output_hashes={k:sha(v) for k,v in projections.items()},output_bytes={k:len(v) for k,v in projections.items()})
    require(sum(map(len,projections.values()))+len(encoded(m))<=COMPATIBILITY_LIMITS['output_bytes'],'evidence_limit')
    write_blob(root/'manifest.json',encoded(m))
    return dict(m,reused=False,arrivals=arrivals,evidence=values,runtime=runtime)


def main(argv=None):
    started=time.monotonic()  # Includes parsing, admission and all retained preflight.
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','check','run'))
    parser.add_argument('--legacy-root',type=Path);parser.add_argument('--preparation',type=Path)
    parser.add_argument('--output',type=Path)
    try:args=parser.parse_args(argv)
    except SystemExit as error:return error.code
    try:
        if args.command=='run':
            require(args.preparation is not None and args.output is not None)
            record=compatibility_admission(args.preparation,args.output)  # Before any read/mkdir/ML import.
            require(args.legacy_root is not None and str(args.legacy_root)==record['legacy_root'])
        else:record=None
        require(args.legacy_root is not None)
        if args.command=='prepare':
            require(args.output is not None)
            p=prepare_native_inputs(args.legacy_root);write_preparation(args.output,p)
        else:
            require(args.preparation is not None)
            p=load_preparation(args.preparation,args.legacy_root)
        if args.command=='run':
            b=decode(p.bindings_json)
            require(record['input_sha256']==p.input_sha256 and record['input_sha256s']==b['input_sha256s']
                and record['runtime']==b['runtime'] and record['compatibility_ids']==list(p.compatibility_ids)
                and record['scope_pins']==b['scope'] and record['fold_bindings']==b['folds']
                and record['bank']==decode(p.panel.input_json)['bank']
                and record['runner_source_sha256s']==decode(p.panel.input_json)['runner_source_sha256s'],
                'compatibility_binding')
            def read_image(row):
                item=decode(row.original_item_json)
                return _read(_path(Path(p.image_root),item['image_path']),8*2**20,row.image_sha256)
            value=collect_compatibility(p,args.output,scope_factory=ScopeCompatibilitySession,
                fold_factory=FoldCompatibilitySession,read_image=read_image,
                monitor=lambda pid:sample_resources(pid,args.output),cancelled=lambda:False,
                started_monotonic=started,admission=record)
            print(canonical({k:value[k] for k in ('artifact_kind','complete','scientific_execution','policy_activation')}))
            return 0 if value['complete'] else 4
        print(canonical(dict(status='prepared' if args.command=='prepare' else 'metadata_verified',
            samples=len(p.panel.rows),selected_u=sum(r.scope=='U' for r in p.panel.rows),
            compatibility_ids=list(p.compatibility_ids),input_sha256=p.input_sha256,native_execution=False,
            compatibility_admitted=False,scientific_execution=False)))
        return 0
    except (ValueError,OSError,KeyError,TypeError,StorageError):
        print('compatibility unavailable or retained integrity refused')
        return 3


if __name__=='__main__':raise SystemExit(main())
