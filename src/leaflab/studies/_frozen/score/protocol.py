"""Frozen metadata-only diagnostic; never opens images or model tensors."""
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import PurePosixPath

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
CONDITIONS = ('equal_uniform', 'balanced_uniform')
SEEDS = (17, 29, 43)
NAMES = tuple(f'{s}-{c}' for s in SEEDS for c in CONDITIONS)
SCHEMA = 'leaflab_score_adjustment_v1'
MANIFEST_SHA = 'bd43a01b35807f5937bd360eb3989a5b1b072a0a36fc4a0080b8740fded45089'
SCORER_SHA = 'cc18749fea23b02d8c3cdbc694bb617f6934ab2cb15769bba0ed0112b7548b42'
REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'
GRID = tuple(i / 4 for i in range(-16, 17))
RIDGE = .01


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def valid_pin(value):
    return (isinstance(value, dict) and set(value) == {'bytes', 'sha256'}
            and type(value['bytes']) is int and value['bytes'] > 0
            and isinstance(value['sha256'], str)
            and re.fullmatch('[0-9a-f]{64}', value['sha256']) is not None)


def reference(value):
    require(isinstance(value, dict) and set(value) == {'path', 'sha256', 'root'}, 'invalid asset reference')
    path = PurePosixPath(value['path'])
    require(not path.is_absolute() and '..' not in path.parts and str(path) == value['path']
            and value['root'] in ('source', 'native') and valid_pin(dict(bytes=1, sha256=value['sha256'])),
            'unsafe asset reference')


def build_protocol(manifest, checkpoint_pins, greedy, *, manifest_sha256=None):
    require(manifest.get('schema') == 'leaflab_automatic_evidence_v1'
            and manifest.get('kind') in ('real', 'generated'), 'invalid source manifest')
    items = manifest['items']; roles = {'fit': [], 'calibration': [], 'audit': []}
    ids = set(); groups = {}; hashes = {}
    for row in items:
        role = row['role']; image_id = row['image_id']
        require(role in roles and row['label_id'] in LABELS, 'unexpected role or class')
        require(isinstance(image_id, str) and image_id and image_id not in ids, 'duplicate image identity')
        ids.add(image_id)
        require(row['split'] == ('train' if role == 'fit' else 'validation'), 'split differs')
        require(row['dataset_id'] in ('plantvillage', 'plantseg'), 'unknown source')
        group = row['group_id']
        require(isinstance(group, str) and group and groups.setdefault(group, role) == role, 'group leakage')
        for key in ('image', 'prepared_image'):
            reference(row[key]); sha = row[key]['sha256']
            require(hashes.setdefault(sha, role) == role, 'image-hash leakage')
        roles[role].append(row)
    counts = {role: [sum(r['label_id'] == c for r in rows) for c in LABELS] for role, rows in roles.items()}
    require(all(min(v) > 0 for v in counts.values()), 'all classes required in every role')
    if manifest['kind'] == 'real':
        require(manifest_sha256 == MANIFEST_SHA, 'original raw manifest pin required')
        require(counts == dict(fit=[102,373,105], calibration=[9,98,12], audit=[5,3,11]), 'frozen counts differ')
        require(all(r['dataset_id'] == 'plantvillage' for r in roles['calibration'])
                and all(r['dataset_id'] == 'plantseg' for r in roles['audit']), 'frozen source roles differ')
    require(set(checkpoint_pins) == set(NAMES) and all(valid_pin(p) for p in checkpoint_pins.values()),
            'six pinned checkpoints required')
    require(set(greedy) == set(NAMES), 'six archived greedy exports required')
    development = [r for r in items if r['role'] != 'fit']
    for rows in greedy.values():
        require([r['image_id'] for r in rows] == [r['image_id'] for r in development], 'archived pairing differs')
        require(all(isinstance(r['raw'], str) and r['label'] == (r['raw'] if r['raw'] in LABELS else None)
                    for r in rows), 'archived exact-label parser differs')
    # Keep only the non-Fit references needed for inference; no masks are used.
    fields = ('image_id', 'group_id', 'dataset_id', 'label_id', 'role', 'split', 'image', 'prepared_image')
    rows = lambda role: [{k: copy.deepcopy(r[k]) for k in fields} for r in roles[role]]
    return dict(schema=SCHEMA, kind=manifest['kind'], held_test=False, labels=list(LABELS),
        checkpoint_names=list(NAMES), checkpoint_pins=copy.deepcopy(checkpoint_pins),
        manifest_sha256=manifest_sha256 or digest(manifest), scorer_source_sha256=SCORER_SHA,
        model_revision=REVISION, fit_counts=counts['fit'], excluded_fit_images=len(roles['fit']),
        calibration=rows('calibration'), evaluation=rows('audit'), archived_greedy=copy.deepcopy(greedy),
        candidate_sequences=len(NAMES)*len(development)*3, training_updates=0,
        scoring='sum_answer_and_eos_log_probability_fp32', offsets=dict(grid=list(GRID), late=0., ridge=RIDGE),
        limitations=['Exposed development partitions, not an untouched held-out test.',
                    'Evaluation is small and source-confounded; physical-leaf independence is unknown.',
                    'Adapter seeds reuse the same photos, not independent evaluation cohorts.',
                    'No automatic model promotion or claim of equivalence.'])


