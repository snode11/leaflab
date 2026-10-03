"""One bounded train-only nested study; no pixels, GPU, network or validation run."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import time

from .challenger_features import load_feature_cache
from .challenger_referee_train import run_nested_referee
from .challenger_referee_evaluate import summarize_referee

HEADROOM = 15 * 1024**3
LIMIT_BYTES = 50 * 1024**2


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n')


def _codes():
    root = Path(__file__).parent
    return {name: _sha(root/name) for name in ('challenger.py', 'challenger_features.py',
        'challenger_train.py', 'challenger_referee.py', 'challenger_referee_train.py',
        'challenger_referee_evaluate.py', 'challenger_referee_run.py')}


def run_referee_study(cache_path, base_checkpoint, output_dir, *, synthetic=False,
                       base_epochs=40, policy_epochs=80):
    if (type(synthetic) is not bool or type(base_epochs) is not int or base_epochs < 1
            or type(policy_epochs) is not int or policy_epochs < 1):
        raise ValueError('valid explicit synthetic flag and integer epochs required')
    if not synthetic and (base_epochs, policy_epochs) != (40, 80):
        raise ValueError('real fixed recipe may not be overridden')
    output = Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve() != output:
        raise ValueError('fresh nonsymlink output required')
    ancestor = output.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    if shutil.disk_usage(ancestor).free < HEADROOM + LIMIT_BYTES:
        raise ValueError('insufficient storage; retain 15GiB headroom')
    payload, binding = load_feature_cache(cache_path, synthetic=synthetic)
    items = [row for row in payload['items'] if row['split'] == 'train']
    # No validation feature slice, prediction or metric is computed here.
    del payload
    base_sha = _sha(base_checkpoint)
    codes = _codes()
    started = time.monotonic()
    output.mkdir(parents=True, exist_ok=False)
    _write(output/'recipe.json', dict(schema_version=1, synthetic=synthetic,
        base_epochs=base_epochs, policy_epochs=policy_epochs,
        cache_path=str(Path(cache_path).absolute()), cache_sha256=binding['cache_sha256'],
        base_checkpoint=str(Path(base_checkpoint).absolute()), base_checkpoint_sha256=base_sha,
        code_sha256s=codes, fit_deadline_seconds=900, artifact_limit_bytes=LIMIT_BYTES,
        scope='nested group-held training development only; no validation/external evaluation'))
    print('Leaf referee: nested training-only study', flush=True)
    fitted = run_nested_referee(cache_path, base_checkpoint, output/'fit',
        synthetic=synthetic, base_epochs=base_epochs, policy_epochs=policy_epochs, max_seconds=900)
    if fitted.get('complete') is not True:
        raise ValueError('nested fit is incomplete')
    for name, digest in fitted['outputs'].items():
        if Path(name).name != name or _sha(output/'fit'/name) != digest:
            raise ValueError('nested fit artifact binding mismatch')
    rows = [json.loads(line) for line in (output/'fit'/'nested_predictions.jsonl').read_text().splitlines()]
    folds = json.loads((output/'fit'/'folds.json').read_text())
    report = summarize_referee(items, rows, folds=folds, synthetic=synthetic)
    _write(output/'report.json', report)
    if _sha(base_checkpoint) != base_sha or _codes() != codes:
        raise ValueError('base/code changed during run')
    files = sorted(p for p in output.rglob('*') if p.is_file())
    sizes = sum(path.stat().st_size for path in files)
    if sizes + 16384 > LIMIT_BYTES or shutil.disk_usage(output).free < HEADROOM:
        raise ValueError('storage allowance/headroom failed before completion')
    completion = dict(schema_version=1, method_id='leaf_challenger_referee_study_v1',
        complete=True, synthetic=synthetic, source_train_images=len(items),
        source_validation_images_evaluated=0, external_images_evaluated=0,
        cache_sha256=binding['cache_sha256'], base_checkpoint_sha256=base_sha,
        code_sha256s=codes, new_artifact_bytes=sizes,
        byte_count_scope='run files before this completion record',
        elapsed_seconds=time.monotonic()-started,
        base_fits=fitted['base_fits'], policy_fits=fitted['policy_fits'],
        environment=dict(python=platform.python_version(),
            torch=str(__import__('torch').__version__), platform=platform.platform(),
            device='cpu', threads=2),
        outputs={str(path.relative_to(output)): _sha(path) for path in files},
        claim_scope='nested training-development result; no independent-test superiority claim')
    _write(output/'completion.json', completion)
    print('Leaf referee: nested study complete', flush=True)
    return completion


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True)
    parser.add_argument('--base-checkpoint', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run_referee_study(args.cache, args.base_checkpoint, args.output), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
