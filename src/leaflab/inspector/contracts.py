"""Closed snapshot schema and annotation-relative full-population metrics."""
import json
import math
import re

from leaflab.storage.errors import StorageError, require

LABELS = ['early_blight', 'late_blight', 'leaf_mold']
PAIR_ID = 'qwen4b_leaf_pretrained_to_lora_v1'
MODEL = 'Qwen/Qwen3-VL-4B-Instruct'
REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'
ADAPTER_SHA = 'dc71828968b20f48967a76a96fb62dc9eb12eca4e8298ac64130bed030cea056'
PANELS = (('plantcity', 'PlantCity', 842), ('plantseg', 'PlantSeg', 39), ('imtiaz', 'Imtiaz', 59))
OUTCOMES = ('improved', 'regressed', 'still_correct', 'still_incorrect', 'unresolved')
PROVENANCE_FIELDS = ('accepted_core_sha256', 'accepted_report_sha256', 'import_manifest_sha256',
                     'cohort_sha256', 'source_items_sha256', 'target_items_sha256',
                     'parser_version', 'prompt_sha256', 'model_snapshot_sha256',
                     'producer_receipt_sha256', 'archive_sha256', 'verification_record_sha256',
                     'record_sha256', 'producer_code_sha256s')


def check(condition):
    require(condition, 'Comparison evidence is incomplete or conflicts.', 'integrity')


def closed(value, keys):
    check(type(value) is dict and set(value) == set(keys))


def digest(value):
    check(type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None)


def identity_text(value):
    check(type(value) is str and re.fullmatch('[A-Za-z0-9_.-]{1,200}', value) is not None)


def classify_valid_pair(before_correct, after_correct):
    check(type(before_correct) is bool and type(after_correct) is bool)
    return {(False, True): 'improved', (True, False): 'regressed',
            (True, True): 'still_correct', (False, False): 'still_incorrect'}[(before_correct, after_correct)]


def classify_status_pair(before_status, after_status, before_correct, after_correct):
    check(before_status in ('valid', 'invalid', 'error') and after_status in ('valid', 'invalid', 'error'))
    if before_status != 'valid' or after_status != 'valid':
        return 'unresolved'
    return classify_valid_pair(before_correct, after_correct)


def calculate_metrics(rows, side):
    """Invalid/error contributes FN and remains in the accuracy denominator."""
    check(bool(rows) and side in ('before', 'after'))
    correct = sum(r[side]['status'] == 'valid' and r[side]['predicted_label'] == r['label_id'] for r in rows)
    invalid = sum(r[side]['status'] != 'valid' for r in rows)
    f1s = []
    for label in LABELS:
        tp = sum(r['label_id'] == label and r[side]['status'] == 'valid' and r[side]['predicted_label'] == label for r in rows)
        fp = sum(r['label_id'] != label and r[side]['status'] == 'valid' and r[side]['predicted_label'] == label for r in rows)
        fn = sum(r['label_id'] == label for r in rows)-tp
        f1s.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.)
    return dict(accuracy=correct/len(rows), macro_f1=sum(f1s)/3, correct=correct, invalid=invalid)


def source_summaries(rows):
    summaries = []
    for source, name, count in PANELS:
        selected = [r for r in rows if r['source_id'] == source]
        check(len(selected) == count)
        summaries.append(dict(source_id=source, name=name, count=count,
            before=calculate_metrics(selected, 'before'), after=calculate_metrics(selected, 'after'),
            outcomes={outcome: sum(r['outcome'] == outcome for r in selected) for outcome in OUTCOMES}))
    return summaries


def validate_prediction(value):
    closed(value, ('status', 'predicted_label', 'raw_text', 'reason'))
    check(type(value['status']) is str and value['status'] in ('valid', 'invalid', 'error'))
    check(type(value['raw_text']) is str and len(value['raw_text']) <= 8192)
    check(value['reason'] is None or (type(value['reason']) is str and len(value['reason']) <= 2048))
    if value['status'] == 'valid':
        check(type(value['predicted_label']) is str and value['predicted_label'] in LABELS)
    else:
        check(value['predicted_label'] is None)


