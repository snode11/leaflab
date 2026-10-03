"""Read-only feasibility gates; never author human annotations or authorize runs."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
MODES = ('raw_crop', 'gray_world', 'raw_pair', 'rgb_relative', 'log_relative')


def _number(value, *, positive=False):
    return type(value) in (int, float) and math.isfinite(value) and (value > 0 if positive else value >= 0)


def _read_json(path):
    def pairs(items):
        obj = {}
        for k, v in items:
            if k in obj:
                raise ValueError('duplicate JSON key')
            obj[k] = v
        return obj
    def constant(value):
        raise ValueError('nonfinite JSON')
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=pairs, parse_constant=constant)


def _pilot_items(pilot):
    if (type(pilot) is not dict or type(pilot.get('schema_version')) is not int
            or pilot['schema_version'] != 1 or pilot.get('synthetic') is not False):
        raise ValueError('real schema_version 1 pilot required')
    rows = pilot.get('items')
    if type(rows) is not list or len(rows) != 60:
        raise ValueError('pilot requires exactly 60 sampled images')
    items, groups = {}, set()
    for row in rows:
        if type(row) is not dict or any(type(row.get(k)) is not str or not row[k].strip()
                for k in ('image_id', 'group_id', 'dataset_id', 'label_id')):
            raise ValueError('pilot identity fields required')
        if row['split'] != 'train' or row['dataset_id'] not in ('plantvillage', 'plantseg'):
            raise ValueError('pilot must contain source-training images only')
        group = (row['dataset_id'], row['group_id'])
        if row['image_id'] in items or group in groups:
            raise ValueError('pilot IDs and observed groups must be unique')
        items[row['image_id']] = row; groups.add(group)
    if Counter(row['label_id'] for row in rows) != dict.fromkeys(LABELS, 20):
        raise ValueError('pilot requires 20 images per exact class')
    return items


def _cpu_gate(report):
    """B's untrained synthetic CPU measurement schema; no efficacy inference."""
    try:
        if (type(report) is not dict or type(report.get('schema_version')) is not int
                or report['schema_version'] != 1 or report.get('device') != 'cpu'
                or report.get('trained') is not False or report.get('synthetic') is not True
                or type(report.get('machine')) is not str or not report['machine'].strip()):
            raise ValueError('named untrained CPU report required')
        modes = report['modes']
        if type(modes) is not list or len(modes) != 5 or {x['mode'] for x in modes} != set(MODES):
            raise ValueError('exact five CPU modes required')
        for row in modes:
            if any(not _number(row[k], positive=True) for k in ('warm_p95_seconds', 'warm_p50_seconds', 'cold_start_seconds')):
                raise ValueError('finite positive CPU times required')
            if row['warm_p50_seconds'] > row['warm_p95_seconds']:
                raise ValueError('CPU quantile order inconsistent')
            raw = row['warm_seconds']
            if type(raw) is not list or not raw or any(not _number(x, positive=True) for x in raw):
                raise ValueError('raw CPU timing samples required')
            ordered = sorted(raw)
            def quantile(q):
                position = (len(ordered) - 1) * q
                lower = int(position); fraction = position - lower
                return ordered[lower] + fraction * (ordered[min(lower + 1, len(ordered) - 1)] - ordered[lower])
            if not math.isclose(row['warm_p95_seconds'], quantile(.95), rel_tol=1e-6, abs_tol=1e-9) or not math.isclose(row['warm_p50_seconds'], quantile(.5), rel_tol=1e-6, abs_tol=1e-9):
                raise ValueError('CPU summaries disagree with raw measurements')
        p95 = max(row['warm_p95_seconds'] for row in modes)
        if not _number(report['warm_p95_seconds'], positive=True) or not math.isclose(report['warm_p95_seconds'], p95):
            raise ValueError('top-level CPU p95 disagrees with modes')
        rss = report['peak_rss_bytes']
        if type(rss) is not int or rss <= 0:
            raise ValueError('positive measured process RSS required')
        return dict(passed=p95 <= 2 and rss <= 2**31, machine=report['machine'],
                    warm_p95_seconds=p95, peak_rss_bytes=rss, evidence='untrained synthetic CPU timing only')
    except (KeyError, TypeError, ValueError) as exc:
        return dict(passed=False, reason=str(exc), evidence='missing or invalid CPU report')


def _annotation_document(path, items, image_sizes, digest):
    from .data import validate_annotation
    doc = _read_json(path)
    if (type(doc) is not dict or type(doc.get('schema_version')) is not int
            or doc['schema_version'] != 1 or doc.get('manifest_sha256') != digest):
        raise ValueError('annotation schema/pilot digest mismatch')
    person = doc.get('annotator_id')
    if type(person) is not str or not person.strip() or type(doc.get('annotations')) is not list:
        raise ValueError('annotator identity and rows required')
    rows = {}
    for row in doc['annotations']:
        if type(row) is not dict:
            raise ValueError('annotation row must be an object')
        image_id = row.get('image_id')
        if type(image_id) is not str or image_id not in items or image_id in rows:
            raise ValueError('duplicate or unexpected annotation image_id')
        if row.get('annotator_id') != person or row.get('human_confirmed') is not True:
            raise ValueError('consistent annotator and explicit human confirmation required')
        rows[image_id] = validate_annotation(row, items[image_id], image_sizes[image_id])
    if set(rows) != set(items):
        raise ValueError('incomplete annotation panel')
    return person, rows


