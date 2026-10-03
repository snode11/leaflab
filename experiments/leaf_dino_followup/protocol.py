"""Fixed follow-up metadata contracts. No filesystem, model or image access."""
import copy
import hashlib
import json
import math
from collections import Counter
from pathlib import PurePosixPath

from experiments.leaf_adaptation import protocol as original
from experiments.leaf_refinement.assets import digest, json_bytes, valid_sha

LABELS = original.LABELS
ARMS = original.ARMS
FIELDS = original.FIELDS
RECIPE = copy.deepcopy(original.RECIPE)
BASE_SEEDS = (20260926, 20261026, 20261126)
NEW_BASE_SEEDS = BASE_SEEDS[1:]
COMPARISON_ITEMS_SHA256 = 'c839b77872eeff2e4995576dc360a87d25d6750b20414b6d7526f949cc359905'
COHORT_SHA256 = 'b5b85da48a0199766af9607cf10d72c677accc8ee2f2a3e2bed6cec72c5e67f5'
COMPARISON_SPLITS = {'plantseg':'test', 'plantcity':'external', 'imtiaz':'external'}
HISTORICAL_MEMBERS = tuple(f'jobs/fold-{fold}-{arm}/{name}'
    for fold in range(3) for arm in ARMS
    for name in ('receipt.json', 'held_predictions.jsonl'))


def jobs():
    """Fresh values in immutable queue order: 12 folds, six finals, six streams."""
    result = []
    for base in NEW_BASE_SEEDS:
        for fold in range(3):
            for arm in ARMS:
                result.append(dict(id=f'fold-{base}-{fold}-{arm}', stage='fold',
                    arm=arm, base_seed=base, actual_seed=base+fold, fold=fold))
    for stage in ('final', 'predict'):
        for base in BASE_SEEDS:
            for arm in ARMS:
                result.append(dict(id=f'{stage}-{base}-{arm}', stage=stage,
                    arm=arm, base_seed=base, actual_seed=base, fold=None))
    return tuple(result)


def validate_job(job):
    if type(job) is not dict:
        raise ValueError('exact job dictionary required')
    if any(type(job.get(k)) is not str for k in ('id','stage','arm')):
        raise ValueError('exact string job identities required')
    if any(type(job.get(k)) is not int for k in ('base_seed', 'actual_seed')):
        raise ValueError('exact integer job seeds required')
    if job.get('fold') is not None and type(job['fold']) is not int:
        raise ValueError('exact fold integer required')
    if job not in jobs():
        raise ValueError('job is outside the frozen follow-up queue')
    return copy.deepcopy(job)


def validate_authority(authority):
    return original.validate_authority(authority)


def validate_source_rows(rows, authority, *, arm, base_seed, fold=None):
    if type(arm) is not str or arm not in ARMS or type(base_seed) is not int or base_seed not in BASE_SEEDS:
        raise ValueError('fixed source arm/base seed required')
    checked = original.validate_prediction_rows(rows, authority, fold=fold)
    for row in checked.values():
        if (row.get('arm') != arm or type(row.get('base_seed')) is not int
                or row['base_seed'] != base_seed or type(row.get('actual_seed')) is not int
                or row['actual_seed'] != base_seed+row['fold']):
            raise ValueError('source arm/seed identity conflict')
    return checked


def _historical_receipt(receipt, authority, fold, arm, prediction_sha):
    records = sorted(authority['records'], key=lambda r:r['image_id'])
    fit = [r for r in records if r['fold'] != fold]
    held = [r for r in records if r['fold'] == fold]
    expected = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm,
        fold=fold, base_seed=BASE_SEEDS[0], actual_seed=BASE_SEEDS[0]+fold,
        epochs=50, optimizer_steps=50*math.ceil(len(fit)/12), labels=list(LABELS),
        engineering=authority['synthetic'], recipe=RECIPE, complete=True,
        authority_sha256=digest(authority), fit_image_ids=[r['image_id'] for r in fit],
        held_image_ids=[r['image_id'] for r in held],
        fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fit]),
        held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]))
    if type(receipt) is not dict or any(json_bytes(receipt.get(k)) != json_bytes(v) for k,v in expected.items()):
        raise ValueError('historical receipt identity conflict')
    for key in ('initialization_sha256','batch_schedule_sha256','anchor_sha256',
                'frozen_prefix_sha256','admission_sha256'):
        if not valid_sha(receipt.get(key)):
            raise ValueError('historical training provenance required')
    for key in ('encoder_identity','preprocess_identity','producer_sha256'):
        if type(receipt.get(key)) is not dict or not receipt[key]:
            raise ValueError('historical producer/encoder identity required')
    if any(not valid_sha(v) for v in receipt['producer_sha256'].values()):
        raise ValueError('historical code digests required')
    outputs = receipt.get('outputs')
    if (type(outputs) is not dict or set(outputs) != {'adapted.pt','held_predictions.jsonl'}
            or not valid_sha(outputs['adapted.pt']) or outputs['held_predictions.jsonl'] != prediction_sha):
        raise ValueError('historical prediction/checkpoint identity required')
    names = receipt.get('trainable_encoder_names')
    if (type(names) is not list or not names or any(type(n) is not str or not
            n.startswith(('blocks.8.','blocks.9.','blocks.10.','blocks.11.','norm.')) for n in names)
            or len(set(names)) != len(names)):
        raise ValueError('historical trainable scope required')
    losses = receipt.get('training_losses')
    if (type(losses) is not list or len(losses) != 50 or any(type(x) not in (int,float)
            or not math.isfinite(x) or x < 0 for x in losses)):
        raise ValueError('historical terminal history required')


