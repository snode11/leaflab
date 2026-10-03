"""Explicit source-only engineering measurements; no training or accuracy scoring."""
import argparse
import base64
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import statistics
import sys
import subprocess
import time

SOURCE_SHA = '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f'


def summarize_samples(values):
    if not values or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError('Finite nonnegative nonempty measured samples required.')
    return dict(n=len(values), mean_ms=statistics.mean(values),
                p95_ms=sorted(values)[math.ceil(.95 * len(values))-1], max_ms=max(values))


def validate_panel(panel):
    if (panel.get('schema_version') != 1 or panel.get('source_manifest_sha256') != SOURCE_SHA
            or panel.get('cpu_threads') != 2 or panel.get('precision') != 'float32'
            or panel.get('warmup_transactions_per_image') != 3
            or panel.get('measured_transactions_per_image') != 20
            or panel.get('crop_xyxy_normalized') != [.25, .25, .75, .75]):
        raise ValueError('Fixed engineering panel settings differ.')
    rows = panel['items']
    cells = Counter((r['dataset_id'], r['label_id']) for r in rows)
    expected = {(s, l): 2 for s in ('plantseg', 'plantvillage')
                for l in ('early_blight', 'late_blight', 'leaf_mold')}
    if (cells != expected or len({r['image_id'] for r in rows}) != 12
            or len({r['group_id'] for r in rows}) != 12
            or any(r['split'] != 'train' for r in rows)):
        raise ValueError('Exact twelve-image distinct-group source panel required.')


def benchmark(manifest, manifest_sha256, panel_path, *, max_seconds=600):
    started = time.monotonic()
    captured = datetime.now(timezone.utc).isoformat()
    panel_bytes = Path(panel_path).read_bytes()
    panel = json.loads(panel_bytes)
    validate_panel(panel)
    source_bytes = Path(panel['source_manifest']).read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != SOURCE_SHA:
        raise ValueError('Source identity differs.')
    source = {r['image_id']: r for r in json.loads(source_bytes)['items']}
    for row in panel['items']:
        if any(source[row['image_id']][key] != value for key, value in row.items()):
            raise ValueError('Panel item differs from admitted source.')
    from experiments.leaf_interactive.incumbent_launch import load_runtime
    from experiments.leaf_interactive.session import Session
    import torch
    torch.set_num_threads(2)
    report = dict(schema_version=1, complete=False, measured_at_utc=captured,
        panel_sha256=hashlib.sha256(panel_bytes).hexdigest(), manifest_sha256=manifest_sha256,
        cases=[], classifier_calls=0, engineering_targets_passed=False,
        worst_case_p95_ms=None, timing_scope=panel['timing_scope'],
        exclusions='HTTP/browser network, image-card serving and browser painting excluded; no accuracy scoring.',
        limitation='Deterministic source-only engineering panel; not human usability, assisted accuracy or field performance.')
    phase = 'runtime_load'
    try:
        load_started = time.perf_counter()
        template, _ = load_runtime(manifest, expected_sha256=manifest_sha256)
        report['cold_runtime_load_ms'] = (time.perf_counter() - load_started) * 1000
        report['cold_load_scope'] = 'Runtime admission and construction; excludes Python/module import startup.'
        adapter, bank = template.adapter, template.bank
        phase = 'runtime_provenance'
        report.update(runtime_provenance(manifest, adapter, torch))
        phase = 'original_score_parity'
        report['original_score_parity'] = original_parity(adapter, panel)
        phase = 'engineering_transactions'
        report.update(measure_transactions(adapter, bank, panel, session_factory=Session,
            max_seconds=max(0, max_seconds-(time.monotonic()-started))))
    except Exception as error:
        report.update(complete=False, failure=dict(phase=phase, type=type(error).__name__, message=str(error)))
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != 'darwin':
        peak_rss *= 1024
    report.update(peak_process_rss_bytes=peak_rss, wall_seconds=time.monotonic()-started)
    if report['complete']:
        worst = {mode: max(c['summary'][mode]['p95_ms'] for c in report['cases'])
                 for mode in ('automatic_ms', 'focus_ms', 'search_ms')}
        report.update(worst_case_p95_ms=worst,
            engineering_targets_passed=(worst['automatic_ms'] <= 5000 and worst['focus_ms'] <= 5000
                and worst['search_ms'] <= 250 and peak_rss <= 2*1024**3))
    return report


def runtime_provenance(manifest, adapter, torch):
    record = json.loads(Path(manifest).read_text())
    admission = json.loads(Path(record['reference']['admission']['path']).read_text())
    cpu = platform.processor() or platform.machine()
    if sys.platform == 'darwin':
        cpu = subprocess.check_output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'], text=True).strip()
    assets = dict(classifier=record['classifier']['checkpoint']['path'],
                  reference_index=record['reference']['index']['path'], manifest=str(manifest))
    weights = admission.get('weights_path')
    if weights:
        assets['reference_encoder'] = weights
    modules = dict(classifier=adapter._predictor.model, reference_encoder=adapter._predictor.retrieval.encoder)
    dtypes = {name: sorted({str(p.dtype) for p in model.parameters()}) for name, model in modules.items()}
    devices = {name: sorted({str(p.device) for p in model.parameters()}) for name, model in modules.items()}
    if any(v != ['torch.float32'] for v in dtypes.values()) or any(v != ['cpu'] for v in devices.values()):
        raise ValueError('Measured runtime must actually be CPU FP32.')
    return dict(model=adapter.describe(), cpu_threads=torch.get_num_threads(), parameter_dtypes=dtypes,
        parameter_devices=devices, environment=dict(platform=platform.platform(), machine=platform.machine(),
            cpu=cpu, python=platform.python_version(), torch=torch.__version__),
        asset_bytes={name: Path(path).stat().st_size for name, path in assets.items()},
        asset_storage='Classifier and reference encoder reused in place; only manifest and index newly prepared.',
        reference_index_sha256=record['reference']['index']['sha256'])


