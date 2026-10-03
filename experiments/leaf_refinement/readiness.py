"""Source-only engineering measurements; never training or accuracy evidence."""
from collections import defaultdict
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import resource
import sys
import time

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
SOURCES = ('plantseg', 'plantvillage')
PRECISION = 'float32'
CENTRAL_FOCUS = [0.25, 0.25, 0.75, 0.75]


def select_examples(items):
    """Lexicographic image IDs, first image of each of two groups per cell."""
    cells = defaultdict(list)
    seen = set(); groups = {}
    for row in items:
        if not isinstance(row, dict):
            raise ValueError('source-training records required')
        identity, group = row.get('image_id'), row.get('group_id')
        cell = row.get('dataset_id'), row.get('label_id')
        if (not isinstance(identity, str) or not identity or identity in seen
                or not isinstance(group, str) or not group
                or cell[0] not in SOURCES or cell[1] not in LABELS
                or row.get('split') != 'train' or row.get('eligibility') != 'leaf'):
            raise ValueError('unique admitted source-training leaf records required')
        if group in groups and groups[group] != cell:
            raise ValueError('group cannot cross dataset or class')
        seen.add(identity); groups[group] = cell
        cells[cell].append(row)
    expected = {(s, label) for s in SOURCES for label in LABELS}
    if set(cells) != expected:
        raise ValueError('all six source/class cells required')
    selected = []
    for cell in sorted(cells):
        used = set()
        for row in sorted(cells[cell], key=lambda r: r['image_id']):
            if row['group_id'] not in used:
                used.add(row['group_id']); selected.append(dict(row))
                if len(used) == 2:
                    break
        if len(used) != 2:
            raise ValueError('two distinct groups per source/class cell required')
    return selected


def nearest_rank_p95(values):
    if (not isinstance(values, (tuple, list)) or not values
            or any(type(x) not in (float, int) or not math.isfinite(x) or x <= 0 for x in values)):
        raise ValueError('finite positive timing samples required')
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def latency_gate(cases):
    if not cases:
        raise ValueError('timing cases required')
    passed = True
    for case in cases:
        samples = case.get('latency_seconds')
        if not isinstance(samples, list) or len(samples) != 20:
            raise ValueError('twenty measured samples per image/mode required')
        passed = nearest_rank_p95(samples) <= 5.0 and passed
    return passed


def image_call(predictor, row, image_root, mode):
    """Return one timed call: hash + decode + orient + predictor + output checks."""
    if mode not in ('automatic', 'focus'):
        raise ValueError('known engineering mode required')
    relative = row.get('image_path'); digest = row.get('image_sha256')
    if (type(relative) is not str or '\\' in relative
            or type(digest) is not str or len(digest) != 64
            or any(c not in '0123456789abcdef' for c in digest)):
        raise ValueError('relative image path and content identity required')
    path = PurePosixPath(relative); root = Path(image_root).resolve()
    if path.is_absolute() or '..' in path.parts or path.as_posix() != relative:
        raise ValueError('image path must remain within admitted root')
    target = root.joinpath(*path.parts)
    if not target.is_file() or target.is_symlink() or target.resolve() != target:
        raise ValueError('regular nonsymlink admitted image required')

    def call():
        from PIL import Image, ImageOps
        if not target.is_file() or target.is_symlink() or target.resolve() != target:
            raise ValueError('image identity changed')
        if target.stat().st_size > 8 * 1024 * 1024:
            raise ValueError('image exceeds8MiB')
        content = target.read_bytes()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError('image content identity changed')
        with Image.open(io.BytesIO(content)) as raw:
            if raw.format not in ('JPEG', 'PNG', 'WEBP') or raw.width * raw.height > 20_000_000:
                raise ValueError('unsupported or oversized image')
            raw.load()
            rgb = ImageOps.exif_transpose(raw).convert('RGB')
        result = predictor.predict(rgb, mode=mode,
                                   focus_box=list(CENTRAL_FOCUS) if mode == 'focus' else None)
        scores = result.get('scores')
        if (type(scores) is not list or len(scores) != 3
                or any(type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1 for x in scores)
                or abs(sum(scores) - 1.0) > 1e-6
                or result.get('predicted_label') != LABELS[max(range(3), key=lambda i: scores[i])]):
            raise ValueError('finite ordered prediction scores required')
        return result
    return call


def _measure(call):
    start = time.perf_counter()
    call()
    return time.perf_counter() - start


def _peak_rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform == 'darwin' else value * 1024)


