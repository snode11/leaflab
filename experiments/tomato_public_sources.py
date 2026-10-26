"""Bounded public CC-photo discovery/acquisition for A-072, never model scoring."""
import argparse
from datetime import datetime,timezone
import hashlib
from html import unescape
import json
from pathlib import Path
import re
import time
import io
from urllib.parse import quote,urlencode,urlsplit,urlunsplit
from urllib.request import Request,urlopen
from PIL import Image

from .tomato_unseen import write_json

AGENT='LeafLabSchoolEvaluation/1.0 (bounded noncommercial research)'
QUERIES=(('late_blight','tomato late blight filetype:bitmap'),
         ('early_blight','tomato early blight filetype:bitmap'),
         ('leaf_mold','"Passalora fulva" filetype:bitmap'),
         ('leaf_mold','"tomato leaf mold" filetype:bitmap'))


def plain(value):
    return unescape(re.sub('<[^>]+>',' ',value or '')).strip()


def discover(output):
    output=Path(output)
    if output.exists():raise ValueError('Discovery output already exists; reuse the original record')
    sources={};queries=[]
    for label,query in QUERIES:
        params=dict(action='query',format='json',generator='search',gsrsearch=query,
            gsrnamespace=6,gsrlimit=35,prop='imageinfo',iiprop='url|extmetadata|size|sha1|timestamp|mime')
        url='https://commons.wikimedia.org/w/api.php?'+urlencode(params)
        with urlopen(Request(url,headers={'User-Agent':AGENT}),timeout=25) as response:
            raw=response.read(2*1024**2+1)
        if len(raw)>2*1024**2:raise ValueError('Metadata response exceeds bound')
        data=json.loads(raw);queries.append(dict(label=label,url=url,response_sha256=hashlib.sha256(raw).hexdigest()))
        for page in data.get('query',{}).get('pages',{}).values():
            info=page.get('imageinfo',[{}])[0];meta=info.get('extmetadata',{})
            if not info.get('mime','').startswith('image/') or info.get('mime')=='image/svg+xml':continue
            identity=str(page['pageid']);fields=lambda key:plain(meta.get(key,{}).get('value',''))
            license_name=fields('LicenseShortName')
            if not license_name.startswith(('CC0','CC BY','Public domain')):continue
            if identity in sources:
                if label not in sources[identity]['query_labels']:sources[identity]['query_labels'].append(label)
                continue
            original=urlsplit(info['url']);image_url=urlunsplit((original.scheme,original.netloc,original.path,'',''))
            sources[identity]=dict(id='commons-'+identity,title=page['title'],query_labels=[label],
                source_url='https://commons.wikimedia.org/wiki/'+quote(page['title'].replace(' ','_'),safe=':()'),
                image_url=image_url,description=fields('ImageDescription'),artist=fields('Artist'),
                credit=fields('Credit'),license=license_name,license_url=fields('LicenseUrl'),
                source_date=fields('DateTimeOriginal'),file_timestamp=info.get('timestamp'),
                bytes=info.get('size'),width=info.get('width'),height=info.get('height'),
                mime=info.get('mime'),source_sha1=info.get('sha1'))
    document=dict(schema='leaflab_tomato_public_discovery_v1',retrieved_utc=datetime.now(timezone.utc).isoformat(),
                  selection='Source search only; no model predictions. Search labels do not establish eligibility.',
                  queries=queries,candidates=sorted(sources.values(),key=lambda r:r['id']))
    output.parent.mkdir(parents=True,exist_ok=True);write_json(output,document)
    for row in document['candidates']:
        print(json.dumps({k:row[k] for k in ('id','title','query_labels','bytes','license','artist')},ensure_ascii=False),flush=True)


