"""Durable incomplete reservations and immutable nine-file diagnostic publication."""
from dataclasses import asdict
import csv
import io
import json
import os
from pathlib import Path
import tempfile
import time

from leaflab.inference.contracts import canonical
from leaflab.storage.files import directory, read_bytes, regular, identity, sync_directory, write_blob
from leaflab.storage.errors import StorageError
from .validation_inputs import DeclaredPanel, PanelRow, ScoreRow, decode, require, sha

NAMES = ('inputs.json','arrivals.jsonl','scores.jsonl','boundaries.json','metrics.json',
         'metrics.csv','bootstrap.json','runtime.json','manifest.json')
_ARRIVAL_REFERENCE_FIELDS = ('sample_id','scope','source_id','component_id',
                             'original_group_id','fold','true_label','scope_reason')


def checked_read(path, limit, expected=None):
    try:
        return read_bytes(path,limit,expected)
    except (StorageError,OSError):
        raise ValueError('projection_integrity') from None


def encoded(value):
    def json_value(item):
        if type(item) in (tuple,list):
            return [json_value(x) for x in item]
        if type(item) is dict:
            return {k:json_value(v) for k,v in item.items()}
        return item
    return (canonical(json_value(value))+'\n').encode()


def jsonl(rows):
    return b''.join(encoded(row) for row in sorted(rows,key=lambda row:row['sample_id']))


def _arrival_reference(row):
    return {name:getattr(row,name) for name in _ARRIVAL_REFERENCE_FIELDS}