def assess_readiness(pilot, annotation_paths, cpu_report, *, image_sizes,
                     manifest_sha256, software_checks_passed=False):
    """Compute pilot feasibility, not approval or an attestable human identity.

    manifest_sha256 is the exact loaded pilot file SHA, supplied by the caller.
    image_sizes are EXIF-oriented (width,height) from the governed images.
    The CLI obtains both read-only; the pure function supports generated tests.
    """
    items = _pilot_items(pilot)
    if type(manifest_sha256) is not str or re.fullmatch('[0-9a-f]{64}', manifest_sha256) is None:
        raise ValueError('exact pilot SHA256 required')
    if type(software_checks_passed) is not bool:
        raise ValueError('software check declaration must be boolean')
    blockers, annotations, summaries = [], {}, {}
    if type(annotation_paths) not in (list, tuple) or len(annotation_paths) != 2:
        blockers.append('two_annotators_required')
    else:
        for position, path in enumerate(annotation_paths):
            try:
                person, rows = _annotation_document(path, items, image_sizes, manifest_sha256)
                if person in annotations:
                    raise ValueError('distinct annotator identities required')
                annotations[person] = rows
            except (OSError, ValueError, KeyError, TypeError) as exc:
                blockers.append(f'annotation_{position + 1}_invalid: {exc}')
    for person, rows in sorted(annotations.items()):
        classes = {}
        for label in LABELS:
            selected = [rows[k] for k, item in items.items() if item['label_id'] == label]
            counts = Counter(row['reference_status'] for row in selected)
            rate = counts['usable'] / 20
            classes[label] = dict(n_images=20, usable=counts['usable'], none=counts['none'],
                                 uncertain=counts['uncertain'], usable_rate=rate)
            if rate < .8:
                blockers.append(f'usable_rate_below_threshold:{person}:{label}')
        times = [r['elapsed_seconds'] for r in rows.values()]
        summaries[person] = dict(classes=classes, elapsed_seconds_total=sum(times),
                                 elapsed_seconds_median=statistics.median(times))
    agreement = None; table = {a: dict.fromkeys(('usable', 'none', 'uncertain'), 0)
                               for a in ('usable', 'none', 'uncertain')}
    if len(annotations) == 2:
        first, second = [annotations[k] for k in sorted(annotations)]
        for key in items:
            table[first[key]['reference_status']][second[key]['reference_status']] += 1
        # Uncertain/uncertain is not evidence of reliable availability agreement.
        agreement = (table['usable']['usable'] + table['none']['none']) / 60
        if agreement < .8:
            blockers.append('availability_agreement_below_threshold')
    cpu = _cpu_gate(cpu_report)
    if not cpu['passed']:
        blockers.append('cpu_gate_failed')
    passed = len(annotations) == 2 and not blockers
    return dict(schema_version=1, manifest_sha256=manifest_sha256,
        software_ready=software_checks_passed, pilot_gate_passed=passed,
        source_screen_preparation_ready=passed and software_checks_passed,
        training_screen_ready=False, full_study_ready=False, paid_run_ready=False,
        blockers=blockers, annotators=summaries, availability_agreement=agreement,
        availability_table=table, availability_denominator=60, cpu=cpu,
        training_screen_blockers=['adjudicated_source_train_validation_manifest_required',
            'expanded_genuine_annotations_required', 'source_screen_protocol_lock_required'],
        full_study_blockers=['training_screen_not_admitted', 'full_protocol_comparator_lock_required',
            'external_source_status_unresolved', 'later_budget_restart_decision_required'],
        limitations=['human_identity_not_independently_verified',
            'human_confirmed is a recorded declaration, not proof of two independent people',
            'pilot feasibility is not disease accuracy or farmer validation',
            'untrained CPU report does not validate trained deployment',
            'existing external results are exposed, not new confirmatory holdouts'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', required=True, type=Path)
    parser.add_argument('--annotations', nargs='*', type=Path, default=[])
    parser.add_argument('--cpu-report', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    from .data import load_manifest, safe_image_path
    pilot = load_manifest(args.pilot)
    sizes = {}
    if args.annotations:
        from PIL import Image, ImageOps
        for item in pilot['items']:
            with Image.open(safe_image_path(item, pilot['image_root'])) as image:
                oriented = ImageOps.exif_transpose(image)
                sizes[item['image_id']] = oriented.size
                oriented.close()
    report = assess_readiness(pilot, args.annotations,
        _read_json(args.cpu_report) if args.cpu_report else None,
        image_sizes=sizes, manifest_sha256=hashlib.sha256(args.pilot.read_bytes()).hexdigest())
    if args.output:
        from .evaluate import write_report
        write_report(args.output, report)
    else:
        print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['pilot_gate_passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
