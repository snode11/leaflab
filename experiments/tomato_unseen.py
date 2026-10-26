"""A bounded full-frame public-photo evaluation of the frozen demo; never trains."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import time
from urllib.parse import urlparse

from PIL import Image, ImageOps

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
MAX_BYTES = 8 * 1024**2
MAX_PHOTOS = 24


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprints(image):
    """Decode identity plus resize-tolerant, dihedral dHash screening (not proof)."""
    rgb = ImageOps.exif_transpose(image).convert('RGB')
    variants = []
    for rotation in range(4):
        rotated = rgb.rotate(90 * rotation, expand=True)
        for mirrored in (False, True):
            item = ImageOps.mirror(rotated) if mirrored else rotated
            small = item.convert('L').resize((9, 8), Image.Resampling.LANCZOS)
            values = list(small.tobytes())
            bits = [values[y*9+x] > values[y*9+x+1] for y in range(8) for x in range(8)]
            variants.append(f'{sum(int(v) << (63-i) for i,v in enumerate(bits)):016x}')
    return dict(width=rgb.width, height=rgb.height,
                rgb_sha256=sha256(rgb.tobytes()), dhash_variants=variants)


def legacy_fingerprint(image):
    """Same cached-authority convention as qwen_paired.admission.audit_images.

    Unlike model preprocessing, the historical fingerprint did not EXIF-rotate.
    pHash is a screening signal, never a same-leaf or absence-of-leakage proof.
    """
    import numpy as np
    rgb=image.convert('RGB')
    gray=np.asarray(rgb.convert('L').resize((32,32),Image.Resampling.LANCZOS),dtype=np.float32)
    indexes=np.arange(32)
    basis=np.cos(np.pi*(2*indexes[None,:]+1)*indexes[:,None]/64)
    basis[0]*=1/np.sqrt(2);basis*=np.sqrt(2/32)
    hashes=[]
    for flip in (False,True):
        low=(basis@(gray[:,::-1] if flip else gray)@basis.T)[:8,:8].flatten()
        bits=low>np.median(low[1:])
        hashes.append(f'{sum(int(bit)<<i for i,bit in enumerate(bits)):016x}')
    return dict(width=rgb.width,height=rgb.height,
                pixel_sha256=sha256(str(rgb.size).encode()+rgb.tobytes()),
                phash=hashes[0],phash_horizontal_flip=hashes[1])


def admit_cohort(root, document):
    root = Path(root).resolve()
    if (document.get('schema') != 'leaflab_tomato_unseen_cohort_v1'
            or document.get('frozen') is not True
            or not isinstance(document.get('selection'), str)
            or not re.fullmatch('[0-9a-f]{64}',document.get('overlap_review_sha256', ''))):
        raise ValueError('Frozen source/overlap-bound cohort required')
    records = document.get('records', [])
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_PHOTOS:
        raise ValueError('Bounded nonempty original-photo cohort required')
    review_path=root/document.get('overlap_review_path','')
    if (review_path.resolve()!=review_path or not review_path.is_relative_to(root)
            or not review_path.is_file() or review_path.stat().st_size>2*1024**2):
        raise ValueError('Bounded original overlap review required')
    review_raw=review_path.read_bytes()
    if sha256(review_raw)!=document['overlap_review_sha256']:
        raise ValueError('Overlap review byte identity differs')
    review=json.loads(review_raw)
    if (review.get('schema')!='leaflab_tomato_unseen_overlap_review_v1'
            or review.get('status')!='screened'
            or json.dumps(review.get('accepted'),sort_keys=True)!=json.dumps(records,sort_keys=True)):
        raise ValueError('Overlap review decisions do not bind this exact cohort')
    seen_ids, seen_sha, prepared = set(), set(), []
    for row in records:
        if (not isinstance(row.get('id'), str) or not row['id'] or row['id'] in seen_ids
                or row.get('sha256') in seen_sha or row.get('label') not in LABELS
                or row.get('overlap_status') != 'no_known_overlap'
                or any(not isinstance(row.get(k), str) or not row[k].strip()
                       for k in ('source_id', 'group_id', 'label_evidence', 'rights'))
                or any(urlparse(row.get(k, '')).scheme != 'https' for k in ('source_url','image_url'))):
            raise ValueError('Unique original, known class, source label/rights and screened overlap required')
        path = root / row.get('path', '')
        if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Original path escapes root or is not a regular direct path')
        raw = path.read_bytes()
        if (not 0 < len(raw) <= MAX_BYTES or len(raw) != row.get('bytes')
                or sha256(raw) != row.get('sha256')):
            raise ValueError('Original photo byte identity differs')
        with Image.open(io.BytesIO(raw)) as image:
            if not 0 < image.width * image.height <= 20_000_000:
                raise ValueError('Original geometry exceeds supported input')
            image.load()
        seen_ids.add(row['id']); seen_sha.add(row['sha256'])
        prepared.append((row, raw))
    return prepared


def score_cohort(root, document, scorer, on_row=None):
    # Every input is validated/read before any model call. Score the exact
    # recorded full-frame source-host rendition; never silently replace its
    # representation, normalize it in advance, or manually choose a crop.
    prepared = admit_cohort(root, document)
    from leaflab.demo.assets import CHECKPOINTS, SOURCE_SHA
    rows = []
    for record, raw in prepared:
        request = sha256(('A072:'+record['id']+':'+record['sha256']).encode())[:32]
        start = time.perf_counter()
        result = scorer(raw, request)
        p = result['prediction']['probabilities']
        if (not isinstance(p,list) or len(p) != 3 or any(type(x) not in (int,float)
                or not math.isfinite(x) or not 0 <= x <= 1 for x in p)
                or abs(sum(p)-1) > 1e-5):
            raise ValueError('Invalid raw three-class probability vector')
        chosen = LABELS[max(range(3), key=p.__getitem__)]
        if (result['prediction']['label'] != chosen
                or result['input']['sha256'] != record['sha256']
                or result['request_id'] != request
                or result['model']['checkpoint_sha256'] != CHECKPOINTS['tomato']
                or result['model']['source_sha256'] != SOURCE_SHA['tomato']
                or result['runtime']['device'] != 'cpu'
                or result['runtime']['dtype'] != 'float32'
                or result['runtime']['threads'] != 2
                or result['execution'] != dict(student_forward_calls=1,teacher_forward_calls=0,controller_calls=0)
                or result['uncertainty']['status'] != 'not_calibrated'):
            raise ValueError('Frozen model/source/input/CPU/no-teacher result contract differs')
        row = dict(id=record['id'], label=record['label'], source_id=record['source_id'],
                   group_id=record['group_id'], predicted_label=chosen,
                   correct=chosen==record['label'], probabilities=p,
                   input_sha256=record['sha256'], request_id=request,
                   elapsed_seconds=time.perf_counter()-start, result=result)
        rows.append(row)
        if on_row is not None:
            on_row(row)
    return rows


def summarise(rows):
    if not rows or len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Unique nonempty prediction rows required')
    confusion = {label:{pred:0 for pred in LABELS} for label in LABELS}
    for row in rows:
        if row['label'] not in LABELS or row['predicted_label'] not in LABELS:
            raise ValueError('In-scope reference/prediction required')
        confusion[row['label']][row['predicted_label']] += 1
    by_class = {}
    for label in LABELS:
        n = sum(confusion[label].values()); correct = confusion[label][label]
        by_class[label] = dict(n=n, correct=correct, recall=correct/n if n else None)
    correct = sum(row['label']==row['predicted_label'] for row in rows)
    return dict(photos=len(rows), groups=len({r['group_id'] for r in rows}),
                sources=len({r['source_id'] for r in rows}), correct=correct,
                wrong=len(rows)-correct, accuracy=correct/len(rows),
                by_class=by_class, confusion=confusion,
                wrong_ids=[row['id'] for row in rows if row['label']!=row['predicted_label']])


def write_json(path, document):
    with Path(path).open('x') as stream:
        json.dump(document, stream, indent=2, allow_nan=False)
        stream.write('\n')


def execute(root, cohort, output, *, scorer=None):
    output = Path(output)
    for name in ('execution-start.json','predictions.jsonl','summary.json','scores.csv','failure.json'):
        if (output/name).exists():
            raise ValueError('Run output already exists: inspect before any repeat')
    admit_cohort(root, cohort)
    if scorer is None:
        from leaflab.demo.runtime import predict_demo, validate_demo_result
        def scorer(raw, request):
            value = predict_demo(root,'tomato',raw,request)
            validate_demo_result(value,'tomato',request,sha256(raw))
            return value
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    receipt = dict(schema='leaflab_tomato_unseen_execution_v1',actual=True,
        started_utc=datetime.now(timezone.utc).isoformat(),pid=os.getpid(),
        cohort_sha256=sha256(json.dumps(cohort,sort_keys=True,allow_nan=False).encode()),
        runner_sha256=sha256(Path(__file__).read_bytes()),planned_calls=len(cohort['records']),
        training=False,gpu_rental=False,automatic_retry=False,
        authority='User requested actual frozen-model evaluation on unseen public images, no training/GPU rental.')
    write_json(output/'execution-start.json',receipt)
    count=[0]
    try:
        with (output/'predictions.jsonl').open('x') as log:
            def committed(row):
                log.write(json.dumps(row,allow_nan=False)+'\n');log.flush();count[0]+=1
                print(json.dumps(dict(completed=count[0],total=len(cohort['records']),id=row['id'])),flush=True)
            rows=score_cohort(root,cohort,scorer,committed)
    except Exception as error:
        write_json(output/'failure.json',dict(actual=True,completed=count[0],error=repr(error),automatic_retry=False))
        raise
    summary=dict(schema='leaflab_tomato_unseen_results_v1',actual=True,complete=True,
        **summarise(rows),cohort_sha256=receipt['cohort_sha256'],
        elapsed_seconds=time.perf_counter()-started,model_calls=len(rows),
        student_forward_calls=len(rows),teacher_forward_calls=0,controller_calls=0,
        training=False,gpu_rental=False,model=rows[0]['result']['model'],runtime=rows[0]['result']['runtime'],
        limitations=['Small purposively sourced public-photo screen, not representative field accuracy.',
            'Publisher image labels, not new laboratory/pathologist confirmation.',
            'No known project overlap under recorded screening; public backbone pretraining exposure cannot be excluded.',
            'Related source/page/leaf photographs are not independent biological samples.',
            'Raw closed-set scores are not calibrated certainty; healthy/unknown rejection is unsupported.'])
    write_json(output/'summary.json',summary)
    with (output/'scores.csv').open('x',newline='') as stream:
        fields=['id','label','predicted_label','correct','source_id','group_id','prob_early_blight','prob_late_blight','prob_leaf_mold','input_sha256','elapsed_seconds']
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for row in rows:
            value={k:row[k] for k in fields if k in row};value.update(zip(fields[6:9],row['probabilities']));writer.writerow(value)
    print(json.dumps(dict(complete=True,photos=summary['photos'],correct=summary['correct'],by_class=summary['by_class'],seconds=summary['elapsed_seconds'])),flush=True)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--cohort',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    execute(args.root.resolve(),json.loads(args.cohort.read_text()),args.output)


if __name__=='__main__':
    main()
