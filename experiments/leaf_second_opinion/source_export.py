"""Closed metadata/result-only TAR stream. Verification never fits or extracts."""
from contextlib import contextmanager
from dataclasses import dataclass,replace
import hashlib
import math
import os
from pathlib import Path
import re
import stat
import tarfile
import time

from .contracts import canonical_bytes,decode_json,sha,digest,require,CollectionError,plain

CAP=512*2**20
CHUNK=65536
ANALYSIS=('admission_header.json','source_items.jsonl','fold_states.jsonl','features.jsonl',
          'fits.jsonl','decisions.jsonl','metrics.jsonl','random_expectations.jsonl','random_summary.jsonl',
          'evaluation_header.json','cost_header.json','cost_policies.jsonl','cost_groups.jsonl','report.json','manifest.json')
ROOT_FILES=('run-manifest.json','approval.json','authority.json','campaign-members.jsonl','campaign.json')


@dataclass(frozen=True)
class ReadOnlyExportContext:
    """Transfer-only bound, not a native study/publication capability.

    Obtain through open_read_only_export_context with an independently retained
    candidate digest. Expiration never restarts study work or upgrades status.
    """
    output_root: Path
    candidate_sha256: str
    _candidate_bytes: bytes
    started_monotonic: float
    deadline_monotonic: float
    clock: object

    @property
    def receipt(self):
        return decode_json(self._candidate_bytes)

    @property
    def identity(self):
        return self.receipt['identity']

    def check_budget(self,incoming_bytes=0):
        now=self.clock()
        require(type(now) in (int,float) and math.isfinite(now)
                and self.started_monotonic<=now<self.deadline_monotonic,'transfer deadline expired/invalid')
        require(type(incoming_bytes) is int and 0<=incoming_bytes<=CAP,'transfer byte cap')


def open_read_only_export_context(run_root,expected_candidate_sha256,*,transfer_seconds,clock=time.monotonic):
    """Open a completed/partial candidate for read-only bounded backup.

    Callable operator path (no native context, no RPC and no extraction):
        context = open_read_only_export_context(root, retained_candidate_sha256,
                                                transfer_seconds=600)
        selected = build_selected_export(root, context.receipt, context=context)
        result = write_export_stream(selected, already_open_sink, context=context)
    Retain result['export_sha256'] independently for verify_export_stream.
    The sink/transport is caller-owned; this function performs no network/write.
    This validates candidate anchoring, not scientific completeness or writer exit.
    """
    require(digest(expected_candidate_sha256),'independent candidate anchor required')
    require(type(transfer_seconds) in (int,float) and math.isfinite(transfer_seconds)
            and 0<transfer_seconds<=14400,'finite transfer bound required (maximum 14400 seconds)')
    started=clock()
    require(type(started) in (int,float) and math.isfinite(started),'finite transfer clock required')
    require(math.isfinite(started+transfer_seconds) and started+transfer_seconds>started,
            'finite representable transfer deadline required')
    root=Path(run_root).absolute()
    raw=_read_member(root,'campaign.json')
    require(sha(raw)==expected_candidate_sha256,'candidate anchor mismatch')
    receipt=decode_json(raw)
    require(type(receipt) is dict and canonical_bytes(receipt)==raw
            and type(receipt.get('identity')) is dict
            and receipt.get('writer_completion_confirmed') is False
            and receipt.get('run_id')==receipt['identity'].get('run_id'), 'canonical candidate identity required')
    context=ReadOnlyExportContext(root,expected_candidate_sha256,raw,started,started+transfer_seconds,clock)
    context.check_budget()
    return context


def _allowed(name):
    return (type(name) is str and (name in ROOT_FILES or name in tuple('analysis/'+n for n in ANALYSIS)
            or name in ('collection/admission.json','collection/run.json','collection/collection.json',
                        'collection/admission-items.jsonl','collection/admission-folds.jsonl',
                        'collection/attempts.jsonl','collection/loads.jsonl','collection/timings.jsonl')
            or re.fullmatch(r'(collection/events|control)/[0-9]{6}\.json',name) is not None))


@dataclass(frozen=True)
class ExportMember:
    path: str
    size: int
    sha256: str

    def __post_init__(self):
        require(_allowed(self.path),'unapproved export member')
        require(type(self.size) is int and 0<=self.size<=CAP and digest(self.sha256),'export size/hash')


