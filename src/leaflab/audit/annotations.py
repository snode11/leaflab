"""Metadata-only PlantSeg join and explicit human-polygon materialization.

Published disease masks are reused on their ORIGINAL RGB, never resized prepared
JPEGs. Whole-leaf organ eligibility is not a segmentation review. No heuristic,
attention map or automated review is promoted to human annotation.
"""
import copy
import hashlib
import math
from pathlib import Path
import sys

from leaflab.storage.files import read_bytes,safe_path
from . import protocol as p
from .workflow import _image,write


def review_queue(source,inventory):
    p.require(type(source.get('synthetic')) is bool,'Explicit source provenance required')
    selected=[x for x in source['items'] if x['dataset_id']=='plantseg' and x['split']=='validation']
    p.require(2<=len(selected)<=300,'Need bounded existing development validation leaves')
    native={}
    for row in inventory['records']:
        p.require(row['image_id'] not in native,'Duplicate native image identity')
        native[row['image_id']]=row
    p.require(len({x['image_id'] for x in selected})==len(selected),'Duplicate source identity')
    other_groups={x['group_id'] for x in source['items'] if x['split']!='validation'}
    p.require(not other_groups & {x['group_id'] for x in selected},'Source split/group leakage')
    items=[]
    for original in sorted(selected,key=lambda x:x['image_id']):
        row=native[original['image_id']]
        p.require(row['dataset_id']=='plantseg' and row['split']=='validation'
                  and row['label_id']==original['label_id'] and row['label_id'] in p.LABELS,
                  'Native/source label or development split differs')
        p.ident(row['image_id']);p.text(original['group_id'])
        for key in ('image_path','mask_path'):p.relative(row[key])
        for key in ('image_sha256','mask_sha256'):p.sha(row[key])
        items.append(dict(id=row['image_id'],group_id=original['group_id'],source='plantseg',
            label=row['label_id'],role='development',original_split='validation',
            image=dict(path=row['image_path'],sha256=row['image_sha256']),
            disease_mask=dict(path=row['mask_path'],sha256=row['mask_sha256']),
            prepared_image_sha256=p.sha(original['image_sha256']),
            source_revision=row['source_revision'],release_license=row['release_license'],
            annotation=dict(reviewed=False,reviewer=None,uncertainty=None),leaf_polygons=[]))
    return dict(schema_version=1,kind='generated' if source['synthetic'] else 'development',
        scope='development_only',status='awaiting_human_mask_review',
        source_sha256=p.digest(source),native_inventory_sha256=p.digest(inventory),items=items,
        geometry='original native RGB and published binary disease mask; no prepared-JPEG mask transfer')


def _leaf_mask(size,polygons):
    from PIL import Image,ImageDraw
    p.require(type(polygons) is list and 1<=len(polygons)<=20,'Explicit leaf polygons required')
    mask=Image.new('L',size);draw=ImageDraw.Draw(mask)
    for polygon in polygons:
        p.require(type(polygon) is list and 3<=len(polygon)<=2000,'Invalid leaf polygon')
        points=[]
        for point in polygon:
            p.require(type(point) is list and len(point)==2,'Invalid polygon point')
            x,y=point
            p.require(all(type(v) in (int,float) and math.isfinite(v) for v in point)
                and 0<=x<size[0] and 0<=y<size[1],'Polygon outside native image')
            points.append((x,y))
        draw.polygon(points,fill=255)
    return mask


def automatic_manifest(queue,conditions):
    """Published disease controls without invented whole-leaf annotations."""
    p.require(queue['schema_version']==1 and queue['scope']=='development_only'
              and queue['kind'] in ('generated','development'),'Invalid input queue')
    items=[]
    for row in queue['items']:
        p.require(row['original_split']=='validation' and row['role']=='development','Held-test inputs refused')
        entry={k:copy.deepcopy(row[k]) for k in ('id','group_id','source','label','role','image','disease_mask')}
        entry['annotation']=dict(reviewed=False,mode='published_disease_only',
            reviewer='Original published PlantSeg annotation; no new human review',
            control_domain='outside_published_disease_annotation',
            uncertainty='Unannotated pixels are not verified healthy. No whole-leaf/background inference.',
            native_revision=row['source_revision'],queue_sha256=p.digest(queue),
            prepared_image_sha256=row['prepared_image_sha256'])
        items.append(entry)
    result=dict(schema_version=1,protocol=p.AUTO_PROTOCOL,kind=queue['kind'],scope='development_only',
                conditions=copy.deepcopy(conditions),items=items)
    return p.validate_manifest(result)


