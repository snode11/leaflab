"""Exclusive local-POSIX observation journal and read-only bounded validator.

Hashes detect inconsistency, not a coherent malicious rewrite. No replay/repair.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import uuid

from . import records as r


@contextmanager
def directory(path):
    path=Path(path)
    r.require(path.is_absolute() and '..' not in path.parts, 'absolute real path required')
    fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
    try:
        for part in path.parts[1:]:
            nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=fd)
            os.close(fd); fd=nxt
        before=os.fstat(fd)
        named=os.stat(path,follow_symlinks=False)
        r.require(stat.S_ISDIR(named.st_mode) and (before.st_dev,before.st_ino)==(named.st_dev,named.st_ino))
        yield fd
        named=os.stat(path,follow_symlinks=False)
        r.require((before.st_dev,before.st_ino)==(named.st_dev,named.st_ino),'directory replaced')
    finally:
        os.close(fd)


def make_directory(path):
    with directory(path.parent) as fd:
        os.mkdir(path.name,0o700,dir_fd=fd)
        os.fsync(fd)


def read_file(path, cap=r.JSON_CAP):
    with directory(path.parent) as parent:
        fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=parent)
        try:
            info=os.fstat(fd)
            r.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size<=cap,'unsafe/big file')
            parts=[]; remaining=cap+1
            while remaining:
                chunk=os.read(fd,min(65536,remaining))
                if not chunk: break
                parts.append(chunk); remaining-=len(chunk)
            raw=b''.join(parts)
            end=os.fstat(fd); named=os.stat(path.name,dir_fd=parent,follow_symlinks=False)
            stable=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
            r.require(all(getattr(info,k)==getattr(end,k) for k in stable) and
                      (info.st_dev,info.st_ino)==(named.st_dev,named.st_ino) and len(raw)==info.st_size)
            return raw
        finally:
            os.close(fd)


def atomic(path, raw):
    """No-replace publication; cleanup only the owned temporary inode."""
    with directory(path.parent) as parent:
        temp='.tmp-'+uuid.uuid4().hex
        fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=parent)
        identity=os.fstat(fd)
        try:
            view=memoryview(raw)
            while view:
                n=os.write(fd,view)
                if n<=0: raise OSError('short write')
                view=view[n:]
            os.fsync(fd)
            os.link(temp,path.name,src_dir_fd=parent,dst_dir_fd=parent,follow_symlinks=False)
        finally:
            os.close(fd)
            try:
                current=os.stat(temp,dir_fd=parent,follow_symlinks=False)
                if (current.st_dev,current.st_ino)==(identity.st_dev,identity.st_ino):
                    os.unlink(temp,dir_fd=parent)
            except FileNotFoundError:
                pass
        os.fsync(parent)


def inventory(root):
    files={}; count=0; total=0
    def visit(path, depth):
        nonlocal count,total
        r.require(depth<=3)
        with directory(path) as fd:
            names=os.listdir(fd)
            count+=len(names); r.require(count<=2200,'entry bound')
            for name in names:
                info=os.stat(name,dir_fd=fd,follow_symlinks=False)
                child=path/name
                if stat.S_ISDIR(info.st_mode): visit(child,depth+1)
                else:
                    r.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'unsafe file')
                    total+=info.st_size; r.require(total<=r.TOTAL_CAP,'total cap')
                    files[child.relative_to(root).as_posix()]=info.st_size
    visit(root,0)
    return files,total


def space(root, additional=0, *, output_cap=None, terminal=False):
    cap=r.TOTAL_CAP if output_cap is None else output_cap
    r.require(type(cap) is int and cap in (r.TOTAL_CAP,92*2**20),'output cap')
    total=inventory(root)[1] if root.exists() else 0
    reserve=0 if terminal else 2*r.JSON_CAP
    r.require(total+additional+reserve<=cap,'output allowance')
    r.require(shutil.disk_usage(root if root.exists() else root.parent).free >=
              r.FREE_RESERVE+r.TOTAL_CAP-total,'free disk reserve')


class Journal:
    @classmethod
    def create(cls, root, manifest, *, output_cap=None):
        root=Path(root)
        r.validate_manifest(manifest)
        try:
            with directory(root.parent): pass
        except OSError as exc:
            raise ValueError('real output parent required') from exc
        r.require(not root.exists(),'fresh root required'); space(root,output_cap=output_cap)
        make_directory(root)
        make_directory(root/'blobs'); make_directory(root/'attempts')
        space(root,len(r.canonical(manifest))*2,output_cap=output_cap)
        atomic(root/'manifest.json',r.canonical(manifest))
        obj=cls(); obj.root=root; obj.manifest=r.parse_json(r.canonical(manifest)); obj.attempts=[]
        obj._output_cap=output_cap
        obj.manifest_sha=hashlib.sha256(r.canonical(manifest)).hexdigest()
        return obj

    @property
    def output_cap(self):
        return r.TOTAL_CAP if self._output_cap is None else self._output_cap

    def _space(self, additional=0, *, terminal=False):
        space(self.root,additional,output_cap=self._output_cap,terminal=terminal)

    def begin(self, attempt_id, identity):
        r.text(attempt_id,64)
        r.require(re.fullmatch('[A-Za-z0-9_-]+',attempt_id) is not None)
        ordinal=len(self.attempts)
        r.require(ordinal<24 and (not self.attempts or self.attempts[-1].status=='complete'),'sequence stopped')
        r.validate_identity(identity,self.manifest,ordinal)
        r.require(attempt_id not in [a.attempt_id for a in self.attempts])
        self._space(2*r.JSON_CAP)
        path=self.root/'attempts'/f'{ordinal:03}'
        make_directory(path)
        value=dict(schema_version=1,attempt_id=attempt_id,manifest_sha256=self.manifest_sha,identity=identity)
        atomic(path/'identity.json',r.canonical(value))
        obj=Attempt(self,path,attempt_id,identity)
        self.attempts.append(obj); obj.event('reserved',{})
        return obj


class Attempt:
    def __init__(self,journal,path,attempt_id,identity):
        self.journal,self.path,self.attempt_id=journal,path,attempt_id
        self.identity=r.parse_json(r.canonical(identity)); self.events=[]; self.status=None
        self.last_sha=hashlib.sha256(read_file(path/'identity.json')).hexdigest()

    def blob(self,h,raw):
        r.require(self.status is None,'attempt closed')
        key=r.payload_digest(h,raw); root=self.journal.root
        hp=root/'blobs'/f'{key}.json'; bp=root/'blobs'/f'{key}.bin'
        if hp.exists() or bp.exists():
            r.require(read_file(hp)==r.canonical(h) and read_file(bp,r.TENSOR_CAP)==raw,'dedup conflict')
        else:
            self.journal._space(len(raw)*2+len(r.canonical(h))*2)
            atomic(bp,raw); atomic(hp,r.canonical(h))
        return key

    def event(self,stage,fields):
        r.require(self.status is None and len(self.events)<len(r.STAGES),'attempt closed/event cap')
        r.require(stage==r.STAGES[len(self.events)],'stage order')
        r.stage_fields(stage,fields)
        value=dict(schema_version=1,attempt_id=self.attempt_id,ordinal=self.identity['ordinal'],
                   stage=stage,previous_sha256=self.last_sha,fields=fields)
        raw=r.canonical(value); self.journal._space(len(raw)*2)
        atomic(self.path/f'{len(self.events):03}.json',raw)
        self.events.append(value); self.last_sha=hashlib.sha256(raw).hexdigest()

    def finish(self,status,fields):
        r.require(self.status is None and status in ('complete','incomplete'),'terminal conflict')
        r.closed(fields,() if status=='complete' else ('error_category',))
        if status=='complete': r.require(len(self.events)==len(r.STAGES),'missing stages')
        else: r.require(fields['error_category'] in ('capture_failed','operation_failed','interrupted'))
        decoded=self.events[-1]['fields'] if self.events and self.events[-1]['stage']=='decode_output' else {}
        value=dict(schema_version=1,attempt_id=self.attempt_id,ordinal=self.identity['ordinal'],status=status,
                   last_stage=self.events[-1]['stage'] if self.events else None,
                   final_event_sha256=self.last_sha,
                   generation_returned=any(e['stage']=='generation_returned' for e in self.events),
                   raw_text=decoded.get('raw_text'),parsed_label=decoded.get('parsed_label'),
                   error_category=fields.get('error_category'))
        raw=r.canonical(value)
        self.journal._space(len(raw)*2,terminal=True)
        atomic(self.path/'terminal.json',raw); self.status=status


def ints(payload):
    h,b=payload
    r.require(h['dtype']=='int64')
    return [v[0] for v in struct.iter_unpack('<q',b)]


def tensor_refs(fields, blobs):
    r.closed(fields,r.TENSORS)
    for name,desc in fields.items():
        r.closed(desc,('payload','device','strides')); r.digest_text(desc['payload'])
        r.text(desc['device'],32)
        h,_=blobs[desc['payload']]
        r.require(h['kind']=='tensor' and type(desc['strides']) is list and len(desc['strides'])==len(h['shape']))
        for stride in desc['strides']: r.integer(stride)
        if name=='pixel_values': r.require(h['dtype'] in ('float32','bfloat16'))
        elif name=='attention_mask': r.require(h['dtype'] in ('int64','bool'))
        else: r.require(h['dtype']=='int64')
    ids=blobs[fields['input_ids']['payload']]
    r.require(len(ids[0]['shape'])==2 and ids[0]['shape'][0]==1 and ids[0]['shape'][1]+32<=2048)
    mask=blobs[fields['attention_mask']['payload']]
    r.require(mask[0]['shape']==ids[0]['shape'])
    grid=blobs[fields['image_grid_thw']['payload']]
    r.require(grid[0]['shape']==[1,3] and ints(grid)==[1,24,24])


def evidence(events, blobs, trial, runtime_device):
    """Reconstruct cross-stage bindings without trusting writer state."""
    r.require(runtime_device in ('cpu','cuda:0'),'validated runtime device required')
    values={e['stage']:e['fields'] for e in events}
    if 'template' in values:
        f=values['template']
        r.require(hashlib.sha256(f['rendered'].encode()).hexdigest()==f['prompt_sha256'])
        r.require(r.canonical(f['kwargs'])==r.canonical(dict(tokenize=False,add_generation_prompt=True)))
        # Pure frozen message definition; no model/ML import.
        from .controls import effective_messages
        requested=f['requested']; effective=f['effective']
        r.require(effective_messages(requested,trial)==effective)
    if 'processor_input' in values:
        f=values['processor_input']; r.require(blobs[f['rgb']][0]==r.rgb_header(384,384))
        if trial=='gray_canonical': r.require(blobs[f['rgb']][1]==bytes([128])*(384*384*3),'gray384 identity')
        r.require(r.canonical(f['kwargs'])==r.canonical(dict(text=[values['template']['rendered']],return_tensors='pt',padding=False,
                                   truncation=False,do_resize=False,return_offsets_mapping=False)))
    for stage in ('processor_output','generation_input'):
        if stage in values: tensor_refs(values[stage]['tensors'],blobs)
    if 'generation_input' in values:
        f=values['generation_input']; r.require(f['kwargs']==r.GENERATION)
        # canonical bytes distinguish bool from integers in fixed arguments.
        r.require(r.canonical(f['kwargs'])==r.canonical(r.GENERATION))
        r.require(type(f['eos_ids']) is list and 0<len(f['eos_ids'])<=16)
        for token in f['eos_ids']: r.integer(token)
        r.integer(f['pad_id']); r.require(f['config_source']==dict(eos='model.generation_config',pad='model.generation_config'))
        r.integer(f['image_token_id'])
        r.require(ints(blobs[f['tensors']['input_ids']['payload']]).count(f['image_token_id'])==144,'image token count')
        for key in r.TENSORS:
            r.require(f['tensors'][key]['device']==runtime_device,'generation device differs from profile')
            r.require(f['tensors'][key]['payload']==values['processor_output']['tensors'][key]['payload'])
    if 'output_captured' in values:
        output=blobs[values['output_captured']['sequence']]
        original=blobs[values['generation_input']['tensors']['input_ids']['payload']]
        r.require(output[0]['shape'][0]==1 and len(output[0]['shape'])==2)
        tokens,initial=ints(output),ints(original)
        r.require(tokens[:len(initial)]==initial and 0<len(tokens)-len(initial)<=32)
    if 'decode_input' in values:
        f=values['decode_input']; continuation=blobs[f['continuation']]
        expected=tokens[len(initial):]
        r.require(continuation[0]['shape']==[1,len(expected)] and ints(continuation)==expected)
        r.require(r.canonical(f['kwargs'])==r.canonical(dict(skip_special_tokens=True,clean_up_tokenization_spaces=False)))
        r.require(type(f['eos_positions']) is list)
        for position in f['eos_positions']: r.integer(position,0,31)
        r.require(f['eos_positions']==[i for i,t in enumerate(expected) if t in values['generation_input']['eos_ids']])
        r.require(type(f['cap_reached']) is bool and f['cap_reached']==(len(expected)==32))
    return values


def _validate(root):
    files,_=inventory(root)
    r.require(set(os.listdir(root))=={'manifest.json','blobs','attempts'})
    manifest_raw=read_file(root/'manifest.json'); m=r.parse_json(manifest_raw); r.validate_manifest(m)
    manifest_sha=hashlib.sha256(manifest_raw).hexdigest(); blobs={}; allowed={'manifest.json'}
    blob_names=os.listdir(root/'blobs')
    r.require(all(re.fullmatch('[0-9a-f]{64}\\.(json|bin)',n) for n in blob_names))
    for name in blob_names:
        key=name.split('.')[0]
        if key in blobs: continue
        hp=f'blobs/{key}.json'; bp=f'blobs/{key}.bin'
        h=r.parse_json(read_file(root/hp)); raw=read_file(root/bp,r.TENSOR_CAP)
        r.require(r.payload_digest(h,raw)==key,'payload digest')
        blobs[key]=(h,raw); allowed.update((hp,bp))
    folders=sorted(os.listdir(root/'attempts'))
    r.require(len(folders)<=24 and folders==[f'{i:03}' for i in range(len(folders))])
    rows=[]; stopped=False; attempt_ids=set(); originals={}
    for ordinal,folder in enumerate(folders):
        r.require(not stopped,'attempt after incomplete')
        base=f'attempts/{folder}/'; iraw=read_file(root/(base+'identity.json'))
        value=r.parse_json(iraw); r.closed(value,('schema_version','attempt_id','manifest_sha256','identity'))
        r.integer(value['schema_version'],1,1); r.text(value['attempt_id'],64)
        r.require(value['attempt_id'] not in attempt_ids and value['manifest_sha256']==manifest_sha)
        attempt_ids.add(value['attempt_id']); r.validate_identity(value['identity'],m,ordinal)
        allowed.add(base+'identity.json'); previous=hashlib.sha256(iraw).hexdigest()
        names=sorted(n for n in os.listdir(root/'attempts'/folder) if re.fullmatch('[0-9]{3}\\.json',n))
        r.require(len(names)<=len(r.STAGES) and names==[f'{i:03}.json' for i in range(len(names))])
        r.require(set(os.listdir(root/'attempts'/folder)) <= set(names)|{'identity.json','terminal.json'},'extra attempt path')
        events=[]
        for i,name in enumerate(names):
            raw=read_file(root/(base+name)); event=r.parse_json(raw)
            r.closed(event,('schema_version','attempt_id','ordinal','stage','previous_sha256','fields'))
            r.integer(event['schema_version'],1,1); r.integer(event['ordinal'],ordinal,ordinal)
            r.require(event['attempt_id']==value['attempt_id'] and event['stage']==r.STAGES[i] and event['previous_sha256']==previous)
            r.stage_fields(event['stage'],event['fields']); events.append(event)
            previous=hashlib.sha256(raw).hexdigest(); allowed.add(base+name)
        current=value['identity']; trial=current['trial']
        values=evidence(events,blobs,trial,m['profile']['device'])
        if trial=='gray_canonical':
            r.require(current['supplied_rgb_sha256']==hashlib.sha256(bytes([128])*(448*448*3)).hexdigest())
        else:
            previous_original=originals.setdefault(current['case_id'],dict(supplied=current['supplied_rgb_sha256'],received=None))
            r.require(previous_original['supplied']==current['supplied_rgb_sha256'],'original input changed')
            if 'processor_input' in values:
                rgb=values['processor_input']['rgb']
                if previous_original['received'] is None: previous_original['received']=rgb
                r.require(previous_original['received']==rgb,'original resized pixels changed')
        terminal_path=base+'terminal.json'
        status='incomplete'
        if terminal_path in files:
            terminal=r.parse_json(read_file(root/terminal_path)); allowed.add(terminal_path)
            r.closed(terminal,('schema_version','attempt_id','ordinal','status','last_stage','final_event_sha256',
                              'generation_returned','raw_text','parsed_label','error_category'))
            r.integer(terminal['schema_version'],1,1); r.integer(terminal['ordinal'],ordinal,ordinal)
            r.require(terminal['attempt_id']==value['attempt_id'] and terminal['final_event_sha256']==previous)
            r.require(terminal['last_stage']==(events[-1]['stage'] if events else None))
            r.require(type(terminal['generation_returned']) is bool and terminal['generation_returned']==('generation_returned' in values))
            decoded=values.get('decode_output',{})
            r.require(terminal['raw_text']==decoded.get('raw_text') and terminal['parsed_label']==decoded.get('parsed_label'))
            status=terminal['status']; r.require(status in ('complete','incomplete'))
            if status=='complete': r.require(len(events)==len(r.STAGES) and terminal['error_category'] is None)
            else: r.require(terminal['error_category'] in ('capture_failed','operation_failed','interrupted'))
        stopped=status!='complete'
        rows.append(dict(identity=value['identity'],status=status,evidence=values))
    r.require(set(files)==allowed,'unexpected file')
    return dict(status='complete' if len(rows)==24 and not stopped else 'incomplete',synthetic=m['synthetic'],
                attempts=len(rows),rows=rows,payload_count=len(blobs),comparisons=comparisons(rows))


def comparisons(rows):
    pairs=[]; lookup={(x['identity']['case_id'],x['identity']['trial']):x for x in rows}
    for case in dict.fromkeys(x['identity']['case_id'] for x in rows):
        base=lookup.get((case,'original_canonical'))
        for trial in r.TRIALS[1:]:
            other=lookup.get((case,trial)); complete=bool(base and other and base['status']==other['status']=='complete')
            eq=dict(supplied=None,received=None,vision=None,tokens=None,raw_text=None,parsed_label=None)
            validity=None
            if complete:
                a,b=base['evidence'],other['evidence']
                eq=dict(supplied=base['identity']['supplied_rgb_sha256']==other['identity']['supplied_rgb_sha256'],
                        received=a['processor_input']['rgb']==b['processor_input']['rgb'],
                        vision=a['generation_input']['tensors']['pixel_values']['payload']==b['generation_input']['tensors']['pixel_values']['payload'],
                        tokens=a['decode_input']['continuation']==b['decode_input']['continuation'],
                        raw_text=a['decode_output']['raw_text']==b['decode_output']['raw_text'],
                        parsed_label=a['decode_output']['parsed_label']==b['decode_output']['parsed_label'])
                validity=[a['decode_output']['parsed_label'] is not None,b['decode_output']['parsed_label'] is not None]
            pairs.append(dict(case_id=case,trial=trial,complete=complete,equal=eq,parser_validity=validity))
    return pairs


def validate_run(root):
    try:
        return _validate(Path(root))
    except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,StopIteration,struct.error):
        return dict(status='invalid',error_category='invalid_records')