def prepare_historical(authority, members, *, expected_member_hashes):
    """Authenticate only 12 retained bytes members, never old checkpoint bytes.

    Caller must bind expected_member_hashes to its accepted completion/inventory
    and configuration. Synthetic fixtures do not confer real-data authority.
    """
    validate_authority(authority)
    if (type(members) is not dict or set(members) != set(HISTORICAL_MEMBERS)
            or type(expected_member_hashes) is not dict or set(expected_member_hashes) != set(members)):
        raise ValueError('exact twelve historical small members required')
    for name, raw in members.items():
        if (type(raw) is not bytes or len(raw) > 8*2**20 or not valid_sha(expected_member_hashes[name])
                or hashlib.sha256(raw).hexdigest() != expected_member_hashes[name]):
            raise ValueError('historical member digest conflict')
    streams = {f'{arm}-{BASE_SEEDS[0]}':[] for arm in ARMS}
    receipts = {}
    common = None
    try:
        for fold in range(3):
            paired = None
            for arm in ARMS:
                prefix = f'jobs/fold-{fold}-{arm}/'
                receipt = json.loads(members[prefix+'receipt.json'])
                raw = members[prefix+'held_predictions.jsonl']
                if not raw.endswith(b'\n'):
                    raise ValueError('complete historical JSONL required')
                rows = [json.loads(line) for line in raw.splitlines()]
                _historical_receipt(receipt, authority, fold, arm, expected_member_hashes[prefix+'held_predictions.jsonl'])
                original.validate_prediction_rows(rows, authority, fold=fold)
                identity = {k:receipt[k] for k in ('encoder_identity','preprocess_identity','producer_sha256','admission_sha256','device')}
                if common is not None and identity != common:
                    raise ValueError('historical common recipe/producer conflict')
                common = identity
                pair = {k:receipt[k] for k in ('initialization_sha256','batch_schedule_sha256',
                    'anchor_sha256','frozen_prefix_sha256','trainable_encoder_names')}
                if paired is not None and pair != paired:
                    raise ValueError('historical matched B/R training conflict')
                paired = pair
                receipts[f'{fold}-{arm}'] = receipt
                streams[f'{arm}-{BASE_SEEDS[0]}'].extend(dict(row, arm=arm,
                    base_seed=BASE_SEEDS[0], actual_seed=BASE_SEEDS[0]+fold) for row in rows)
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('malformed historical metadata') from exc
    for key in streams:
        streams[key].sort(key=lambda r:r['image_id'])
    lineage = dict(schema_version=1, authority_sha256=digest(authority),
        member_sha256s=copy.deepcopy(expected_member_hashes), receipt_sha256=digest(receipts),
        streams_sha256={key:digest(rows) for key,rows in streams.items()},
        checkpoint_bytes_reused=False, original_outcome='uncertain',
        authentication='Caller-pinned completion inventory; twelve retained small members',
        receipts=receipts)
    return dict(streams=streams, historical_lineage=lineage)


def validate_historical_lineage(authority, streams, lineage):
    """Detect changed reused rows/provenance, retaining caller authentication scope."""
    validate_authority(authority)
    keys = {f'{arm}-{BASE_SEEDS[0]}' for arm in ARMS}
    if (type(lineage) is not dict or lineage.get('authority_sha256') != digest(authority)
            or lineage.get('checkpoint_bytes_reused') is not False or lineage.get('original_outcome') != 'uncertain'
            or type(lineage.get('member_sha256s')) is not dict
            or set(lineage['member_sha256s']) != set(HISTORICAL_MEMBERS)
            or any(not valid_sha(v) for v in lineage['member_sha256s'].values())
            or type(lineage.get('receipts')) is not dict
            or lineage.get('receipt_sha256') != digest(lineage['receipts'])
            or type(lineage.get('streams_sha256')) is not dict or set(lineage['streams_sha256']) != keys):
        raise ValueError('historical lineage identity conflict')
    for arm in ARMS:
        key = f'{arm}-{BASE_SEEDS[0]}'
        rows = streams.get(key)
        validate_source_rows(rows, authority, arm=arm, base_seed=BASE_SEEDS[0])
        if digest(sorted(rows, key=lambda r:r['image_id'])) != lineage['streams_sha256'][key]:
            raise ValueError('historical stream changed')


def load_historical(members, expected_member_hashes, authority):
    """Admission-facing spelling; identical closed member contract."""
    return prepare_historical(authority, members, expected_member_hashes=expected_member_hashes)