def reviewed_inputs(queue,review,base,out,conditions):
    p.require(queue['schema_version']==1 and queue['scope']=='development_only'
              and queue['kind'] in ('generated','development'),'Invalid review queue')
    p.require(queue['kind']=='generated' or sys.platform=='linux','Real mask preparation is remote-only')
    p.require(review['queue_sha256']==p.digest(queue),'Review queue changed')
    p.require(review['reviewer_type']=='human','Actual human mask review required; machine review is distinct')
    p.text(review['reviewer']);rows=review['items'];items=queue['items']
    ids={r['id'] for r in items}
    p.require(len(ids)==len(items) and len(rows)==len(ids) and {r['id'] for r in rows}==ids,
              'Every queued item needs one explicit accept/reject decision')
    decisions={r['id']:r for r in rows};accepted=[]
    base=safe_path(Path(base).absolute());out=safe_path(Path(out).absolute())
    p.require(not out.exists(),'Do not overwrite reviewed inputs')
    # Review and geometry validation finish before a result can be admitted.
    for row in items:
        p.require(row['original_split']=='validation' and row['role']=='development','Held-test masks refused')
        decision=decisions[row['id']]
        p.require(decision['decision'] in ('accept','reject'),'Explicit review decision required')
        p.text(decision['uncertainty'],2000)
        if decision['decision']=='reject':continue
        p.require(decision['disease_reviewed'] is True,'Disease annotation has not been reviewed')
        image=_image(base,row['image']);disease=_image(base,row['disease_mask'],True)
        p.require(image.size==disease.size,'Native RGB/disease geometry differs')
        leaf=_leaf_mask(image.size,decision['leaf_polygons']);l=leaf.tobytes();d=disease.tobytes()
        n=sum(v>0 for v in d)
        p.require(n>0 and all(not v or w for v,w in zip(d,l)),'Disease outside reviewed leaf')
        p.require(sum(v>0 for v in l)>=2*n,'Insufficient non-disease control area')
        accepted.append((row,decision,leaf))
    p.require(2<=len(accepted)<=300 and len({r['label'] for r,_,_ in accepted})>=2,
              'Need accepted leaves from at least two labels for mismatch controls')
    out.mkdir(parents=True);(out/'inputs').mkdir();manifest_items=[]
    for row,decision,leaf in accepted:
        entry={k:copy.deepcopy(row[k]) for k in ('id','group_id','source','label','role')}
        for key in ('image','disease_mask'):
            pin=row[key];raw=read_bytes(base/pin['path'],16*2**20,pin['sha256'])
            relative=f"inputs/{row['id']}-{key}{Path(pin['path']).suffix}"
            with (out/relative).open('xb') as stream:stream.write(raw)
            entry[key]=dict(path=relative,sha256=pin['sha256'])
        relative=f"inputs/{row['id']}-leaf.png";leaf.save(out/relative)
        entry['leaf_mask']=dict(path=relative,sha256=hashlib.sha256((out/relative).read_bytes()).hexdigest())
        entry['annotation']=dict(reviewed=True,reviewer=review['reviewer'],reviewer_type='human',
            uncertainty=decision['uncertainty'],review_sha256=p.digest(review),
            native_revision=row['source_revision'],prepared_image_sha256=row['prepared_image_sha256'])
        manifest_items.append(entry)
    result=dict(schema_version=1,kind=queue['kind'],scope='development_only',
                conditions=copy.deepcopy(conditions),items=manifest_items)
    p.validate_manifest(result)
    write(out/'review.json',review);write(out/'queue.json',queue);write(out/'manifest.json',result)
    return result


def review_packet(queue,base):
    """Self-contained human review page from existing pinned bytes, no decoding."""
    import base64
    base=safe_path(Path(base).absolute());images={};total=0
    p.require(queue['status']=='awaiting_human_mask_review' and 2<=len(queue['items'])<=300,'Invalid pending queue')
    for row in queue['items']:
        images[row['id']]={}
        for key in ('image','disease_mask'):
            pin=row[key];raw=read_bytes(base/p.relative(pin['path']),16*2**20,p.sha(pin['sha256']))
            total+=len(raw);p.require(total<=64*2**20,'Review page exceeds modest byte budget')
            suffix=Path(pin['path']).suffix.lower()
            p.require(suffix in ('.png','.jpg','.jpeg'),'Review supports PNG/JPEG only')
            mime='image/png' if suffix=='.png' else 'image/jpeg'
            images[row['id']][key]=f'data:{mime};base64,'+base64.b64encode(raw).decode('ascii')
    data=p.canonical(dict(queue=queue,queue_sha256=p.digest(queue),images=images)).replace('<','\\u003c')
    here=Path(__file__).parent
    html=read_bytes(here/'review.html',64*1024).decode()
    code=read_bytes(here/'review.mjs',64*1024).decode()
    return html.replace('__CODE__',code).replace('__PACKET__',data)
