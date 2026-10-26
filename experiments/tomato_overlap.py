"""Read canonical prior fingerprint metadata in place; never copy datasets."""
import argparse
from datetime import datetime,timezone
import io
import json
from pathlib import Path

from PIL import Image
from .tomato_unseen import fingerprints,legacy_fingerprint,sha256,write_json

# Paths/selectors and source hashes independently reviewed by existing Member A.
CACHES=(
 ('PV/PW','outputs/experiment_runs/qwen_paired_readiness/real_integrity_audit.json',('records',),'3d87c72b8a0435ef95121c68a07f9cb789999017ff26df48a39aefc46da4c2cc'),
 ('PlantSeg','outputs/datasets/tomato_study/plantseg_integrity_audit.json',('records',),'9b28b795641c51047a85e2b39fb1408f7642e495f626ecc7acffc3f423fe92b5'),
 ('PlantCity','outputs/datasets/tomato_study/plantcity_full_20260910/integrity_audit.json',('records',),'9b71558f326d06761e495704549e68c1ec27496b2f8c86ce0cf8ca162f3ffe6b'),
 ('Imtiaz','outputs/datasets/tomato_study/imtiaz_recovery/local_exact_join_recovery.json',('candidate_audit','records'),'f71ee9e76bd87bed4c0e6c8ef67cadd5846bb7545bea576341551f5d89642474'),
 ('Khagan','outputs/datasets/tomato_study/khagan_external_20260921/integrity_audit.json',('records',),'9b58c2f10311b046dba4c70a9d3b9dffcd4e07ea4bf18c1cb69420d5c30a51e0'),
 ('Rachin','outputs/datasets/tomato_study/rachin_candidate_20260927/integrity_audit.json',('records',),'348da2c3301655e0af133095f70fbf6fe304e9eeabf46849d5b94154b4ff14c1'),
 ('Pakistan','outputs/datasets/tomato_study/pakistan_v2/bounded_raw_audit_20260910/audit_result.json',('sample_audit','records'),'04559cba382f1694c7e30d7b8f144d6b07758e192393483dfdf296b3babdea89'),
 ('Solapure','outputs/datasets/leaflab_public_intake_20261015/finite-pixel-audit.json',('records',),'480a0878c91ef36cdd3a86c634be624492fe2c4bb6adb214d01c03f46983b43e'),
 ('TDD','outputs/datasets/leaflab_tdd_inventory_20261015/pixel-audit.json',('records',),'e7aa67926cd9e018792ce1f894c715827ccec65fdd903997ecf6ff23c8fae33f'),
)
MEMBERSHIPS=(
 ('deployment718','outputs/leaf_reference/deployment_20260924/provenance/source.json',('items',)),
 ('prior940','outputs/leaf_refinement/prepared_20260924/inputs/heldout.json',('items',)),
 ('original1734','outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2/curator/source_rows.json',()),
 ('earlier913','outputs/experiment_runs/tomato_study/prepared_mac/curator/source_rows.json',()),
 ('raw28580','outputs/experiment_runs/qwen_paired_readiness/raw_history.original.json',()),
 ('TDDall','outputs/datasets/leaflab_tdd_inventory_20261015/local-archive-inventory.json',('records',)),
 ('Netrokona12','outputs/datasets/tomato_study/netrokona_candidate_20260921/preview_receipt.json',('samples',)),
)


def extract(document,keys):
    for key in keys:document=document[key]
    if not isinstance(document,list):raise ValueError('Prior metadata record list required')
    return document


def edge_candidates(new,records):
    hashes=[int(new[k],16) for k in ('phash','phash_horizontal_flip')]
    exact=[];near=[];nearest=[]
    for old in records:
        if new['content_sha256'] in old['encoded_hashes'] or new['pixel_sha256']==old.get('pixel_sha256'):
            exact.append({k:v for k,v in old.items() if k not in ('hashes','encoded_hashes')})
        if not old.get('hashes'):continue
        distance=min((a^b).bit_count() for a in hashes for b in old['hashes'])
        ratio=abs((new['width']/new['height'])/(old['width']/old['height'])-1)
        entry=dict(cache=old['cache'],image_id=old['image_id'],path=old.get('path'),distance=distance,relative_aspect_difference=ratio)
        if distance<=4 and ratio<=.02:near.append(entry)
        nearest.append(entry)
    return dict(exact=exact,near=near,nearest=sorted(nearest,key=lambda r:(r['distance'],r['relative_aspect_difference']))[:3])