def acquire(document,ids,root,dataset,output,*,reuse_verified=False):
    rows={r['id']:r for r in document['candidates']}
    if not 1<=len(ids)<=40 or len(set(ids))!=len(ids):raise ValueError('Distinct bounded candidate IDs required')
    selected=[rows[i] for i in ids]
    if any(type(r['bytes']) is not int or not 0<r['bytes']<=8*1024**2 for r in selected):raise ValueError('Published photo byte bound exceeds admission')
    if sum(r['bytes'] for r in selected)>64*1024**2:raise ValueError('Aggregate original-photo allowance exceeded')
    root=Path(root).resolve();dataset=Path(dataset)
    if not dataset.is_absolute():dataset=root/dataset
    if not dataset.is_relative_to(root) or dataset.resolve()!=dataset:raise ValueError('Canonical direct dataset path required')
    if Path(output).exists():raise ValueError('Acquisition receipt already exists; inspect before recovery')
    dataset.mkdir(parents=True,exist_ok=True)
    def get(row):
        suffix='.png' if row['mime']=='image/png' else '.jpg'
        path=dataset/(row['id']+suffix)
        if path.exists():
            raw=path.read_bytes()
            if (not reuse_verified or len(raw)!=row['bytes']
                    or hashlib.sha1(raw).hexdigest()!=row['source_sha1']):
                raise ValueError('Candidate already exists or differs; inspect uncertain acquisition: '+row['id'])
            return dict(**row,path=path.relative_to(root).as_posix(),sha256=hashlib.sha256(raw).hexdigest(),
                        acquisition='reused verified original after partial transfer; no refetch')
        host=urlsplit(row['image_url']).hostname
        if host!='upload.wikimedia.org':raise ValueError('Unexpected image host')
        with urlopen(Request(row['image_url'],headers={'User-Agent':AGENT}),timeout=30) as response:
            raw=response.read(8*1024**2+1);mime=response.headers.get_content_type()
        if (len(raw)!=row['bytes'] or len(raw)>8*1024**2 or not mime.startswith('image/')
                or hashlib.sha1(raw).hexdigest()!=row['source_sha1']):
            raise ValueError('Published original size/type differs: '+row['id'])
        with path.open('xb') as stream:stream.write(raw)
        return dict(**row,path=path.relative_to(root).as_posix(),sha256=hashlib.sha256(raw).hexdigest(),
                    acquired_utc=datetime.now(timezone.utc).isoformat())
    # Serial and paced: never fan out a retry after a server rate-limit response.
    downloaded=[]
    for row in selected:
        downloaded.append(get(row))
        print(json.dumps(dict(acquired=row['id'],completed=len(downloaded),total=len(selected))),flush=True)
        time.sleep(6)
    write_json(output,dict(schema='leaflab_tomato_public_acquisition_v1',records=downloaded,
                          bytes=sum(r['bytes'] for r in downloaded),new_model_downloads=False))
    print(json.dumps(dict(downloaded=len(downloaded),bytes=sum(r['bytes'] for r in downloaded))),flush=True)