def original_parity(adapter, panel):
    """Two images, four forwards, once; separate from engineering transactions."""
    from PIL import Image
    from experiments.leaf_reference.deployment_app import predict_image
    from experiments.leaf_interactive.adapter import crop_image
    row = panel['items'][0]
    raw = (Path(panel['image_root']) / row['image_path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row['image_sha256']:
        raise ValueError('Parity source image identity differs.')
    import io
    image = Image.open(io.BytesIO(raw)).convert('RGB')
    results = []
    for mode, box in [('automatic', None), ('focus', panel['crop_xyxy_normalized'])]:
        actual = adapter.predict(image, mode=mode, focus_box=box)
        original = predict_image(adapter._predictor.model, adapter._predictor.metadata,
                                 crop_image(image, box) if box else image)
        equal = actual['scores'] == original['scores'] and actual['predicted_label'] == original['predicted_label']
        if not equal:
            raise ValueError('Original classifier parity failed.')
        results.append(dict(mode=mode, all_three_scores_exact=equal, label_exact=True))
    return dict(image_id=row['image_id'], image_sha256=row['image_sha256'], conditions=results,
                additional_classifier_calls=4, accuracy_scored=False)


def measure_transactions(adapter, bank, panel, *, session_factory, max_seconds):
    started = time.monotonic()
    features, query = adapter.reference_features, bank.query
    retrieval = {}

    def timed_features(*args, **kwargs):
        tick = time.perf_counter()
        result = features(*args, **kwargs)
        retrieval['embedding_ms'] = (time.perf_counter() - tick) * 1000
        return result

    def timed_query(*args, **kwargs):
        tick = time.perf_counter()
        result = query(*args, **kwargs)
        retrieval['search_ms'] = (time.perf_counter() - tick) * 1000
        return result

    adapter.reference_features, bank.query = timed_features, timed_query
    cases = []
    calls, phase, trial, row = 0, 'panel', None, None
    failure = None
    root = Path(panel['image_root']).resolve()
    try:
        for row in panel['items']:
            path = (root / row['image_path']).resolve()
            if not path.is_relative_to(root):
                raise ValueError('Panel image escapes admitted root.')
            samples = {key: [] for key in ('automatic_ms', 'focus_ms', 'pair_ms',
                       'upload_ms', 'baseline_event_ms', 'focus_event_ms', 'embedding_ms', 'search_ms')}
            case = dict(image_id=row['image_id'], image_sha256=row['image_sha256'],
                        dataset_id=row['dataset_id'], label_id=row['label_id'],
                        samples_ms=samples, complete=False)
            cases.append(case)
            for trial in range(23):
                phase = 'deadline'
                if time.monotonic() - started >= max_seconds:
                    raise TimeoutError('Bounded engineering measurement exceeded its deadline.')
                session = session_factory(adapter, bank)
                retrieval.clear()
                tick = time.perf_counter()
                phase = 'upload'
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != row['image_sha256']:
                    raise ValueError('Engineering image integrity mismatch.')
                uploaded = session.upload(base64.b64encode(raw).decode(), known_group=row['group_id'])
                upload_ms = (time.perf_counter() - tick) * 1000
                phase = 'baseline'
                baseline = session.predict_baseline(uploaded['upload_id'])
                calls += 1
                automatic_ms = (time.perf_counter() - tick) * 1000
                record = session.export_record()
                if record['reference_status'] != 'ready' or len(record['references']) != 4:
                    raise ValueError('Actual reference workflow incomplete.')
                if any(r['group_id'] == row['group_id'] for r in record['references']):
                    raise ValueError('Known query group was not excluded.')
                focus_start = time.perf_counter()
                phase = 'focus'
                focus = session.predict_focus(uploaded['upload_id'], baseline['event_id'],
                                              panel['crop_xyxy_normalized'])
                calls += 1
                focus_ms = (time.perf_counter() - focus_start) * 1000
                if baseline['status'] != 'complete' or focus['status'] != 'complete':
                    raise ValueError('Incomplete engineering prediction.')
                if trial >= 3:
                    values = dict(automatic_ms=automatic_ms, focus_ms=focus_ms,
                        pair_ms=(time.perf_counter()-tick)*1000, upload_ms=upload_ms,
                        baseline_event_ms=baseline['duration_ms'], focus_event_ms=focus['duration_ms'], **retrieval)
                    for key in samples:
                        samples[key].append(values[key])
            summary = {key: summarize_samples(values) for key, values in samples.items()}
            case.update(summary=summary, complete=True)
            print(json.dumps({'engineering_case_complete': len(cases), 'of': len(panel['items'])}), flush=True)
    except Exception as error:
        failure = dict(type=type(error).__name__, message=str(error), phase=phase,
                       image_id=row['image_id'] if row else None, trial_index=trial)
    finally:
        adapter.reference_features, bank.query = features, query
    return dict(complete=failure is None, cases=cases, failure=failure, classifier_calls=calls)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--panel', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists() or args.output.is_symlink():
        parser.error('Fresh measurement output required; do not overwrite earlier evidence.')
    result = benchmark(args.manifest, args.manifest_sha256, args.panel)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
    print(json.dumps({k: result[k] for k in ('engineering_targets_passed', 'worst_case_p95_ms',
                                          'peak_process_rss_bytes', 'wall_seconds')}))
    if not result['complete']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
