"""Bounded local head-only feasibility run; never launches GPU or downloads assets."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import time

from .challenger_features import extract_features, load_feature_cache, HEADROOM
from .challenger_train import fit_challenger, load_challenger, RECIPE
from .challenger_evaluate import evaluate_challenger

LIMIT_BYTES = 250 * 1024**2


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n')


def _code_hashes():
    root = Path(__file__).parent
    return {name: _sha(root/name) for name in ('challenger.py', 'challenger_features.py',
        'challenger_train.py', 'challenger_evaluate.py', 'challenger_run.py')}


def run_challenger(source_manifest, encoder_weights, output_dir, *, image_root=None,
                   synthetic=False, image_size=224, epochs=40, gate_epochs=80):
    """Single fresh run. Generated tests may shorten epochs; real recipe is fixed."""
    if type(synthetic) is not bool:
        raise ValueError('exact synthetic flag required')
    if not synthetic and (image_size != 224 or epochs != 40 or gate_epochs != 80):
        raise ValueError('real fixed recipe may not be overridden')
    output = Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve() != output:
        raise ValueError('fresh nonsymlink output required')
    ancestor = output.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    if shutil.disk_usage(ancestor).free < HEADROOM + LIMIT_BYTES:
        raise ValueError('insufficient storage; retain 15GiB headroom')
    source_sha = _sha(source_manifest)
    codes = _code_hashes()
    started = time.monotonic()
    output.mkdir(parents=True, exist_ok=False)
    config = dict(RECIPE, epochs=epochs, gate_epochs=gate_epochs)
    _write(output/'recipe.json', dict(schema_version=1, synthetic=synthetic, recipe=config,
        source_manifest=str(Path(source_manifest).absolute()), source_manifest_sha256=source_sha,
        encoder_weights=str(Path(encoder_weights).absolute()) if encoder_weights else None,
        image_root=str(image_root) if image_root else None, image_size=image_size,
        code_sha256s=codes, feature_deadline_seconds=600, fit_deadline_seconds=900,
        scope='fixed ImageNet features; source-only head fitting; no test-set inference'))
    print('Leaf Challenger: extracting source features', flush=True)
    features = extract_features(source_manifest, encoder_weights, output/'features.pt',
        image_root=image_root, synthetic=synthetic, image_size=image_size, max_seconds=600)
    print('Leaf Challenger: fitting cross-fold and final heads', flush=True)
    fitted = fit_challenger(output/'features.pt', output/'fit', synthetic=synthetic,
        epochs=epochs, gate_epochs=gate_epochs, max_seconds=900)
    print('Leaf Challenger: evaluating source validation', flush=True)
    report = evaluate_challenger(output/'features.pt', output/'fit'/'selected.pt',
                                 output/'evaluation', synthetic=synthetic)
    payload, _ = load_feature_cache(output/'features.pt', synthetic=synthetic)
    counts = Counter(row['split'] for row in payload['items'])
    if (features.get('complete') is not True or fitted.get('complete') is not True
            or report.get('complete') is not True or report['population_count'] != counts['validation']
            or _sha(source_manifest) != source_sha or _code_hashes() != codes):
        raise ValueError('pipeline completeness/source/code binding failed')
    prediction_rows = [json.loads(line) for line in
                       (output/'evaluation'/'predictions.jsonl').read_text().splitlines()]
    if any(row['status'] != 'valid' for row in prediction_rows):
        raise ValueError('prediction errors retained in report; run is not successful')
    files = sorted(p for p in output.rglob('*') if p.is_file())
    sizes = sum(path.stat().st_size for path in files)
    if sizes + 16384 > LIMIT_BYTES or shutil.disk_usage(output).free < HEADROOM:
        raise ValueError('storage allowance/headroom failed before completion')
    completion = dict(schema_version=1, method_id='leaf_challenger_pipeline_v1', complete=True,
        synthetic=synthetic, source_train_images=counts['train'], source_validation_images=counts['validation'],
        source_manifest_sha256=source_sha, automatic_conditions=list(report['conditions']),
        new_artifact_bytes=sizes, byte_count_scope='run files before this completion record',
        elapsed_seconds=time.monotonic()-started, code_sha256s=codes,
        outputs={str(path.relative_to(output)): _sha(path) for path in files},
        claim_scope=report['claim_scope'], external_images_read=0)
    _write(output/'completion.json', completion)
    print('Leaf Challenger: complete source-only feasibility run', flush=True)
    return completion


def challenge_regions(cache_path, checkpoint_path, image_id, excluded_regions, *, synthetic=False):
    """Recompute a user-masked bag without altering automatic evaluation or weights.

    This is a manual sensitivity check, not lesion localization or evidence that
    a user-assisted prediction belongs in an automatic accuracy denominator.
    """
    if (type(excluded_regions) is not list or any(type(r) is not int or not 0 <= r < 9
            for r in excluded_regions) or len(set(excluded_regions)) != len(excluded_regions)):
        raise ValueError('excluded regions must be unique integer IDs0..8')
    from .challenger import CONDITIONS, decide
    from .data import LABELS
    import torch
    payload, binding = load_feature_cache(cache_path, synthetic=synthetic)
    model, metadata = load_challenger(checkpoint_path)
    if (metadata['synthetic'] is not synthetic or any(metadata[k] != binding[k] for k in (
            'cache_sha256', 'source_manifest_sha256', 'source_items_sha256', 'encoder_sha256', 'labels'))):
        raise ValueError('challenge cache/checkpoint ancestry mismatch')
    indices = [i for i, row in enumerate(payload['items']) if row['image_id'] == image_id]
    if len(indices) != 1:
        raise ValueError('exact source image identity required')
    index = indices[0]
    mask = torch.ones(1, 9, dtype=torch.bool)
    mask[0, excluded_regions] = False
    old_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        with torch.inference_mode():
            outputs = model(payload['overview'][index:index+1], payload['regions'][index:index+1], mask)
            decision = decide(outputs, model.gate(outputs['gate_features']))
        return dict(schema_version=1, manual_challenge=True, automatic_benchmark_eligible=False,
            image_id=image_id, excluded_regions=sorted(excluded_regions),
            conditions={name: dict(predicted_label=LABELS[int(decision[name]['predictions'][0])],
                probabilities=decision[name]['scores'][0].tolist()) for name in CONDITIONS},
            detail_available=bool(decision['detail_available'][0]),
            action='fusion' if bool(decision['actions'][0]) else 'preview',
            gate_value=float(decision['gate_values'][0]), attention=outputs['attention'][0].tolist(),
            caveat='Masked bags were not gate-training inputs; manual sensitivity only. Attention is not a lesion annotation.')
    finally:
        torch.set_num_threads(old_threads)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--encoder-weights', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--image-root')
    args = parser.parse_args(argv)
    result = run_challenger(args.source_manifest, args.encoder_weights, args.output, image_root=args.image_root)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