def scan(root,acquisition,output):
    root=Path(root).resolve();authorities=[];records=[]
    for name,relative,keys,expected in CACHES:
        raw=(root/relative).read_bytes()
        if sha256(raw)!=expected:raise ValueError('Prior signature authority differs: '+name)
        rows=extract(json.loads(raw),keys)
        complete=0
        for row in rows:
            encoded={row.get(k) for k in ('content_sha256','image_sha256','sha256') if isinstance(row.get(k),str)}
            old=dict(cache=name,image_id=row.get('image_id',row.get('name','unknown')),path=row.get('resolved_image_path',row.get('image_path')),encoded_hashes=encoded,pixel_sha256=row.get('pixel_sha256'))
            if all(row.get(k) is not None for k in ('phash','phash_horizontal_flip','width','height')):
                old.update(hashes=[int(row[k],16) for k in ('phash','phash_horizontal_flip')],width=row['width'],height=row['height']);complete+=1
            records.append(old)
        authorities.append(dict(name=name,path=relative,sha256=expected,rows=len(rows),complete_signatures=complete))
        print(json.dumps(dict(loaded=name,rows=len(rows),complete_signatures=complete)),flush=True)
    for name,relative,keys in MEMBERSHIPS:
        raw=(root/relative).read_bytes();rows=extract(json.loads(raw),keys)
        for row in rows:
            encoded={row.get(k) for k in ('content_sha256','image_sha256','sha256') if isinstance(row.get(k),str)}
            records.append(dict(cache=name,image_id=row.get('image_id',row.get('name','unknown')),path=row.get('image_path'),encoded_hashes=encoded,pixel_sha256=row.get('pixel_sha256')))
        authorities.append(dict(name=name,path=relative,sha256=sha256(raw),rows=len(rows),scope='Additional encoded/member identity layer; not extra independent photographs'))
    observations=[]
    for photo in acquisition['records']:
        raw=(root/photo['path']).read_bytes()
        if sha256(raw)!=photo['sha256']:raise ValueError('New candidate bytes differ')
        with Image.open(io.BytesIO(raw)) as image:
            if image.width*image.height>16_000_000:raise ValueError('Candidate exceeds historical signature pixel bound')
            new=legacy_fingerprint(image);oriented=fingerprints(image)
        new['content_sha256']=photo['sha256']
        edges=edge_candidates(new,records)
        observations.append(dict(id=photo['id'],fingerprint=new,oriented=oriented,**edges))
        print(json.dumps(dict(id=photo['id'],exact=len(edges['exact']),near=len(edges['near']),nearest_distance=edges['nearest'][0]['distance'] if edges['nearest'] else None)),flush=True)
    within=[]
    for i,left in enumerate(observations):
        for right in observations[i+1:]:
            a,b=left['fingerprint'],right['fingerprint']
            distance=min((int(a[x],16)^int(b[y],16)).bit_count() for x in ('phash','phash_horizontal_flip') for y in ('phash','phash_horizontal_flip'))
            if a['pixel_sha256']==b['pixel_sha256'] or distance<=8:
                within.append(dict(left=left['id'],right=right['id'],distance=distance,exact_pixels=a['pixel_sha256']==b['pixel_sha256']))
    result=dict(schema='leaflab_tomato_unseen_overlap_scan_v1',recorded_utc=datetime.now(timezone.utc).isoformat(),
        authorities=authorities,observations=observations,within_candidates=within,
        limits=['Historical indexes overlap; their row counts are not independent photos.',
                'Missing decoded fingerprints and unretained/metadata-only histories remain unclosed.',
                'pHash negatives cannot prove absence of crops/viewpoint changes or pretraining exposure.',
                'Cached near flags lack RGB-MAE confirmation; reject conservatively or inspect the original.'])
    write_json(output,result)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--acquisition',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Overlap scan already exists; reuse it')
    scan(a.root,json.loads(a.acquisition.read_text()),a.output)


if __name__=='__main__':main()