def run_benchmark(factory, items, image_root, source_manifest_sha256, *,
                  measure=None, rss=None, max_seconds=1800):
    """Measure untrained P/A/M graphs. The caller sets CPU2threads/FP32.

    Injection points support generated tests; they are not evidence for a real
    readiness claim. This function saves no predictions, photographs or heads.
    """
    if (type(source_manifest_sha256) is not str or len(source_manifest_sha256) != 64
            or any(c not in '0123456789abcdef' for c in source_manifest_sha256)
            or type(max_seconds) not in (int, float) or not 0 < max_seconds <= 1800):
        raise ValueError('source identity and bounded benchmark time required')
    examples = select_examples(items)
    measure = _measure if measure is None else measure
    rss = _peak_rss if rss is None else rss
    deadline = time.monotonic() + max_seconds
    graphs = {}
    for arm in ('P', 'A', 'M'):
        start = time.perf_counter()
        predictor = factory(arm)
        cold_load = time.perf_counter() - start
        identity = predictor.describe()
        if identity.get('engineering_only') is not True:
            raise ValueError('initialized engineering-only head identity required')
        cases = []
        for row in examples:
            for mode in ('automatic', 'focus'):
                call = image_call(predictor, row, image_root, mode)
                samples = []
                for repeat in range(23):
                    if time.monotonic() >= deadline:
                        raise TimeoutError('fixed engineering deadline exceeded')
                    if repeat < 3:
                        call()
                    else:
                        samples.append(measure(call))
                p95 = nearest_rank_p95(samples)
                cases.append(dict(image_id=row['image_id'], mode=mode,
                                  latency_seconds=samples, p95_seconds=p95, passed=p95 <= 5.0))
        graphs[arm] = dict(model_identity=identity, cold_load_seconds=cold_load,
                           cases=cases, passed=latency_gate(cases))
        del call, predictor
    peak = rss()
    if type(peak) is not int or peak <= 0:
        raise ValueError('positive measured process peak RSS required')
    fields = ('image_id', 'group_id', 'dataset_id', 'label_id', 'image_sha256')
    return dict(schema_version=1, kind='leaf_refinement_cpu_feasibility',
                stage='initialized_engineering', complete=True, device='cpu', threads=2,
                precision=PRECISION, source_manifest_sha256=source_manifest_sha256,
                warmups=3, repetitions=20, p95_limit_seconds=5.0, rss_limit_bytes=2147483648,
                peak_rss_bytes=peak, examples=[{k: row[k] for k in fields} for row in examples],
                graphs=graphs, passed=peak <= 2147483648 and all(g['passed'] for g in graphs.values()))


def benchmark_from_paths(admission, source_manifest, image_root, output):
    """Explicit bounded engineering CLI, never imports or fits scientific heads."""
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or output.resolve() != output:
        raise ValueError('fresh nonsymlink output required')
    from .assets import read_bytes, load_encoder, json_bytes, write_new
    from .runtime import engineering_predictor
    raw = read_bytes(Path(source_manifest).absolute(), maximum=8 * 2**20)
    source_sha = hashlib.sha256(raw).hexdigest()
    if source_sha != '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f':
        raise ValueError('original admitted source manifest required')
    document = json.loads(raw)
    items = [r for r in document['items'] if r['split'] == 'train']
    if len(document['items']) != 718 or len(items) != 580:
        raise ValueError('original580training/138validation source required')
    select_examples(items)
    import platform
    import torch
    previous_threads = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        started = time.perf_counter()
        encoder, identity = load_encoder(Path(admission).absolute())
        encoder_load_seconds = time.perf_counter() - started
        result = run_benchmark(
            lambda arm: engineering_predictor(encoder, identity, arm=arm),
            items, image_root, source_sha)
        result.update(encoder_load_seconds=encoder_load_seconds,
                      cold_load_scope='shared encoder separately; per-graph head initialization only',
                      timing_scope='image integrity + bounded decode/orient + crop if requested + preprocess + FP32 forward + score checks',
                      environment=dict(python=platform.python_version(), torch=torch.__version__,
                                       platform=platform.platform(), machine=platform.machine()),
                      limitation='Initialized discarded heads; source-only engineering latency, not accuracy or field evidence.')
        output.parent.mkdir(parents=True, exist_ok=True)
        write_new(output, json_bytes(result))
        return result
    finally:
        torch.set_num_threads(previous_threads)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--admission', required=True)
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--image-root', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    result = benchmark_from_paths(args.admission, args.source_manifest, args.image_root, args.output)
    print(json.dumps(dict(passed=result['passed'], peak_rss_bytes=result['peak_rss_bytes'],
                         graphs={k: max(c['p95_seconds'] for c in v['cases'])
                                 for k, v in result['graphs'].items()}), sort_keys=True))


if __name__ == '__main__':
    main()