def acquire_web(document,ids,root,dataset,output,*,existing_readback=None):
    """Use the host's expressly permitted 1280px renditions after HTTP429.

    This changes the recorded source-file representation before scoring, never
    the model's preprocessing. No original-resolution claim is made for it.
    """
    if not 1<=len(ids)<=24 or len(set(ids))!=len(ids):raise ValueError('Bounded distinct photo IDs required')
    if Path(output).exists():raise ValueError('Acquisition receipt exists; do not replace')
    root=Path(root).resolve();dataset=Path(dataset)
    if not dataset.is_absolute():dataset=root/dataset
    if dataset.resolve()!=dataset or not dataset.is_relative_to(root):raise ValueError('Canonical dataset required')
    dataset.mkdir(parents=True,exist_ok=True)
    lookup={r['id']:r for r in document['candidates']}
    params=dict(action='query',format='json',pageids='|'.join(i.removeprefix('commons-') for i in ids),
        prop='imageinfo',iiprop='url|size|sha1|timestamp|mime',iiurlwidth=1280)
    api_url='https://commons.wikimedia.org/w/api.php?'+urlencode(params)
    with urlopen(Request(api_url,headers={'User-Agent':AGENT}),timeout=25) as response:metadata=response.read(2*1024**2)
    pages=json.loads(metadata)['query']['pages'];downloaded=[]
    retained={r['path']:r for r in existing_readback['records']} if existing_readback else {}
    for identity in ids:
        row=lookup[identity];info=pages[identity.removeprefix('commons-')]['imageinfo'][0]
        if info['sha1']!=row['source_sha1']:raise ValueError('Source original changed since discovery')
        url=info.get('thumburl',info['url']);parts=urlsplit(url);url=urlunsplit((parts.scheme,parts.netloc,parts.path,'',''))
        if parts.hostname not in ('upload.wikimedia.org','thumb.wikimedia.org'):raise ValueError('Unexpected rendition host')
        unscaled=info['width']<=1280
        path=dataset/(identity+('.jpg' if unscaled else '.web.jpg'))
        reused=False
        if path.exists():
            raw=path.read_bytes()
            bound=retained.get(path.relative_to(root).as_posix())
            if not ((unscaled and hashlib.sha1(raw).hexdigest()==row['source_sha1'])
                    or (bound and len(raw)==bound['bytes'] and hashlib.sha256(raw).hexdigest()==bound['sha256'])):
                raise ValueError('Rendition exists; inspect before another fetch')
            mime=row['mime'];reused=True
        else:
            with urlopen(Request(url,headers={'User-Agent':AGENT}),timeout=30) as response:
                raw=response.read(2*1024**2+1);mime=response.headers.get_content_type()
        if not 0<len(raw)<=2*1024**2 or not mime.startswith('image/'):raise ValueError('Web-rendition byte/type bound exceeded')
        with Image.open(io.BytesIO(raw)) as image:
            image.load();width,height=image.size
        if width>1280 or width*height>16_000_000:raise ValueError('Actual web geometry exceeds cohort bound')
        if not reused:
            with path.open('xb') as stream:stream.write(raw)
        downloaded.append(dict(**{k:v for k,v in row.items() if k not in ('image_url','bytes','width','height')},
            original_image_url=row['image_url'],original_bytes=row['bytes'],original_width=row['width'],original_height=row['height'],
            image_url=url,bytes=len(raw),width=width,height=height,
            path=path.relative_to(root).as_posix(),sha256=hashlib.sha256(raw).hexdigest(),
            rendition='Host-provided full-frame web rendition, at most1280px wide; no manual crop/recoloring or new model preprocessing.'))
        print(json.dumps(dict(acquired=identity,completed=len(downloaded),total=len(ids),bytes=len(raw))),flush=True)
        time.sleep(1.2)
    write_json(output,dict(schema='leaflab_tomato_public_acquisition_v1',records=downloaded,
        bytes=sum(r['bytes'] for r in downloaded),representation='Source-host1280pxfull-framewebimages (smaller originals unchanged)',
        rendition_metadata_url=api_url,rendition_metadata_sha256=hashlib.sha256(metadata).hexdigest(),
        model_predictions_used_for_selection=False,new_model_downloads=False))