def checkpoint(root, name, data):
    """Only incomplete journal projections can change; published state never repairs."""
    require(name in ('arrivals.jsonl','runtime.json') and not (root/'manifest.json').exists())
    directory(root)
    path=root/name
    before=regular(path) if path.exists() else None
    fd, temporary=tempfile.mkstemp(prefix='.checkpoint-',dir=root)
    temp=Path(temporary); stamp=os.fstat(fd)
    try:
        require(identity(stamp)==identity(regular(temp)))
        with os.fdopen(fd,'wb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        if before is not None:
            require(identity(regular(path))==identity(before),'journal_changed')
        else:
            require(not path.exists() and not path.is_symlink())
        os.replace(temp,path)
        sync_directory(root)
    finally:
        if temp.exists() and (temp.stat().st_dev,temp.stat().st_ino)==(stamp.st_dev,stamp.st_ino):
            temp.unlink()


class Journal:
    def __init__(self, root, panel, *, execution_reservation=None):
        self.root=Path(root)
        if execution_reservation is None:
            require(not self.root.exists() and not self.root.is_symlink(),'fresh_journal_required')
            directory(self.root,create=True)
        else:
            directory(self.root)
            require(type(execution_reservation) is dict
                    and execution_reservation.get('status')=='reserved'
                    and type(execution_reservation.get('parent_pid')) is int
                    and execution_reservation['parent_pid']>0
                    and execution_reservation['parent_pid']==os.getppid(),
                    'active_parent_reservation_required')
            require({p.name for p in self.root.iterdir()}=={'runtime.json'}
                    and checked_read(self.root/'runtime.json',65536)==
                    encoded(dict(execution_reservation=execution_reservation)),
                    'exact_parent_reservation_required')
        self.inputs=decode(panel.input_json)
        write_blob(self.root/'inputs.json',encoded(self.inputs))
        self.arrivals={r.sample_id:dict(**_arrival_reference(r),
            scope_status='not_attempted',specialist_status='success' if r.scope=='S' else 'not_attempted')
            for r in panel.rows}
        self.runtime=dict(schema_version=1,complete=False,events=[],cleanup_known=True,stop_reason=None,
                          started_monotonic=time.monotonic(),sampled_peak_rss_bytes=None,counts={})
        if execution_reservation is not None:
            self.runtime['execution_reservation']=execution_reservation
        self.save()

    def save(self):
        checkpoint(self.root,'arrivals.jsonl',jsonl(self.arrivals.values()))
        checkpoint(self.root,'runtime.json',encoded(self.runtime))

    def reserve(self,kind,sample_id=None,*,count=1,fold=None):
        require(type(count) is int and count>0)
        token=len(self.runtime['events'])
        self.runtime['events'].append(dict(attempt_id=token,kind=kind,sample_id=sample_id,
                                          count=count,status='reserved',elapsed_seconds=None))
        if kind in ('scope_load','fold_load'):
            require(fold is None if kind=='scope_load' else type(fold) is int and fold in range(3))
            self.runtime['events'][-1]['fold']=fold
        if sample_id is not None:
            row=self.arrivals[sample_id]
            row['scope_status' if kind=='scope_image' else 'specialist_status']='interrupted'
        self.save()  # Must finish before process start or request send.
        return token

    def finish(self,token,status,elapsed=None):
        event=self.runtime['events'][token]
        require(event['status']=='reserved' and status in ('success','failed','invalid_image','invalid_score'))
        event.update(status=status,elapsed_seconds=elapsed)
        if event['sample_id'] is not None:
            self.arrivals[event['sample_id']]['scope_status' if event['kind']=='scope_image'
                                             else 'specialist_status']=status
        self.save()


def _panel(inputs):
    return DeclaredPanel(tuple(PanelRow(**row) for row in inputs['panel']),canonical(inputs),
                         inputs['verification']=='generated')


def _score(row):
    value=dict(row)
    for key in ('cosines','probabilities'):
        if value[key] is not None:
            value[key]=tuple(value[key])
    return ScoreRow(**value)


def _csv(points):
    stream=io.StringIO(newline=''); writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(('arm','target','estimand','slice_kind','slice_id','numerator','denominator','value','status'))
    for arm,targets in sorted(points.items()):
        for target,point in sorted(targets.items()):
            slices={'all':point['metrics'],**point['slices']}
            for slice_id,slices_value in sorted(slices.items()):
                for weighting in ('pooled','weighted'):
                    for metric,r in sorted(slices_value[weighting].items()):
                        writer.writerow((arm,target,weighting,metric,slice_id,r['numerator'],r['denominator'],
                                         '' if r['value'] is None else repr(r['value']),point['status']))
    return stream.getvalue().encode()


def _validate_collection(panel, collection):
    """Cheap completion/provenance checks shared by publication and authenticated reuse."""
    require(type(collection['complete']) is bool and collection['runtime']['complete'] is collection['complete'])
    require(all(type(a) is dict and set(a)==set(_ARRIVAL_REFERENCE_FIELDS)|{'scope_status','specialist_status'}
                for a in collection['arrivals']),'arrival_shape_conflict')
    require({x['sample_id'] for x in collection['arrivals']}=={r.sample_id for r in panel.rows}
            and len(collection['arrivals'])==len(panel.rows))
    scores=tuple(_score(x) for x in collection['scores'])
    require({x.sample_id for x in scores}=={r.sample_id for r in panel.rows} and len(scores)==len(panel.rows))
    by_id={r.sample_id:r for r in scores}
    panel_by_id={r.sample_id:r for r in panel.rows}
    for arrival in collection['arrivals']:
        reference=_arrival_reference(panel_by_id[arrival['sample_id']])
        require(set(arrival)==set(reference)|{'scope_status','specialist_status'}
                and all(key in arrival and type(arrival[key]) is type(value) and arrival[key]==value
                    for key,value in reference.items()),'arrival_reference_conflict')
        row=by_id[arrival['sample_id']]
        require(arrival['scope_status']==row.scope_status and arrival['specialist_status']==row.specialist_status,
                'arrival_score_status_conflict')
    if collection['complete']:
        from .validation_runner import _counts
        runtime=collection['runtime']; events=runtime['events']
        require(runtime.get('cleanup_known') is True and 'stop_reason' in runtime
                and runtime['stop_reason'] is None,'runtime_not_complete')
        fold_count=len({r.fold for r in panel.rows if r.scope=='U'})
        cleanup=runtime.get('cleanup_events')
        require(type(cleanup) is list and len(cleanup)==1+fold_count
                and all(type(e) is dict and type(e.get('pid')) is int and e['pid']>0
                        and e.get('worker_reaped') is True
                        and e.get('producer_close_acknowledged') is True for e in cleanup),
                'producer_cleanup_unconfirmed')
        loads=[e for e in events if e['kind'] in ('scope_load','fold_load')]
        require(len(loads)==len(cleanup)
                and all(type(c.get('load_attempt_id')) is int and c['load_attempt_id']==e['attempt_id']
                        and c.get('kind')==e['kind'] and 'fold' in c and 'fold' in e
                        and type(c['fold']) is type(e['fold']) and c['fold']==e['fold']
                        for c,e in zip(cleanup,loads)),'cleanup_load_identity_conflict')
        for kind,expected_count,units in (('scope_load',1,1),('scope_text',1,10),
                                          ('fold_load',fold_count,1)):
            phase=[e for e in events if e['kind']==kind]
            require(len(phase)==expected_count
                    and all(e['status']=='success' and type(e['count']) is int and e['count']==units
                            and e['sample_id'] is None for e in phase),'producer_phase_not_complete')
        require([e['fold'] for e in loads if e['kind']=='scope_load']==[None]
                and [e['fold'] for e in loads if e['kind']=='fold_load']==
                    sorted({r.fold for r in panel.rows if r.scope=='U'}),'producer_fold_identity_conflict')
        require([e['attempt_id'] for e in events]==list(range(len(events))))
        require(all(e['status'] in ('success','failed','invalid_image','invalid_score') for e in events))
        require(collection['runtime']['counts']==_counts(events),'runtime_count_conflict')
        require(sum(e['kind']=='scope_load' for e in events)==1
                and sum(e['kind']=='scope_text' and e['count']==10 for e in events)==1)
        require(sum(e['kind']=='fold_load' for e in events)==len({r.fold for r in panel.rows if r.scope=='U'}))
        for row in panel.rows:
            for kind,status in (('scope_image',by_id[row.sample_id].scope_status),
                                ('specialist',by_id[row.sample_id].specialist_status)):
                attempts=[e for e in events if e['kind']==kind and e['sample_id']==row.sample_id]
                if kind=='specialist' and row.scope=='S':
                    require(not attempts,'no_supported_forward')
                else:
                    require(len(attempts)==1 and attempts[0]['count']==1 and attempts[0]['status']==status,
                            'planned_attempt_accounting_conflict')
    return scores


def publish_validation(root, *, inputs, collection, evaluation, defer_manifest=False):
    from .evaluation import evaluate_panel
    root=Path(root); panel=_panel(inputs)
    scores=_validate_collection(panel,collection)
    if collection['complete']:
        expected=evaluate_panel(panel,scores)
        require(canonical(expected)==canonical(evaluation),'analysis_reconstruction_failed')
        boundaries=dict(references=expected['references'],points={a:{t:{k:v for k,v in p.items()
            if k not in ('metrics','slices')} for t,p in targets.items()} for a,targets in expected['points'].items()})
        metrics={k:v for k,v in expected.items() if k not in ('bootstrap','scores','references')}
        csv_data=_csv(expected['points']); bootstrap=expected['bootstrap']
    else:
        require(evaluation is None,'partial_has_no_analysis')
        boundaries=metrics=bootstrap=dict(status='unavailable',reason='partial_collection')
        csv_data=b'arm,target,estimand,slice_kind,slice_id,numerator,denominator,value,status\n'
    data={'inputs.json':encoded(inputs),'arrivals.jsonl':jsonl(collection['arrivals']),
        'scores.jsonl':jsonl(collection['scores']),'boundaries.json':encoded(boundaries),
        'metrics.json':encoded(metrics),'metrics.csv':csv_data,'bootstrap.json':encoded(bootstrap),
        'runtime.json':encoded(collection['runtime'])}
    require(sum(map(len,data.values()))<=inputs['limits']['output_bytes'],'output_limit')
    if (root/'manifest.json').exists():
        return reuse_validation(root,expected_inputs=inputs)
    if not root.exists():
        directory(root,create=True)
    else:
        directory(root)
        require(set(p.name for p in root.iterdir()) <= {'inputs.json','arrivals.jsonl','runtime.json'},
                'incomplete_output_requires_preservation')
        require(read_bytes(root/'inputs.json',4*2**20)==data['inputs.json'],'input_conflict')
    for name,value in data.items():
        if name in ('arrivals.jsonl','runtime.json') and (root/name).exists():
            checkpoint(root,name,value)
        else:
            write_blob(root/name,value)
    manifest=dict(schema_version=1,artifact_kind='transductive-selective-diagnostic',
        complete=collection['complete'],verification=inputs['verification'],input_sha256=sha(data['inputs.json']),
        output_hashes={name:sha(value) for name,value in data.items()},
        output_bytes={name:len(value) for name,value in data.items()},policy_activation=False)
    require(type(defer_manifest) is bool,'publication_mode')
    if defer_manifest:
        return manifest
    write_blob(root/'manifest.json',encoded(manifest))
    return manifest


def reuse_validation(root, *, expected_inputs):
    root=Path(root); directory(root)
    require(set(p.name for p in root.iterdir())==set(NAMES),'projection_set_changed')
    manifest_raw=checked_read(root/'manifest.json',65536); manifest=decode(manifest_raw)
    require(encoded(manifest)==manifest_raw and manifest['schema_version']==1
            and manifest['artifact_kind']=='transductive-selective-diagnostic'
            and manifest['policy_activation'] is False and set(manifest['output_hashes'])==set(NAMES[:-1]))
    inputs_raw=checked_read(root/'inputs.json',4*2**20,manifest['input_sha256'])
    require(inputs_raw==encoded(expected_inputs),'input_conflict')
    panel=_panel(expected_inputs)
    lengths=manifest.get('output_bytes')
    require(type(lengths) is dict and set(lengths)==set(NAMES[:-1])
            and all(type(n) is int and n>=0 for n in lengths.values()),'projection_size_map')
    projections={}
    for name in NAMES[:-1]:
        raw=checked_read(root/name,expected_inputs['limits']['output_bytes'],manifest['output_hashes'][name])
        require(len(raw)==lengths[name],'projection_size_conflict')
        projections[name]=raw
    require(manifest['complete'] is True,'partial_never_resumes')
    _validate_collection(panel,dict(complete=manifest['complete'],runtime=decode(projections['runtime.json']),
        arrivals=[decode(line) for line in projections['arrivals.jsonl'].splitlines()],
        scores=[decode(line) for line in projections['scores.jsonl'].splitlines()]))
    return manifest
