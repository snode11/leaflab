"""Small offline GPU handoff, existing bytes only; no image/model decoding."""
import copy
import hashlib
import io
from pathlib import Path,PurePosixPath
import tarfile
from leaflab.storage.files import read_bytes,safe_path
from . import protocol as p
from .workflow import write


def build(repo,queue,base,entries,out,remote_root):
    repo=safe_path(Path(repo).absolute());base=safe_path(Path(base).absolute())
    out=safe_path(Path(out).absolute());remote=PurePosixPath(remote_root)
    p.require(remote.is_absolute() and '..' not in remote.parts and str(remote)==remote_root,'Explicit remote staging root required')
    payload={}
    def add(name,raw):
        p.relative(name);p.require(name not in payload or payload[name]==raw,'Conflicting package member')
        payload[name]=raw
        p.require(sum(map(len,payload.values()))<=128*2**20,'Handoff exceeds modest archive limit')
    for folder in ('src/leaflab','experiments/leaf_reference','experiments/leaf_evidence_audit'):
        for path in sorted((repo/folder).rglob('*')):
            if path.is_file() and path.suffix in ('.py','.txt','.md','.mjs','.html','.css'):
                add(path.relative_to(repo).as_posix(),read_bytes(path,2*2**20))
    for name in ('experiments/__init__.py',):
        if (repo/name).exists():add(name,read_bytes(repo/name,2**20))
    p.require('src/leaflab/audit/protocol.py' in payload,'Missing source package')
    for row in queue['items']:
        for key in ('image','disease_mask'):
            pin=row[key];relative=p.relative(pin['path'])
            add('assets/inputs/'+relative,read_bytes(base/relative,16*2**20,p.sha(pin['sha256'])))
    runtime=copy.deepcopy(entries);routes=[]
    for entry in runtime:
        original=entry['snapshot'];revision=Path(original).name;p.ident(revision);p.ident(entry['family'])
        entry['snapshot']=str(remote/'assets/models'/entry['family']/revision)
        route=dict(family=entry['family'],source=original,destination=entry['snapshot'],files=entry['files'])
        if not any(x['source']==original for x in routes):routes.append(route)
        if entry.get('adapter'):
            pin=entry['adapter'];add('assets/adapter/selected.pt',read_bytes(Path(pin['path']),64*2**20,p.sha(pin['sha256'])))
            pin['path']=str(remote/'assets/adapter/selected.pt')
    add('input-queue.json',(p.canonical(queue)+'\n').encode())
    add('runtime.json',(p.canonical(runtime)+'\n').encode())
    # Routes are provenance and future staging instructions, not copies/downloads.
    out.mkdir(parents=True,exist_ok=False)
    archive=out/'leaf-audit-inputs.tar.gz'
    pins={name:dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()) for name,raw in payload.items()}
    with tarfile.open(archive,'x:gz') as tar:
        for name,raw in sorted(payload.items()):
            info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;tar.addfile(info,io.BytesIO(raw))
    with tarfile.open(archive,'r:gz') as tar:
        members=tar.getmembers();p.require(len(members)==len(pins),'Package count differs')
        for member in members:
            p.require(member.isfile() and member.name in pins,'Unexpected package member')
            raw=tar.extractfile(member).read();pin=pins[member.name]
            p.require(len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],'Package byte readback differs')
    raw=read_bytes(archive,128*2**20)
    receipt=dict(schema_version=1,readback='PASS',files=len(pins),raw_bytes=sum(x['bytes'] for x in pins.values()),
        archive_bytes=len(raw),archive_sha256=hashlib.sha256(raw).hexdigest(),base_model_bytes_included=0,
        remote_root=remote_root,queue_sha256=p.digest(queue),inventory=pins)
    write(out/'receipt.json',receipt);write(out/'existing-model-routes.json',routes)
    return receipt
