"""Offline preparation and explicitly called predictor collection. No model loader."""
import copy
import hashlib
import io
import os
from pathlib import Path
import random
import sys

from leaflab.storage.files import read_bytes,safe_path
from . import protocol as p

MAX_RECORD_BYTES=64*2**20
MAX_ROW_BYTES=256*1024  # Includes worst-case JSON escaping of a 32 KiB answer.

def write(path,value):
    with Path(path).open('x',encoding='utf8') as stream:
        stream.write(p.canonical(value)+'\n');stream.flush();os.fsync(stream.fileno())


def _image(base,pin,mask=False):
    from PIL import Image
    raw=read_bytes(base/p.relative(pin['path']),16*2**20,p.sha(pin['sha256']))
    with Image.open(io.BytesIO(raw)) as image:
        p.require(image.width*image.height<=2048**2 and min(image.size)>0,'Image exceeds audit pixel limit')
        p.require(image.getexif().get(274,1)==1,'Masks require already oriented pixels')
        p.require(not getattr(image,'is_animated',False),'Animated images are not admitted')
        if mask:
            p.require(image.mode in ('L','1'),'Masks must be binary grayscale')
            result=image.convert('L');p.require(set(result.tobytes())<={0,255},'Non-binary mask')
        else:result=image.convert('RGB')
        return result.copy()


def prepare(manifest,base,out):
    """Only generated fixtures on Mac; real pixels remain on an authorized remote host."""
    from PIL import Image
    p.validate_manifest(manifest)
    protocol=manifest.get('protocol',p.PROTOCOL);automatic=protocol==p.AUTO_PROTOCOL
    p.require(manifest['kind']=='generated' or sys.platform!='darwin','Real audit preparation is remote-only')
    base=safe_path(Path(base).absolute());out=safe_path(Path(out).absolute())
    out.mkdir(parents=True,exist_ok=False);(out/'images').mkdir()
    images={};items=[]
    def save(image):
        stream=io.BytesIO();image.save(stream,format='PNG');raw=stream.getvalue();key=hashlib.sha256(raw).hexdigest()
        p.require(len(raw)<=16*2**20)
        if key not in images:
            with (out/'images'/f'{key}.png').open('xb') as f:f.write(raw)
            images[key]=dict(path=f'images/{key}.png',sha256=key,bytes=len(raw))
        return key
    for source in manifest['items']:
        image=_image(base,source['image']);disease=_image(base,source['disease_mask'],True)
        leaf=Image.new('L',image.size,255) if automatic else _image(base,source['leaf_mask'],True)
        p.require(image.size==leaf.size==disease.size,'Mask geometry differs')
        l=leaf.tobytes();d=disease.tobytes();n=sum(v>0 for v in d)
        p.require(n>0 and all(not a or b for a,b in zip(d,l)),'Disease must lie inside reviewed leaf')
        eligible=[i for i,(a,b) in enumerate(zip(l,d)) if a and not b]
        p.require(len(eligible)>=n,'Not enough non-disease leaf area for matched control')
        control=Image.new('L',image.size);values=[0]*len(l)
        seed=int(hashlib.sha256((protocol+source['image']['sha256']).encode()).hexdigest(),16)
        for index in random.Random(seed).sample(eligible,n):values[index]=255
        control.putdata(values);gray=Image.new('RGB',image.size,(128,128,128))
        variants=dict(original=save(image),disease_removed=save(Image.composite(gray,image,disease)),
            control_removed=save(Image.composite(gray,image,control)),disease_crop=save(image.crop(disease.getbbox())),blank=save(gray))
        if not automatic:
            variants.update(leaf_only=save(Image.composite(image,gray,leaf)),background_only=save(Image.composite(gray,image,leaf)))
        items.append(dict(id=source['id'],group_id=source['group_id'],source=source['source'],label=source['label'],
            original_sha256=source['image']['sha256'],annotation=copy.deepcopy(source['annotation']),
            disease_mask_sha256=save(disease),control_mask_sha256=save(control),
            mask_pixels={('image' if automatic else 'leaf'):sum(v>0 for v in l),'disease':n,'control':n},variants=variants))
        if not automatic:items[-1]['leaf_mask_sha256']=save(leaf)
    for item in items:
        other=next((x for x in sorted(items,key=lambda x:x['id']) if x['label']!=item['label'] and x['group_id']!=item['group_id']),None)
        p.require(other is not None,'Need a different-label, different-group mismatch image')
        item['mismatch_item_id']=other['id'];item['variants']['mismatched']=other['variants']['original']
    conditions=copy.deepcopy(manifest['conditions'])
    bundle=dict(schema_version=1,protocol=protocol,kind=manifest['kind'],scope='development_only',
        manifest_sha256=p.digest(manifest),conditions=conditions,items=items,images=images,slots=p.make_slots(items,conditions,protocol))
    p.validate_bundle(bundle);write(out/'manifest.json',manifest);write(out/'bundle.json',bundle)
    return bundle


def load_bundle(root):
    return p.validate_bundle(p.decode(read_bytes(safe_path(Path(root).absolute())/'bundle.json',32*2**20)))


def load_records(path):
    raw=read_bytes(safe_path(Path(path).absolute()),MAX_RECORD_BYTES)
    p.require(not raw or raw.endswith(b'\n'),'Incomplete prediction record')
    return [p.decode(row) for row in raw.splitlines()]


def collect(root,out,predictor):
    """Invoke an ALREADY authorized predictor(path, prompt, condition) exactly once/slot.

    No loaders, downloads, restarts, fallback or automatic retries. The caller
    owns native resource/deadline supervision; this is not a paid-run release.
    """
    root=safe_path(Path(root).absolute());b=load_bundle(root)
    p.require(b['kind']=='generated' or sys.platform!='darwin','Real inference is remote-only')
    out=safe_path(Path(out).absolute());out.mkdir(parents=True,exist_ok=False)
    conditions={c['id']:c for c in b['conditions']};binding=p.digest(b);status='complete';count=0;record_bytes=0
    with (out/'events.jsonl').open('x') as events,(out/'records.jsonl').open('x') as records:
        for slot in b['slots']:
            if record_bytes+MAX_ROW_BYTES>MAX_RECORD_BYTES:
                status='capacity';break
            image=b['images'][slot['image_sha256']]
            raw=read_bytes(root/image['path'],16*2**20,image['sha256']);p.require(len(raw)==image['bytes'])
            events.write(p.canonical(dict(slot_id=slot['id'],event='entered',bundle_sha256=binding))+'\n');events.flush();os.fsync(events.fileno())
            row=dict(bundle_sha256=binding,slot_id=slot['id'],image_sha256=slot['image_sha256'],prompt_sha256=slot['prompt_sha256'])
            try:
                answer=predictor(root/image['path'],slot['prompt'],copy.deepcopy(conditions[slot['condition']]))
                p.require(type(answer) is str and len(answer.encode())<=32768,'Unbounded or non-text answer')
                row.update(status='returned',raw_text=answer)
            except Exception as exc:
                row.update(status='failed',raw_text=None,error_type=type(exc).__name__);status='failed'
            encoded=p.canonical(row)+'\n';record_bytes+=len(encoded.encode())
            records.write(encoded);records.flush();os.fsync(records.fileno());count+=1
            if status=='failed':break
    result=dict(status=status,bundle_sha256=binding,recorded=count,expected=len(b['slots']))
    write(out/'completion.json',result);return result