def freeze(root, output):
    """Record Main's pre-score source/organ/family decisions; never load a model."""
    from .tomato_unseen import admit_cohort
    root=Path(root).resolve();output=Path(output)
    if not output.is_absolute():output=root/output
    if any((output/name).exists() for name in ('cohort.json','overlap-review.json')):
        raise ValueError('Frozen decisions already exist; do not replace')
    acquisitions=('acquisition.json','bugwood-acquisition.json',
                  'bugwood-additional-acquisition.json','eppo-acquisition.json')
    scans=('overlap-scan.json','bugwood-overlap-scan.json',
           'bugwood-additional-overlap-scan.json','eppo-overlap-scan.json')
    photos={};observations={};bindings=[]
    for filename in acquisitions+scans:
        raw=(output/filename).read_bytes();document=json.loads(raw)
        bindings.append(dict(path=(output/filename).relative_to(root).as_posix(),
                             sha256=hashlib.sha256(raw).hexdigest()))
        for row in document.get('records',[]):
            if row['id'] in photos:raise ValueError('Repeated acquired identity')
            photos[row['id']]=row
        for row in document.get('observations',[]):observations[row['id']]=row
    # All choices below were made from source metadata and source contact sheets,
    # before model execution. Related credit/scene families are conservative.
    choices=(
      ('eppo-3022','late_blight','EPPO','eppo-minuto-tomato-series','expert_publisher','Visible affected leaf; same Minuto family as3021/3019.'),
      ('eppo-3021','late_blight','EPPO','eppo-minuto-tomato-series','expert_publisher','Visible affected leaf undersides; biological independence from3022/3019 unproven.'),
      ('eppo-3019','late_blight','EPPO','eppo-minuto-tomato-series','expert_publisher','Publisher explicitly says early symptoms of P.infestans: late-blight class, not early blight.'),
      ('eppo-8363','late_blight','EPPO','eppo-bugiani-tomato-leaf','expert_publisher','Leaf lesion, different credited institution/photographer from Minuto.'),
      ('bugwood-5628550','late_blight','Bugwood','bugwood-perumal-tomato-series','expert_publisher','Affected leaves visible in field; same credit family as excluded stem-focused5628988.'),
      ('bugwood-5631716','late_blight','Bugwood','bugwood-gulesci-tomato-family','expert_publisher','Affected foliage visible in field; photographer family conservatively shared with5632433.'),
      ('commons-1661787','late_blight','Wikimedia Commons','commons-goldlocki-late-leaf','community_publisher','Different leaf/photo from known upper/underside Mold pair; community diagnosis, no pathology confirmation.'),
      ('bugwood-5632433','early_blight','Bugwood','bugwood-gulesci-tomato-family','expert_publisher','Prominent affected leaves in full plant scene, not fruit-only; capture independence unproven.'),
      ('commons-3217684','leaf_mold','Wikimedia Commons','commons-rasbak-mold','community_publisher','Publisher specifically labels leaf mold; community diagnosis, no pathology confirmation.'),
      ('commons-61514768','leaf_mold','Wikimedia Commons','commons-jerzy-passalora-a1','community_publisher','One earliest-ID representative of related a1 series; publisher Passalora on tomato, no new pathology confirmation.'),
    )
    exclusions={
      'commons-37132956':'Historical pHash0 family; prior Septoria label conflicts with Commons Mold label. Exclude, do not resolve by model/visual guess.',
      'commons-121150630':'Fruit-only subject, not leaf recognition.',
      'commons-25221133':'Historical pHash0 across PlantSeg/PlantWild/TDD; known exposed photograph.',
      'commons-7911414':'Fruit-only subject, not leaf recognition.',
      'commons-61514769':'Related Jerzy a1 series; retain only earliest eligible ID to avoid quota filling.',
      'commons-61514770':'Related Jerzy a1 series; retain only earliest eligible ID to avoid quota filling.',
      'commons-61514772':'Related Jerzy a1 series; retain only earliest eligible ID to avoid quota filling.',
      'commons-1661563':'Same-leaf upper view of known historical underside1661577; exclude whole leaf family despite negative hash.',
      'commons-1661577':'Historical pHash0 PlantWild/PlantSeg photograph.',
      'commons-25221124':'Historical pHash0 TDD photograph.',
      'commons-39933458':'Fruit-only subject; also Scot Nelson Hilo2011 family.',
      'commons-39933473':'Scot Nelson Hilo2011 series includes known exposed photos39933479/81; sibling/scene ancestry unresolved.',
      'commons-39933474':'Scot Nelson Hilo2011 series includes known exposed photos39933479/81; sibling/scene ancestry unresolved.',
      'commons-39933479':'Historical pHash0 TDD photograph.',
      'commons-39933481':'Historical pHash0 TDD photograph.',
      'bugwood-5628988':'Stem lesion is the dominant labelled subject; not admitted as a leaf-recognition case.',
      'bugwood-5257061':'Stem-dominant severe twig with tiny withered foliage; clear leaf-case eligibility is insufficient.',
      'bugwood-5631718':'Stem/fruit-dominant field view; image-specific leaf symptoms not established.',
    }
    selected=[]
    for identity,label,publisher,group,tier,eligibility in choices:
        source=photos[identity];screen=observations[identity]
        if screen['exact'] or screen['near']:raise ValueError('Selected photo has unresolved historical overlap')
        selected.append(dict(**source,label=label,source_id=publisher,group_id=group,
            reference_tier=tier,label_evidence=source['description'],
            rights=source['license']+'; credit: '+source['artist']+'; '+source['license_url'],
            eligibility=eligibility,overlap_status='no_known_overlap'))
    if set(photos)!={r['id'] for r in selected}|set(exclusions):
        raise ValueError('Every acquired candidate needs a pre-score disposition')
    review=dict(schema='leaflab_tomato_unseen_overlap_review_v1',status='screened',
        recorded_utc=datetime.now(timezone.utc).isoformat(),reviewer='Main Supervisor; source ancestry/lead memo by existing Member A; independent Member C review separate',
        model_predictions_used_for_selection=False,accepted=selected,
        excluded=[dict(**photos[i],exclusion_reason=reason) for i,reason in exclusions.items()],
        candidate_count=len(photos),source_and_scan_bindings=bindings,
        method='Named9 cached signature authorities plus7 source/member identity layers read in place; exact byte/pixel, historical horizontal-flip pHash<=4/aspect<=2%, source/organ contact-sheet judgment and conservative known leaf/scene-family exclusion.',
        limits=['No detected prior project overlap, not certified absence from all historical/public pretraining images.',
            'Missing/unretained/metadata-only ancestry and pHash crop/viewpoint false negatives remain possible.',
            'Publisher reference labels are not new pathology confirmation; community tier reported separately.',
            'Ten photographs, seven conservative credit/scene families, not ten independent plants.',
            'EPPO educational use only: local evaluation, no public image redistribution or paper photo-publication clearance.',
            'Full-frame publisher web representations vary: Commons<=1280px, Bugwood768px, EPPO1024px; not original-camera-resolution evaluation.'])
    write_json(output/'overlap-review.json',review)
    review_raw=(output/'overlap-review.json').read_bytes()
    cohort=dict(schema='leaflab_tomato_unseen_cohort_v1',frozen=True,
        selection='Source/label/organ/rights/overlap only; every choice and exclusion frozen before any model prediction; no quota filling or score-based replacement.',
        recorded_utc=review['recorded_utc'],overlap_review_path=(output/'overlap-review.json').relative_to(root).as_posix(),
        overlap_review_sha256=hashlib.sha256(review_raw).hexdigest(),records=selected)
    admit_cohort(root,cohort)
    write_json(output/'cohort.json',cohort)
    print(json.dumps(dict(frozen=len(selected),excluded=len(exclusions),groups=len({r['group_id'] for r in selected}),model_calls=0)),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('discover','acquire','web','freeze'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--discovery',type=Path)
    parser.add_argument('--ids',nargs='+')
    parser.add_argument('--reuse-verified',action='store_true')
    parser.add_argument('--existing-readback',type=Path)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--dataset',type=Path,default=Path('outputs/datasets/tomato_unseen_public_20261024'))
    args=parser.parse_args()
    if args.mode=='freeze':freeze(args.root,args.output)
    elif args.mode=='discover':discover(args.output)
    elif args.mode=='web':acquire_web(json.loads(args.discovery.read_text()),args.ids,args.root,args.dataset,args.output,
        existing_readback=json.loads(args.existing_readback.read_text()) if args.existing_readback else None)
    else:acquire(json.loads(args.discovery.read_text()),args.ids,args.root,args.dataset,args.output,reuse_verified=args.reuse_verified)


if __name__=='__main__':main()