def validate_provenance(value):
    closed(value, PROVENANCE_FIELDS)
    for key in PROVENANCE_FIELDS:
        if key in ('record_sha256', 'producer_code_sha256s', 'parser_version'):
            continue
        digest(value[key])
    check(value['parser_version'] == 'qwen_leaf_exact_v1')
    closed(value['record_sha256'], ('before', 'after'))
    for side in ('before', 'after'):
        closed(value['record_sha256'][side], ('source', 'target', 'binding', 'predictions'))
        for sha in value['record_sha256'][side].values(): digest(sha)
    codes = value['producer_code_sha256s']
    check(type(codes) is dict and 1 <= len(codes) <= 32)
    for name, sha in codes.items():
        identity_text(name)
        digest(sha)


def validate_snapshot(snapshot):
    """Validate stored JSON without current files or a model runtime.

    Admission belongs to PairEvidence; this validator reconstructs all summaries
    and refuses malformed/tampered saved snapshots, not externally authored data.
    """
    try:
        closed(snapshot, ('schema_version', 'pair_id', 'status', 'labels', 'pair', 'provenance', 'sources', 'rows'))
        check(type(snapshot['schema_version']) is int and snapshot['schema_version'] == 1)
        check(snapshot['pair_id'] == PAIR_ID and snapshot['status'] == 'complete')
        check(type(snapshot['labels']) is list and snapshot['labels'] == LABELS)
        closed(snapshot['pair'], ('before', 'after'))
        for side, condition in (('before', 'qwen_pretrained'), ('after', 'qwen_lora')):
            value = snapshot['pair'][side]
            closed(value, ('condition', 'title', 'model', 'revision', 'adapter_sha256'))
            check(value['condition'] == condition and value['model'] == MODEL and value['revision'] == REVISION)
            check(type(value['title']) is str and 1 <= len(value['title']) <= 120)
            check(value['adapter_sha256'] == (None if side == 'before' else ADAPTER_SHA))
        validate_provenance(snapshot['provenance'])
        rows = snapshot['rows']
        check(type(rows) is list and len(rows) == 940)
        ids = []
        for row in rows:
            closed(row, ('image_id', 'image_sha256', 'group_id', 'source_id', 'split', 'label_id', 'before', 'after', 'outcome'))
            identity_text(row['image_id']); identity_text(row['group_id']); digest(row['image_sha256'])
            check(row['source_id'] in ('plantcity', 'plantseg', 'imtiaz') and row['label_id'] in LABELS)
            check(row['split'] == ('test' if row['source_id'] == 'plantseg' else 'external'))
            for side in ('before', 'after'): validate_prediction(row[side])
            expected = classify_status_pair(row['before']['status'], row['after']['status'],
                row['before']['predicted_label'] == row['label_id'], row['after']['predicted_label'] == row['label_id'])
            check(row['outcome'] == expected)
            ids.append(row['image_id'])
        check(ids == sorted(ids) and len(set(ids)) == 940)
        summaries = source_summaries(rows)
        check(type(snapshot['sources']) is list and len(snapshot['sources']) == 3)
        for actual, expected in zip(snapshot['sources'], summaries):
            closed(actual, ('source_id', 'name', 'count', 'before', 'after', 'outcomes'))
            check(type(actual['count']) is int and all(actual[k] == expected[k] for k in ('source_id', 'name', 'count')))
            closed(actual['outcomes'], OUTCOMES)
            check(all(type(v) is int and v >= 0 for v in actual['outcomes'].values()) and actual['outcomes'] == expected['outcomes'])
            for side in ('before', 'after'):
                closed(actual[side], ('accuracy', 'macro_f1', 'correct', 'invalid'))
                for key in ('correct', 'invalid'):
                    check(type(actual[side][key]) is int and actual[side][key] == expected[side][key])
                for key in ('accuracy', 'macro_f1'):
                    number = actual[side][key]
                    check(type(number) in (int, float) and math.isfinite(number) and 0 <= number <= 1
                          and abs(number-expected[side][key]) <= 1e-12)
        check(len(json.dumps(snapshot, sort_keys=True, ensure_ascii=True, allow_nan=False).encode()) <= 8*1024**2)
    except StorageError:
        raise
    except (KeyError, TypeError, ValueError, OverflowError, UnicodeError) as exc:
        raise StorageError('Comparison evidence is incomplete or conflicts.', 'integrity') from exc
