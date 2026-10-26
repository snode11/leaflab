"""CONTACT's small, pinned supplement to the unchanged completed-study register.

Only original retained report bytes are read. No models, images, new intervals,
source ranking or experiment replay. Missing evidence has no numeric fallback.
"""
from pathlib import Path
import csv
import io
from collections import Counter
import re

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes
from .completed import strict_json, require, integer, agree

SCHEMA = 'leaflab_contact_details_v1'
SOURCES = (
    dict(path='outputs/leaf_recognition/shared_error_audit_20261014/summary.json', bytes=9384,
         sha256='16b5d5bcb11ec2b72048d51fda7fffcc0e0a0092e8b1cb3be44ba32d233a8f63'),
    dict(path='outputs/leaf_recognition/shared_error_audit_20261014/inline-sources.json', bytes=3600,
         sha256='e5139a0fd12e519becb9aeddb5764bb3d0cabcb8ef31872a3b939830936468ac'),
    dict(path='docs/research/FLOWERS102_RESEARCH_REVIEW.md', bytes=32395,
         sha256='38f3f5007f4e9f7f31c8fc0b9576718ab840d54dc6a7a4e7e835b1b80af22828'),
)
CLASSES = ('early_blight', 'late_blight', 'leaf_mold')
RECORD_SOURCE = dict(path='outputs/leaf_recognition/shared_error_audit_20261014/coverage.csv', bytes=47558,
    sha256='63240fed6bec368d80a6a69453a91a86e82cd6f527b16418e6ecee6369fa3f9e')
RECORD_FIELDS = ('image_id disease source qwen_role qwen17 qwen29 qwen43 shared_error '
    'compact_prediction compact_status compact_fit_image compact_fit_group dino_prediction '
    'dino_status reference_bank_image original_sha256 prepared_sha256').split()


def tomato_audit(blob, summary):
    """Validate saved labels only. IDs/hashes never become image paths or URLs."""
    reader = csv.DictReader(io.StringIO(blob.decode('utf-8'), newline=''))
    require(reader.fieldnames == RECORD_FIELDS)
    saved = list(reader); require(len(saved) == 138)
    records = []
    for row in sorted(saved, key=lambda r: r['image_id']):
        require(set(row) == set(RECORD_FIELDS) and all(type(v) is str for v in row.values()))
        require(re.fullmatch(r'[a-zA-Z0-9_-]{1,180}', row['image_id']) is not None)
        require(row['disease'] in CLASSES and row['source'] in ('plantvillage','plantseg'))
        require(row['qwen_role'] in ('audit','calibration'))
        predictions = {key: row[key] for key in ('qwen17','qwen29','qwen43')}
        predictions['compact'] = row['compact_prediction']
        require(all(value in CLASSES for value in predictions.values()))
        require(row['dino_prediction'] == '' and row['dino_status'] == 'missing_record'
                and row['compact_status'] == 'different_input_condition')
        flags = {}
        for key in ('shared_error','compact_fit_image','compact_fit_group','reference_bank_image'):
            require(row[key] in ('True','False')); flags[key] = row[key] == 'True'
        require(flags['shared_error'] == all(predictions[k] != row['disease'] for k in ('qwen17','qwen29','qwen43')))
        for key in ('original_sha256','prepared_sha256'):
            require(re.fullmatch('[0-9a-f]{64}', row[key]) is not None)
        c = predictions['compact'] == row['disease']; q = predictions['qwen43'] == row['disease']
        outcome = ('both-correct' if q else 'compact-only') if c else ('qwen-only' if q else 'both-wrong')
        predictions['dino'] = None
        records.append(dict(id=row['image_id'], alias=f'T{len(records)+1:03}', reference=row['disease'],
            source='PlantVillage' if row['source']=='plantvillage' else 'PlantSeg', predictions=predictions,
            outcome=outcome, compact_status=row['compact_status'], dino_status=row['dino_status'],
            qwen_role=row['qwen_role'], shared_error=flags.pop('shared_error'), overlap=flags,
            original_sha256=row['original_sha256'], prepared_sha256=row['prepared_sha256']))
    require(len({r['id'] for r in records}) == 138)
    require(Counter(r['reference'] for r in records) == dict(zip(CLASSES,(14,101,23))))
    require(Counter(r['source'] for r in records) == dict(PlantVillage=119,PlantSeg=19))
    require(Counter(r['outcome'] for r in records) == {'both-correct':119,'compact-only':14,'qwen-only':2,'both-wrong':3})
    require(sum(r['shared_error'] for r in records) == summary['shared_failures'] == 16)
    for model in ('qwen17','qwen29','qwen43','compact'):
        audit = summary['compact_full'] if model=='compact' else summary['qwen_full'][model[4:]]
        require(sum(r['predictions'][model] == r['reference'] for r in records) == audit['correct'])
        for label in CLASSES:
            group = [r for r in records if r['reference'] == label]
            require(len(group) == audit['by_class'][label]['available'])
            require(sum(r['predictions'][model] == label for r in group) == audit['by_class'][label]['correct'])
    sources = []
    for label, n, q, c in [('PlantVillage',119,107,118),('PlantSeg',19,14,15)]:
        group = [r for r in records if r['source'] == label]
        require(len(group) == n and sum(r['predictions']['qwen43'] == r['reference'] for r in group)==q
                and sum(r['predictions']['compact'] == r['reference'] for r in group)==c)
        sources.append(dict(id=label,images=n,qwen43_correct=q,compact_correct=c))
    return dict(schema='leaflab_tomato_records_v1',status='complete',population='exposed_development',
        images=138,canonical_labels=list(CLASSES),source=dict(RECORD_SOURCE),records=records), sources