@dataclass(frozen=True)
class SelectedExport:
    root: Path
    members: tuple
    identity: object
    receipt_sha256: str

    def __post_init__(self):
        object.__setattr__(self,'members',tuple(self.members))
        names=[m.path for m in self.members]
        require(names==sorted(names) and len(set(names))==len(names),'export ordering/duplicate')
        require(sum(m.size for m in self.members)<=CAP and len(names)<=40000,'export cap')


def _read_member(root,name,limit=CHUNK):
    with _open_member(root,name) as stream:
        require(os.fstat(stream.fileno()).st_size<=limit,'bounded export metadata required')
        raw=bytearray()
        while True:
            part=stream.read(min(CHUNK,limit+1-len(raw)))
            if not part: break
            raw.extend(part)
            require(len(raw)<=limit,'export metadata bound')
        return bytes(raw)


def build_selected_export(run_root,receipt,*,context):
    root=Path(run_root).absolute()
    require(root==Path(context.output_root).absolute(),'export run root conflict')
    context.check_budget()
    candidate_raw=_read_member(root,'campaign.json')
    if isinstance(context,ReadOnlyExportContext):
        require(sha(candidate_raw)==context.candidate_sha256,'candidate anchor changed')
    require(candidate_raw==canonical_bytes(receipt),'candidate receipt conflict')
    require(receipt['identity']==plain(context.identity) and receipt['writer_completion_confirmed'] is False,
            'candidate native identity')
    inventory=_read_member(root,'campaign-members.jsonl',8*2**20)
    require(sha(inventory)==receipt['members_sha256'],'campaign inventory binding')
    members=[]
    for raw in inventory.splitlines(keepends=True):
        require(len(raw)<=CHUNK,'campaign member record bound')
        value=decode_json(raw)
        require(canonical_bytes(value)==raw and set(value)=={'path','size','sha256'},'canonical campaign inventory')
        require(value['path'] not in ('campaign.json','campaign-members.jsonl'),'recursive inventory')
        members.append(ExportMember(**value))
    require(len(members)==receipt['member_count'],'campaign member count')
    members.extend((ExportMember('campaign.json',len(candidate_raw),sha(candidate_raw)),
                    ExportMember('campaign-members.jsonl',len(inventory),sha(inventory))))
    export=SelectedExport(root,tuple(sorted(members,key=lambda m:m.path)),context.identity,sha(candidate_raw))
    for member in export.members:
        context.check_budget()
        h=hashlib.sha256(); count=0
        with _open_member(root,member.path) as stream:
            while True:
                context.check_budget()
                raw=stream.read(CHUNK)
                if not raw: break
                count+=len(raw); require(count<=member.size,'export input oversized'); h.update(raw)
        require(count==member.size and h.hexdigest()==member.sha256,'export input digest')
    return export


def _identity(info):
    return (info.st_dev,info.st_ino,info.st_mode,info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_nlink)


@contextmanager
def _open_member(root,name):
    require(_allowed(name),'closed export path')
    root=Path(root).absolute()
    require(root.resolve()==root,'linked export root')
    fds=[]
    try:
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW); fds.append(fd)
        parts=name.split('/')
        for part in parts[:-1]:
            fd=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd); fds.append(fd)
        before=os.stat(parts[-1],dir_fd=fd,follow_symlinks=False)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'regular single-link export file required')
        data_fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(data_fd,'rb') as stream:
            require(_identity(before)==_identity(os.fstat(stream.fileno())),'export replaced')
            yield stream
            require(_identity(before)==_identity(os.fstat(stream.fileno()))
                    ==_identity(os.stat(parts[-1],dir_fd=fd,follow_symlinks=False)), 'export changed')
    except OSError as error:
        raise CollectionError('export file refused') from error
    finally:
        for fd in reversed(fds): os.close(fd)


def _header(name,size):
    info=tarfile.TarInfo(name); info.size=size; info.mode=0o600; info.mtime=0
    return info.tobuf(format=tarfile.USTAR_FORMAT)


def _write(sink,raw):
    result=sink.write(raw)
    require(result is None or result==len(raw),'short export write')