def validate_comparison(comparison, authority=None):
    """Original prepared whole-image cohort. No path resolution or pixel reads."""
    if (type(comparison) is not dict or type(comparison.get('schema_version')) is not int
            or comparison['schema_version'] != 1 or type(comparison.get('synthetic')) is not bool
            or comparison.get('labels') != list(LABELS)
            or comparison.get('input_kind') != 'whole_image'
            or comparison.get('workflow') != 'automatic_leaf_whole_image_v1'
            or not valid_sha(comparison.get('source_cohort_sha256'))):
        raise ValueError('original comparison authority schema required')
    items = comparison.get('items')
    if type(items) is not list or not items:
        raise ValueError('complete comparison items required')
    mapping, groups, hashes = {}, {}, {}
    for row in items:
        fields = ('image_id','dataset_id','group_id','image_path','image_sha256','label_id','split')
        if (type(row) is not dict or set(row) != set(fields)|{'eligibility'}
                or any(type(row[k]) is not str or not row[k].strip() for k in fields)
                or row['image_id'] in mapping or row['eligibility'] != 'leaf'
                or row['label_id'] not in LABELS or not valid_sha(row['image_sha256'])
                or row['dataset_id'] not in COMPARISON_SPLITS
                or row['split'] != COMPARISON_SPLITS[row['dataset_id']]):
            raise ValueError('comparison identity/label/role conflict')
        path = PurePosixPath(row['image_path'])
        if (path.is_absolute() or '..' in path.parts or path.as_posix() != row['image_path']
                or '\\' in row['image_path'] or ':' in row['image_path']
                or any(ord(c)<32 for c in row['image_path'])):
            raise ValueError('safe relative comparison path required')
        signature = (row['dataset_id'],row['label_id'],row['split'])
        if groups.setdefault(row['group_id'],signature) != signature:
            raise ValueError('comparison group crosses authority roles')
        if hashes.setdefault(row['image_sha256'],row['group_id']) != row['group_id']:
            raise ValueError('comparison content crosses groups')
        mapping[row['image_id']] = row
    if set(r['dataset_id'] for r in items) != set(COMPARISON_SPLITS):
        raise ValueError('all three comparison sources required')
    if not comparison['synthetic']:
        if (digest(sorted(items,key=lambda r:r['image_id'])) != COMPARISON_ITEMS_SHA256
                or comparison['source_cohort_sha256'] != COHORT_SHA256
                or Counter(r['dataset_id'] for r in items) != {'plantseg':39,'plantcity':842,'imtiaz':59}):
            raise ValueError('original exact 940 comparison pins required')
    if authority is not None:
        source = validate_authority(authority)
        if authority['synthetic'] is not comparison['synthetic']:
            raise ValueError('source/comparison synthetic conflict')
        for field in ('image_id','group_id','image_sha256'):
            if {r[field] for r in source.values()} & {r[field] for r in items}:
                raise ValueError('source/comparison overlap')
    return mapping


def validate_comparison_rows(rows, comparison, *, arm, base_seed):
    mapping = validate_comparison(comparison)
    if type(arm) is not str or arm not in ARMS or type(base_seed) is not int or base_seed not in BASE_SEEDS:
        raise ValueError('fixed comparison arm/seed required')
    if type(rows) is not list or len(rows) != len(mapping):
        raise ValueError('complete comparison prediction denominator required')
    result = {}
    for row in rows:
        if type(row) is not dict or type(row.get('image_id')) is not str:
            raise ValueError('comparison prediction object required')
        key = row['image_id']
        if key not in mapping or key in result:
            raise ValueError('duplicate/unknown comparison prediction')
        if (any(row.get(k) != mapping[key][k] for k in FIELDS if k != 'fold')
                or row.get('fold', 'missing') is not None or row.get('arm') != arm
                or type(row.get('base_seed')) is not int or row['base_seed'] != base_seed
                or type(row.get('actual_seed')) is not int or row['actual_seed'] != base_seed
                or row.get('labels') != list(LABELS)):
            raise ValueError('comparison prediction authority/seed conflict')
        if row.get('status') == 'invalid':
            if (row.get('predicted_label','missing') is not None or row.get('probabilities','missing') is not None
                    or type(row.get('invalid_reason')) is not str or not row['invalid_reason'].strip()):
                raise ValueError('explicit invalid comparison reason required')
        elif row.get('status') == 'valid':
            values = row.get('probabilities')
            if (type(values) is not list or len(values) != 3 or any(type(x) not in (int,float)
                    or not math.isfinite(x) or not 0 <= x <= 1 for x in values)
                    or abs(sum(values)-1) > 1e-6
                    or row.get('predicted_label') != LABELS[max(range(3),key=values.__getitem__)]
                    or row.get('invalid_reason') not in (None,'')):
                raise ValueError('finite comparison probabilities/argmax required')
        else:
            raise ValueError('explicit valid/invalid comparison status required')
        result[key] = row
    return result