class ContactDetailsError(ValueError):
    def __init__(self, message='Pinned CONTACT details are unavailable. Original studies are unchanged.', status=503):
        super().__init__(message)
        self.status = status


class ContactDetailsService:
    def __init__(self, root):
        self.root = Path(root).absolute()

    def read(self):
        try:
            blobs = [read_bytes(self.root / s['path'], s['bytes'], expected=s['sha256']) for s in SOURCES]
            require(all(len(b) == s['bytes'] for b, s in zip(blobs, SOURCES)))
            summary, inline = strict_json(blobs[0]), strict_json(blobs[1])
            require(summary['cohort'] == 138 and summary['held_test'] is False
                    and summary['images_decoded'] is False and summary['inference_called'] is False)
            compact, qwen = summary['compact_full'], summary['qwen_full']['43']
            classes = []
            for label in CLASSES:
                c, q = compact['by_class'][label], qwen['by_class'][label]
                n = c['available']; integer(n, 1, 138)
                require(n == q['available']); integer(c['correct'], 0, n); integer(q['correct'], 0, n)
                agree(c['recall'], c['correct']/n); agree(q['recall'], q['correct']/n)
                classes.append(dict(id=label, images=n, compact_correct=c['correct'], qwen43_correct=q['correct'],
                    qwen17_correct=summary['qwen_full']['17']['by_class'][label]['correct'],
                    qwen29_correct=summary['qwen_full']['29']['by_class'][label]['correct']))
            require(sum(r['images'] for r in classes) == 138
                    and sum(r['compact_correct'] for r in classes) == 133
                    and sum(r['qwen43_correct'] for r in classes) == 121)
            audit = inline['items'][0]['queries'][0]
            dino = next(r for r in audit['rows'] if r['system'] == 'Adapted DINO')
            require(dino['available'] == 0 and dino['correct'] is None and dino['accuracy_percent'] is None)
            directions = []
            report = blobs[2].decode('utf-8')
            for contrast in ('B−A', 'C−A', 'C−B', 'C−D'):
                match = re.search(r'^\| ' + contrast + r' \| (\d+) \| (\d+) \| (\d+) \|$', report, re.M)
                require(match is not None)
                improved, worsened, tied = map(int, match.groups()); require(improved + worsened + tied == 102)
                directions.append(dict(contrast=contrast.replace('−', '-'), improved=improved, worsened=worsened, tied=tied))
            audit_records, source_counts = None, []
            try:
                blob = read_bytes(self.root / RECORD_SOURCE['path'], RECORD_SOURCE['bytes'], expected=RECORD_SOURCE['sha256'])
                require(len(blob) == RECORD_SOURCE['bytes'])
                audit_records, source_counts = tomato_audit(blob, summary)
            except (OSError, ValueError, TypeError, KeyError, StorageError, csv.Error):
                pass  # Optional record projection cannot replace or invalidate the original aggregates.
            return dict(schema=SCHEMA, status='complete', evidence_kind='retained', live_inference=False,
                pooled_leaderboard=False, sources=[dict(s) for s in SOURCES],
                tomato=dict(population='exposed_development', images=138, classes=classes,
                    sources=source_counts, audit=audit_records,
                    source_count_note='Descriptive saved-label counts; not independent field validation.' if audit_records else
                        'Source performance and per-photo records are unavailable; original aggregate reports remain usable.',
                    dino=dict(available=0, correct=None, accuracy=None,
                        reason='No ID/content match in 18 audited prediction streams; missing is not incorrect.'),
                    limitations=audit['source']['caveats']),
                fixed=dict(population='canonical', images=6149, classes=102, class_direction=directions,
                    limitation='Descriptive three-seed class means; not 102 significance tests or confirmed subgroups.'))
        except (OSError, ValueError, TypeError, KeyError, StopIteration, StorageError, RecursionError, OverflowError):
            raise ContactDetailsError() from None

    def handle(self, method, path, query, body):
        if method != 'GET':
            raise ContactDetailsError('CONTACT details are read-only.', 405)
        if path != '/api/contact-details':
            raise ContactDetailsError('CONTACT details route not found.', 404)
        if body is not None or type(query) is not dict or query:
            raise ContactDetailsError('CONTACT details GET accepts no body or selectors.', 400)
        return 200, self.read(), 'application/json', {}