def write_export_stream(export,sink,*,context):
    context.check_budget()
    if isinstance(context,ReadOnlyExportContext):
        require(export.root==context.output_root and export.receipt_sha256==context.candidate_sha256
                and plain(export.identity)==context.identity,'transfer export anchor conflict')
        require(sha(_read_member(export.root,'campaign.json'))==context.candidate_sha256,'candidate anchor changed')
    inventory=b''.join(canonical_bytes(m) for m in export.members)
    header=dict(schema_version=1,identity=plain(export.identity),receipt_sha256=export.receipt_sha256,
                inventory_sha256=sha(inventory),member_count=len(export.members),
                payload_bytes=sum(m.size for m in export.members),writer_confirmed=False)
    raw_header=canonical_bytes(header)
    require(len(raw_header)<=CHUNK,'export header bound')
    stream_size=sum(512+((n+511)//512)*512 for n in (len(raw_header),len(inventory),*(m.size for m in export.members)))+1024
    require(stream_size<=CAP,'export stream cap')
    for name,raw in (('export.json',raw_header),('inventory.jsonl',inventory)):
        context.check_budget()
        _write(sink,_header(name,len(raw)))
        for i in range(0,len(raw),CHUNK): _write(sink,raw[i:i+CHUNK])
        _write(sink,b'\0'*((-len(raw))%512))
    for member in export.members:
        context.check_budget()
        with _open_member(export.root,member.path) as source:
            require(os.fstat(source.fileno()).st_size==member.size,'export size changed')
            _write(sink,_header(member.path,member.size))
            h=hashlib.sha256(); remaining=member.size
            while remaining:
                context.check_budget()
                raw=source.read(min(CHUNK,remaining)); require(raw,'truncated source')
                h.update(raw); _write(sink,raw); remaining-=len(raw)
            require(h.hexdigest()==member.sha256,'export digest changed')
            _write(sink,b'\0'*((-member.size)%512))
    _write(sink,b'\0'*1024)
    return dict(export_sha256=sha(raw_header),member_count=len(export.members),stream_bytes=stream_size)


def _read_exact(stream,n):
    result=bytearray()
    while n:
        raw=stream.read(min(CHUNK,n)); require(type(raw) is bytes and raw,'truncated export')
        require(len(raw)<=min(CHUNK,n),'oversized stream read')
        result.extend(raw); n-=len(raw)
    return bytes(result)


def _tar_header(stream,name,size=None):
    raw=_read_exact(stream,512)
    try: info=tarfile.TarInfo.frombuf(raw,'utf-8','strict')
    except (ValueError,tarfile.TarError,UnicodeError) as error:
        raise CollectionError('invalid TAR header') from error
    require(info.type==tarfile.REGTYPE and info.name==name and not info.linkname
            and info.size>=0 and info.size<=CAP and (size is None or info.size==size), 'TAR member conflict')
    return info.size


def _padding(stream,size):
    require(_read_exact(stream,(-size)%512)==b'\0'*((-size)%512),'nonzero TAR padding')


def verify_export_stream(stream,expected_export_sha256,destination=None):
    require(destination is None,'extraction not supported; verification is read-only')
    stream=_CountedReader(stream)
    require(digest(expected_export_sha256),'independent export digest required')
    size=_tar_header(stream,'export.json'); require(size<=CHUNK,'header bound')
    raw=_read_exact(stream,size); _padding(stream,size)
    require(sha(raw)==expected_export_sha256,'export trust-anchor mismatch')
    header=decode_json(raw); require(canonical_bytes(header)==raw,'noncanonical export header')
    size=_tar_header(stream,'inventory.jsonl'); require(size<=8*2**20,'inventory bound')
    raw=_read_exact(stream,size); _padding(stream,size)
    require(sha(raw)==header['inventory_sha256'],'inventory digest')
    members=[]
    for line in raw.splitlines(keepends=True):
        require(len(line)<=CHUNK,'inventory record bound')
        value=decode_json(line); require(canonical_bytes(value)==line,'inventory canonical record')
        members.append(ExportMember(**value))
    SelectedExport(Path('/'),tuple(members),header['identity'],header['receipt_sha256'])
    require(len(members)==header['member_count'] and sum(m.size for m in members)==header['payload_bytes'], 'inventory totals')
    by_name={m.path:m for m in members}; documents={}; campaign_inventory=None
    event_number=0; event_tail=None; events=[]; controls=[]; records={}
    for member in members:
        _tar_header(stream,member.path,member.size)
        h=hashlib.sha256(); remaining=member.size; small=bytearray()
        event=member.path.startswith('collection/events/')
        control=member.path.startswith('control/')
        rows=member.path in ('collection/admission-items.jsonl','collection/admission-folds.jsonl','analysis/fits.jsonl')
        pending=b''
        if rows: records[member.path]=[]
        keep=member.path in ROOT_FILES or member.path in ('analysis/manifest.json','collection/collection.json','collection/run.json','collection/admission.json') or event or control
        if keep: require(member.size<=(8*2**20 if member.path=='campaign-members.jsonl' else CHUNK),'semantic header bound')
        while remaining:
            chunk=_read_exact(stream,min(CHUNK,remaining)); h.update(chunk); remaining-=len(chunk)
            if keep: small.extend(chunk)
            if rows:
                lines=(pending+chunk).split(b'\n'); pending=lines.pop()
                require(len(pending)<CHUNK,'semantic record bound')
                for line in lines:
                    require(len(line)+1<=CHUNK,'semantic record bound')
                    value=decode_json(line)
                    require(canonical_bytes(value)==line+b'\n','canonical semantic record')
                    records[member.path].append(value)
                    maximum={'collection/admission-items.jsonl':580,'collection/admission-folds.jsonl':6,'analysis/fits.jsonl':252}
                    require(len(records[member.path])<=maximum[member.path],'semantic row count bound')
        require(not pending,'unterminated semantic record')
        _padding(stream,member.size)
        require(h.hexdigest()==member.sha256,'payload digest mismatch')
        if member.path=='campaign-members.jsonl':
            campaign_inventory=bytes(small)
        elif event:
            value=decode_json(bytes(small)); event_number+=1
            require(value['sequence']==event_number and value['previous_sha256']==event_tail
                    and member.path==f'collection/events/{event_number:06d}.json','collection event chain')
            event_tail=member.sha256
            require(canonical_bytes(value)==bytes(small),'canonical collection event')
            events.append(value)
        elif control:
            value=decode_json(bytes(small))
            require(canonical_bytes(value)==bytes(small) and set(value)=={'sequence','kind','value'}
                    and value['sequence']==len(controls)+1
                    and member.path==f'control/{len(controls)+1:06d}.json','control sequence/canonical')
            controls.append(value)
        elif keep: documents[member.path]=decode_json(bytes(small))
    require(_read_exact(stream,1024)==b'\0'*1024 and stream.read(1)==b'','unexpected/truncated TAR tail')
    require(all(name in by_name for name in ROOT_FILES),'campaign root receipt absent')
    candidate=documents['campaign.json']
    require(by_name['campaign.json'].sha256==header['receipt_sha256']
            and candidate['identity']==header['identity'] and candidate['writer_completion_confirmed'] is False
            and candidate['run_id']==header['identity']['run_id'],'campaign candidate binding')
    require(campaign_inventory is not None and sha(campaign_inventory)==candidate['members_sha256'],'campaign inventory hash')
    issued=[decode_json(line) for line in campaign_inventory.splitlines()]
    require(len(issued)==candidate['member_count'] and len({r['path'] for r in issued})==len(issued),'issued member count')
    require({r['path'] for r in issued}|{'campaign.json','campaign-members.jsonl'}==set(by_name),'unissued extra/missing member')
    for row in issued:
        require(row==plain(by_name[row['path']]),'issued member digest conflict')
    identity=header['identity']
    require(by_name['run-manifest.json'].sha256==identity['manifest_sha256']
            and by_name['approval.json'].sha256==identity['approval_sha256'],'approval/manifest binding')
    require(documents['approval.json']['manifest_sha256']==identity['manifest_sha256']
            and documents['run-manifest.json']['run_id']==identity['run_uuid'],'approval run binding')
    collection=documents.get('collection/collection.json')
    if collection is not None:
        require(collection['admission_sha256']==identity['admission_sha256']
                and collection['event_count']==event_number and collection['event_tail']==event_tail,'collection authority/chain')
        for name,value in collection['output_sha256s'].items():
            require('collection/'+name in by_name and by_name['collection/'+name].sha256==value,'collection member binding')
    if candidate['computation_status']!='complete':
        return dict(verified=True,export_sha256=expected_export_sha256,member_count=len(members),
                    payload_bytes=header['payload_bytes'],writer_confirmed=False,extracted=False,computation_status='partial')
    required={*ROOT_FILES,*('analysis/'+n for n in ANALYSIS),
              *('collection/'+n for n in ('admission.json','admission-items.jsonl','admission-folds.jsonl',
                'run.json','collection.json','attempts.jsonl','loads.jsonl','timings.jsonl'))}
    require(required<=set(by_name) and collection is not None and events and controls,'complete study payloads absent')
    receipt=documents['analysis/manifest.json']
    require(by_name['analysis/manifest.json'].sha256==candidate['analysis_manifest_sha256']
            and receipt['collection_sha256']==candidate['collection_sha256']
            and receipt['identity']==identity and receipt['writer_confirmed'] is False
            and receipt['synthetic'] is False,'analysis receipt binding')
    for name,entry in receipt['outputs'].items():
        require(name in by_name and by_name[name].sha256==entry['sha256'] and by_name[name].size==entry['size'],
                'analysis member binding')
    try:
        _verify_complete(candidate,receipt,documents,records,events,controls,by_name)
    except (KeyError,TypeError,AttributeError) as error:
        raise CollectionError('complete study schema refused') from error
    return dict(verified=True,export_sha256=expected_export_sha256,member_count=len(members),
                payload_bytes=header['payload_bytes'],writer_confirmed=False,extracted=False,computation_status='complete')


class _CountedReader:
    def __init__(self,stream):
        self.stream=stream; self.used=0

    def read(self,n):
        raw=self.stream.read(n)
        require(type(raw) is bytes and len(raw)<=n,'bounded stream read required')
        self.used+=len(raw)
        require(self.used<=CAP,'export stream cap')
        return raw


def _verify_complete(candidate,receipt,documents,records,events,controls,members):
    """Replay existing journal/admission validators; never fit or load tensors."""
    from .contracts import Admission,SourceItem,FoldState,freeze,finite
    from .journal import _reconstruct,_admission_payloads
    from .analysis_admission import admit_collection
    from .selector import build_fit_schedule
    identity=candidate['identity']; header=dict(documents['collection/admission.json'])
    for field,path in (('source_items_sha256','collection/admission-items.jsonl'),
                       ('fold_states_sha256','collection/admission-folds.jsonl')):
        require(header.pop(field)==members[path].sha256,'admission split digest')
    header.update(source_items=tuple(SourceItem(**v) for v in records['collection/admission-items.jsonl']),
                  fold_states=tuple(FoldState(**freeze(v)) for v in records['collection/admission-folds.jsonl']))
    admission=Admission(**freeze(header))
    require(admission.synthetic is False and admission.admission_sha256==identity['admission_sha256']
            and admission.profile_sha256==identity['profile_sha256'],'native authority binding')
    authority=documents['authority.json']; run=documents['collection/run.json']; collection=documents['collection/collection.json']
    require(authority['identity']==identity and authority['bindings']==plain(admission.bindings)
            and run['run_id']==identity['run_id'] and run['native_identity']==identity,'complete run authority')
    require(collection['input_sha256s']==dict(admission.bindings) and collection['run_id']==identity['run_id']
            and collection['synthetic'] is False and collection['status']=='complete','complete collection identity')
    result=_reconstruct(admission,identity['run_id'],events,collection['elapsed_seconds'])
    admit_collection(admission,result)
    expected=dict(_admission_payloads(admission),**{'run.json':canonical_bytes(run)})
    hashes={name:sha(raw) for name,raw in expected.items()}
    for name,rows in (('attempts.jsonl',result.attempts),('loads.jsonl',result.loads),('timings.jsonl',result.timing_events)):
        h=hashlib.sha256()
        for row in rows: h.update(canonical_bytes(row))
        hashes[name]=h.hexdigest()
    require(hashes==collection['output_sha256s'],'journal projection bindings')
    for name,pin in hashes.items():
        require(members['collection/'+name].sha256==pin,'journal projection digest')
    result=replace(result,output_sha256s=tuple(sorted(hashes.items())))
    require(sha(canonical_bytes(result))==candidate['collection_sha256']==receipt['collection_sha256'],
            'complete collection result digest')
    require(receipt['collection_envelope']==dict(collection_sha256=candidate['collection_sha256'],
        collection_manifest_sha256=members['collection/collection.json'].sha256,
        model_workers_reaped=True,collection_durable_ack=True,final_writer_exited=False), 'collection phase ACK binding')
    for name,raw in _admission_payloads(admission).items():
        target={'admission-items.jsonl':'source_items.jsonl','admission-folds.jsonl':'fold_states.jsonl'}.get(name)
        if target: require(members['analysis/'+target].sha256==sha(raw),'analysis admission projection')
    analysis_header={k:v for k,v in plain(admission).items() if k not in ('source_items','fold_states')}
    require(members['analysis/admission_header.json'].sha256==sha(canonical_bytes(analysis_header)),
            'analysis admission header binding')
    require(candidate['counts']==dict(loads=16,attempts=6389,fits=252)
            and receipt['counts']==dict(images=580,production=6380,cold=9,fits=252)
            and candidate['cleanup']==dict(ok=True,unknown=False,remaining=0),'complete counts/cleanup')
    require(finite(candidate['elapsed_seconds']) and candidate['elapsed_seconds']<=14400
            and receipt['started_monotonic']==authority['started_monotonic']==run['started_monotonic']
            and receipt['deadline_monotonic']==authority['deadline_monotonic']
            and 0<receipt['deadline_monotonic']-receipt['started_monotonic']<=14400,'complete original clock')
    require(set(receipt['outputs'])=={'analysis/'+n for n in ANALYSIS if n!='manifest.json'},'complete analysis membership')
    fits=records['analysis/fits.jsonl']; schedule=build_fit_schedule()
    require(len(fits)==len(schedule)==252,'complete fit slots')
    for row,spec in zip(fits,schedule):
        require(all(row[key]==getattr(spec,key) for key in ('phase','held_fold','feature_set','target'))
                and (row['c']==spec.c if spec.phase=='tune' else row['c'] in (.1,1.,10.)), 'fit schedule')
        require(row['fit_ids']==[i.image_id for i in admission.source_items if i.fold in spec.fit_folds]
                and row['evaluation_ids']==[i.image_id for i in admission.source_items
                    if i.fold==(spec.held_fold if spec.phase=='refit' else spec.validation_fold)],'fit partition')
    reserved=[]; finished={}; publications={}; closed=set(); runtime=set(); supervised=False
    load_ids={r.load_id for r in result.loads}
    for event in controls:
        kind,value=event['kind'],event['value']
        if kind=='supervision':
            require(not supervised and type(value) is dict,'supervision observation')
            supervised=True
        elif kind=='runtime_observation':
            require(value['load_id'] in load_ids and value['load_id'] not in runtime
                    and type(value['value']) is dict,'runtime load binding')
            runtime.add(value['load_id'])
        elif kind=='reserve_fit':
            fit=value['fit_id']
            require(fit not in reserved and len(reserved)==len(finished) and len(reserved)<252,'fit reservation sequence')
            reserved.append(fit)
        elif kind=='finish_fit':
            fit=value['fit_id']
            require(reserved and fit==reserved[-1] and fit not in finished and digest(value['record_digest']), 'fit finish sequence')
            finished[fit]=value['record_digest']
        elif kind=='reserve_publication':
            path=value['path']
            require(len(finished)==252 and path in {'analysis/'+n for n in ANALYSIS} and path not in publications,
                    'publication reservation sequence')
            require(value==plain(members[path]),'publication member binding')
            publications[path]=value
        elif kind=='finish_publication':
            path=value['path']
            require(path in publications and path not in closed and value==publications[path],'publication ACK binding')
            if path=='analysis/manifest.json': require(len(closed)==len(ANALYSIS)-1,'manifest must finish last')
            closed.add(path)
        else:
            raise CollectionError('unknown campaign control')
    require(reserved==[r['fit_id'] for r in fits] and len(finished)==252
            and all(finished[r['fit_id']]==sha(canonical_bytes(r)) for r in fits),'fit proof digest')
    require(closed=={'analysis/'+n for n in ANALYSIS} and runtime==load_ids,'complete publication/runtime proof')