def validate_protocol(value):
    """Validate the full protocol shape again at a boundary without opening Fit images."""
    require(value.get('schema') == SCHEMA and value.get('kind') in ('real', 'generated')
            and value.get('held_test') is False and value.get('training_updates') == 0
            and value.get('labels') == list(LABELS) and value.get('checkpoint_names') == list(NAMES)
            and value.get('model_revision') == REVISION and value.get('scorer_source_sha256') == SCORER_SHA
            and value.get('scoring') == 'sum_answer_and_eos_log_probability_fp32'
            and value.get('offsets') == dict(grid=list(GRID), late=0., ridge=RIDGE), 'protocol changed')
    require(set(value['checkpoint_pins']) == set(NAMES) and all(valid_pin(x) for x in value['checkpoint_pins'].values()),
            'checkpoint pins differ')
    rows = value['calibration'] + value['evaluation']
    require(len({r['image_id'] for r in rows}) == len(rows), 'duplicate diagnostic image')
    for key, role in [('calibration', 'calibration'), ('evaluation', 'audit')]:
        rr = value[key]
        require(rr and all(r['role'] == role and r['split'] == 'validation' and r['label_id'] in LABELS for r in rr),
                'diagnostic partition differs')
        require(set(r['label_id'] for r in rr) == set(LABELS), 'missing diagnostic class')
        for r in rr:
            reference(r['image']); reference(r['prepared_image'])
    for key in ('group_id',):
        require(not ({r[key] for r in value['calibration']} & {r[key] for r in value['evaluation']}), 'partition group leakage')
    sets = [{r[k]['sha256'] for r in value[part] for k in ('image', 'prepared_image')}
            for part in ('calibration', 'evaluation')]
    require(not sets[0] & sets[1], 'partition pixel leakage')
    require(value['candidate_sequences'] == len(NAMES)*len(rows)*3, 'work cap differs')
    if value['kind'] == 'real':
        require(value['manifest_sha256'] == MANIFEST_SHA and value['excluded_fit_images'] == 580
                and value['fit_counts'] == [102,373,105], 'Fit provenance differs')
        for key, counts, source in [('calibration',[9,98,12],'plantvillage'), ('evaluation',[5,3,11],'plantseg')]:
            require([sum(r['label_id'] == c for r in value[key]) for c in LABELS] == counts
                    and all(r['dataset_id'] == source for r in value[key]), 'real diagnostic cohort differs')
    require(set(value['archived_greedy']) == set(NAMES), 'archived runs differ')
    expected = {r['image_id'] for r in rows}
    for archived in value['archived_greedy'].values():
        require(len(archived) == len(rows) and {r['image_id'] for r in archived} == expected
                and all(isinstance(r['raw'],str) and r['label'] == (r['raw'] if r['raw'] in LABELS else None)
                        for r in archived), 'archived predictions differ')
    return value
