"""Authenticate bounded retained prediction records; never read images/models."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath

from leaflab.storage.errors import StorageError
from leaflab.storage.files import read_bytes, safe_path
from .contracts import (ADAPTER_SHA, LABELS, MODEL, PAIR_ID, REVISION, PROVENANCE_FIELDS,
                        check, closed, digest, identity_text, classify_valid_pair,
                        classify_status_pair, source_summaries, validate_snapshot)

BASE = 'outputs/leaf_reference/one_rental_20260923/references'
IMAGE_ROOT = 'outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2'
CORE = 'outputs/reports/2026-09-27_leaf_core_comparison.json'
CORE_SHA = '7c2677c0052036ce008a3a55b8b4a9dad8d47e491ff1a23c121595283e21a8f2'
REPORT = 'outputs/reports/2026-09-24_leaf_model_comparison.json'
REPORT_SHA = 'ec0dda9e44daad4b9a3bd14322950e422265e665645aeb36a8ce496d5ec7e406'
# Accepted campaign export receipt's exact portable import member (no archive read).
IMPORT_SHA = '323e228a4b21f17dae93e9b0dc096a696c0d79e45ff64b8a50b4651c41d57b99'
PARSER = 'qwen_leaf_exact_v1'
PROMPT_SHA = 'c2f47bd3fb18ea05c9212f291d836064bee769c170a3307f4a3723d73bc1bc4d'
NAMES = dict(source='source.json', target='target.json', predictions='predictions.jsonl', binding='predictions.jsonl.binding.json')


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            check(key not in result)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: check(False))


def _accepted_import(root):
    """Independent, already-pinned accepted report anchors the local import.

    Do not rehash/extract the retained large archive. Its prior verification is
    inherited and explicitly identified in the saved path-free provenance.
    """
    core = _json(read_bytes(root/CORE, 2*1024**2, CORE_SHA))
    check(core['sources']['comparison'] == dict(path=REPORT, sha256=REPORT_SHA))
    report = _json(read_bytes(root/REPORT, 2*1024**2, REPORT_SHA))
    check(report['labels'] == LABELS)
    return report['reference_admission'], report['dataset_panels']


def _provenance_template():
    # Pure generated-fixture helper; production fills each field from pinned bytes.
    value = {key: '0'*64 for key in PROVENANCE_FIELDS}
    value.update(parser_version=PARSER, prompt_sha256=PROMPT_SHA,
                 record_sha256={side: {key: '0'*64 for key in NAMES} for side in ('before', 'after')},
                 producer_code_sha256s={'producer.py': '0'*64})
    return value


def _index(rows):
    check(type(rows) is list)
    indexed = {}
    for row in rows:
        check(type(row) is dict)
        identity_text(row.get('image_id'))
        check(row['image_id'] not in indexed)
        indexed[row['image_id']] = row
    return indexed


def _build_snapshot(members, before, after, provenance):
    admitted = _index(members)
    streams = [_index(before), _index(after)]
    check(all(set(stream) == set(admitted) for stream in streams))
    rows = []
    for image_id, member in sorted(admitted.items()):
        check(member.get('eligibility') == 'leaf')
        row = dict(image_id=image_id, image_sha256=member['image_sha256'], group_id=member['group_id'],
                   source_id=member['dataset_id'], split=member['split'], label_id=member['label_id'])
        for side, condition, stream in zip(('before', 'after'), ('qwen_pretrained', 'qwen_lora'), streams):
            prediction = stream[image_id]
            check(type(prediction.get('schema_version')) is int and prediction['schema_version'] == 1
                  and prediction.get('synthetic') is False and prediction.get('condition') == condition
                  and prediction.get('method_id') == 'qwen_leaf_lora_v1' and prediction.get('parser_version') == PARSER)
            check(all(prediction.get(key) == member[key] for key in ('image_sha256', 'group_id', 'dataset_id', 'split')))
            # Historical predictions omit truth/label order. Where present, these
            # must agree; binding and target carry the authoritative ordered labels.
            check('labels' not in prediction or prediction['labels'] == LABELS)
            check('label_id' not in prediction or prediction['label_id'] == member['label_id'])
            row[side] = {key: prediction.get(key) for key in ('status', 'predicted_label', 'raw_text', 'reason')}
        row['outcome'] = classify_status_pair(row['before']['status'], row['after']['status'],
                row['before']['predicted_label'] == row['label_id'], row['after']['predicted_label'] == row['label_id'])
        rows.append(row)
    pair = {side: dict(condition=condition, title=title, model=MODEL, revision=REVISION,
                       adapter_sha256=None if side == 'before' else ADAPTER_SHA)
            for side, condition, title in (('before', 'qwen_pretrained', 'Qwen 4B pretrained'),
                                           ('after', 'qwen_lora', 'Qwen 4B LoRA'))}
    snapshot = dict(schema_version=1, pair_id=PAIR_ID, status='complete', labels=list(LABELS), pair=pair,
                    provenance=deepcopy(provenance), sources=source_summaries(rows), rows=rows)
    validate_snapshot(snapshot)
    return snapshot


def _relative(name):
    check(type(name) is str)
    path = PurePosixPath(name)
    check(not path.is_absolute() and path.parts and '..' not in path.parts and path.as_posix() == name
          and '\\' not in name and ':' not in name and all(ord(c) >= 32 for c in name))
    return name


class PairEvidence:
    def __init__(self, root):
        self.root = safe_path(Path(root).absolute())

    def _load(self):
        authority, historical_metrics = _accepted_import(self.root)
        raw = read_bytes(self.root/BASE/'manifest.json', 1024**2, IMPORT_SHA)
        manifest = _json(raw)
        check(manifest == authority and manifest['synthetic'] is False)
        selected = [e for e in manifest['included'] if e['condition'] in ('qwen_pretrained', 'qwen_lora')]
        check(len(selected) == 2 and len({e['condition'] for e in selected}) == 2)
        selected.sort(key=lambda e: e['condition'] != 'qwen_pretrained')
        streams, bindings, targets = [], [], []
        provenance = _provenance_template()
        provenance.update(accepted_core_sha256=CORE_SHA, accepted_report_sha256=REPORT_SHA,
            import_manifest_sha256=hashlib.sha256(raw).hexdigest(),
            **{key: manifest[key] for key in ('cohort_sha256', 'source_items_sha256', 'target_items_sha256')})
        for side, entry in zip(('before', 'after'), selected):
            check(entry['files'] == {key: entry['condition']+'/'+name for key, name in NAMES.items()})
            closed(entry['sha256'], NAMES)
            payload = {key: read_bytes(self.root/BASE/name, 8*1024**2, entry['sha256'][key])
                       for key, name in entry['files'].items()}
            target = _json(payload['target']); binding = _json(payload['binding'])
            source = _json(payload['source'])
            check(source.get('synthetic') is False and target['synthetic'] is False and target['labels'] == LABELS)
            expected = dict(condition=entry['condition'], method_id='qwen_leaf_lora_v1', model_id=MODEL,
                model_revision=REVISION, labels=LABELS, parser_version=PARSER, prompt_sha256=PROMPT_SHA,
                manifest_sha256=entry['sha256']['target'], source_manifest_sha256=entry['sha256']['source'],
                output_sha256=entry['sha256']['predictions'], adapter_sha256=None if side == 'before' else ADAPTER_SHA)
            check(type(binding['schema_version']) is int and binding['schema_version'] == 1
                  and binding['synthetic'] is False and all(binding.get(k) == v for k, v in expected.items()))
            check(payload['predictions'].endswith(b'\n'))
            streams.append([_json(line) for line in payload['predictions'].splitlines()])
            targets.append(target); bindings.append(binding)
            provenance['record_sha256'][side] = deepcopy(entry['sha256'])
        check(targets[0] == targets[1])
        for key in ('snapshot_sha256', 'code_sha256s'):
            check(bindings[0][key] == bindings[1][key])
        check(selected[0]['provenance'] == selected[1]['provenance'] or
              all(selected[0]['provenance'][key] == selected[1]['provenance'][key]
                  for key in ('producer_receipt_sha256', 'archive_sha256', 'verification_record_sha256')))
        provenance.update(model_snapshot_sha256=bindings[0]['snapshot_sha256'],
                          producer_code_sha256s=deepcopy(bindings[0]['code_sha256s']),
                          **{key: selected[0]['provenance'][key] for key in
                             ('producer_receipt_sha256', 'archive_sha256', 'verification_record_sha256')})
        snapshot = _build_snapshot(targets[0]['items'], *streams, provenance)
        if historical_metrics is not None:
            for panel in snapshot['sources']:
                historical = historical_metrics[panel['source_id']]['individual']
                for side, condition in (('before', 'qwen_pretrained'), ('after', 'qwen_lora')):
                    expected = historical[condition]
                    check(expected['n'] == panel['count'] and expected['correct'] == panel[side]['correct']
                          and expected['valid'] == panel['count']-panel[side]['invalid'])
                    check(all(abs(expected[key]-panel[side][key]) <= 1e-12 for key in ('accuracy', 'macro_f1')))
        private = {}
        for member in targets[0]['items']:
            relative = _relative(member['image_path'])
            check(relative.startswith('images/'))
            private[member['image_id']] = dict(relative_path=IMAGE_ROOT+'/'+relative, image_sha256=member['image_sha256'])
        return snapshot, private

    def _checked_load(self):
        try:
            return self._load()
        except StorageError:
            raise
        except (OSError, KeyError, TypeError, ValueError, UnicodeError) as exc:
            raise StorageError('Comparison evidence is unavailable or conflicts.', 'integrity') from exc

    def snapshot(self):
        return self._checked_load()[0]

    def preview_member(self, image_id):
        identity_text(image_id)
        private = self._checked_load()[1]
        if image_id not in private:
            raise StorageError('Comparison image was not found.', 'not_found')
        return private[image_id]
