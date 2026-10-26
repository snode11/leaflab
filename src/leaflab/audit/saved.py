"""Explicit off-instance admission and authenticated app readers. No image decoding."""
import hashlib
from pathlib import Path
from leaflab.storage.files import read_bytes,safe_path
from . import protocol as p
from .workflow import load_bundle,load_records,write
from .report import build_report

BASE='outputs/leaf_evidence_audit'


def _folder(root,example):
    return safe_path(Path(root).absolute())/BASE/('example' if example else 'saved')


def admit(root,bundle_root,records_path,*,example=False):
    """No overwrite: copy bounded saved outputs and verify bytes before admission."""
    source=safe_path(Path(bundle_root).absolute());b=load_bundle(source);rows=load_records(records_path)
    p.require(b['kind']==('generated' if example else 'development'),'Generated examples must remain separate from real audits')
    report=build_report(b,rows);out=_folder(root,example)
    p.require(sum(x['bytes'] for x in b['images'].values())<=256*2**20,'Audit demo archive exceeds 256 MiB; use a separately reviewed preservation route')
    out.mkdir(parents=True,exist_ok=False);(out/'images').mkdir()
    pins={}
    def copy(name,raw):
        with (out/name).open('xb') as stream:stream.write(raw)
        sha=hashlib.sha256(raw).hexdigest();p.require(read_bytes(out/name,len(raw),sha)==raw)
        pins[name]=dict(sha256=sha,bytes=len(raw))
    for image in b['images'].values():
        raw=read_bytes(source/image['path'],16*2**20,image['sha256']);p.require(len(raw)==image['bytes'])
        copy(image['path'],raw)
    copy('bundle.json',p.canonical(b).encode())
    copy('records.jsonl',b''.join((p.canonical(x)+'\n').encode() for x in rows))
    copy('report.json',p.canonical(report).encode())
    admission=dict(schema_version=1,kind=b['kind'],files=pins,images=b['images'],
        inventory=dict(files=len(pins),bytes=sum(x['bytes'] for x in pins.values())),bundle_sha256=p.digest(b))
    write(out/'admission.json',admission)
    p.require(read_report(root,example=example)['report']==report,'Report readback differs')
    return admission


def _admission(root,example):
    out=_folder(root,example);path=out/'admission.json'
    if not path.exists():return out,None
    value=p.decode(read_bytes(path,2**20));p.require(value['schema_version']==1 and value['kind']==('generated' if example else 'development'))
    return out,value


def _read(out,entry,name,limit):
    pin=entry['files'][name];p.sha(pin['sha256'])
    raw=read_bytes(out/p.relative(name),limit,pin['sha256']);p.require(len(raw)==pin['bytes'],'Saved audit size differs')
    return raw


def read_report(root,*,example=False):
    out,entry=_admission(root,example)
    if entry is None:
        result=dict(status='not_run',scope='development_only')
        review=review_status(root) if not example else None
        if review:result['review']=review
        return result
    b=p.decode(_read(out,entry,'bundle.json',32*2**20));p.require(p.digest(b)==entry['bundle_sha256'])
    rows=[p.decode(x) for x in _read(out,entry,'records.jsonl',64*2**20).splitlines()]
    computed=build_report(b,rows);report=p.decode(_read(out,entry,'report.json',64*2**20))
    p.require(report==computed and report['kind']==entry['kind'],'Saved report differs from bound observations')
    return dict(status='available',report=report)


def read_image(root,key,*,example=False):
    p.sha(key);out,entry=_admission(root,example)
    p.require(entry is not None and key in entry['images'],'Image is not in this audit')
    p.require(entry['images'][key]['path']==f'images/{key}.png' and entry['images'][key]['sha256']==key)
    p.require(entry['files'][f'images/{key}.png']['sha256']==key)
    return _read(out,entry,f'images/{key}.png',16*2**20)


def review_status(root):
    out=safe_path(Path(root).absolute())/BASE/'real_inputs_20261013'
    path=out/'review.html.receipt.json'
    if not path.exists():return None
    pin=p.decode(read_bytes(path,4096));p.sha(pin['sha256'])
    p.require(type(pin['items']) is int and 2<=pin['items']<=300)
    q=p.decode(read_bytes(out/'queue.json',4*2**20))
    p.require(p.digest(q)==pin['queue_sha256'] and len(q['items'])==pin['items'],'Pending review queue changed')
    return dict(items=pin['items'],status='awaiting_human_mask_review')


def read_review(root):
    p.require(review_status(root) is not None,'No prepared annotation review')
    out=safe_path(Path(root).absolute())/BASE/'real_inputs_20261013'
    pin=p.decode(read_bytes(out/'review.html.receipt.json',4096))
    raw=read_bytes(out/'review.html',90*2**20,pin['sha256'])
    p.require(len(raw)==pin['bytes'],'Review page size differs');return raw
