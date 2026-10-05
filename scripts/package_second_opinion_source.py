"""Small inactive source package; never admits assets or authorizes execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys

ALLOWLIST = (
    'docs/guides/2026-10-04_second_opinion_source_campaign.md',
    'scripts/package_second_opinion_source.py',
    'scripts/second_opinion_source_campaign.py',
    'experiments/leaf_adaptation/__init__.py',
    'experiments/leaf_adaptation/model.py',
    'experiments/leaf_adaptation/protocol.py',
    'experiments/leaf_adaptation/train.py',
    'experiments/leaf_adaptation_rental/__init__.py',
    'experiments/leaf_adaptation_rental/relocation.py',
    'experiments/leaf_reference/automatic.py',
    'experiments/leaf_reference/automatic_data.py',
    'experiments/leaf_reference/automatic_train.py',
    'experiments/leaf_reference/blindfold.py',
    'experiments/leaf_reference/blindfold_evaluate.py',
    'experiments/leaf_reference/blindfold_train.py',
    'experiments/leaf_reference/challenger.py',
    'experiments/leaf_reference/challenger_evaluate.py',
    'experiments/leaf_reference/challenger_features.py',
    'experiments/leaf_reference/challenger_train.py',
    'experiments/leaf_reference/cross_source_campaign_evaluate.py',
    'experiments/leaf_reference/cross_source_data.py',
    'experiments/leaf_reference/cross_source_evaluate.py',
    'experiments/leaf_reference/cross_source_model.py',
    'experiments/leaf_reference/cross_source_reference.py',
    'experiments/leaf_reference/cross_source_runtime.py',
    'experiments/leaf_reference/cross_source_train.py',
    'experiments/leaf_reference/data.py',
    'experiments/leaf_reference/evaluate.py',
    'experiments/leaf_reference/investigator.py',
    'experiments/leaf_reference/investigator_evaluate.py',
    'experiments/leaf_reference/investigator_gpu_evaluate.py',
    'experiments/leaf_reference/investigator_gpu_train.py',
    'experiments/leaf_reference/investigator_inspection_diagnostic.py',
    'experiments/leaf_reference/investigator_train.py',
    'experiments/leaf_reference/models.py',
    'experiments/leaf_reference/qwen8_evaluate.py',
    'experiments/leaf_reference/qwen8_runtime.py',
    'experiments/leaf_reference/qwen_evaluate.py',
    'experiments/leaf_reference/qwen_runtime.py',
    'experiments/leaf_reference/regions.py',
    'experiments/leaf_reference/relative.py',
    'experiments/leaf_reference/relative_evaluate.py',
    'experiments/leaf_reference/relative_train.py',
    'experiments/leaf_reference/student_evaluate.py',
    'experiments/leaf_reference/student_train.py',
    'experiments/leaf_reference/train.py',
    'experiments/leaf_reference/transforms.py',
    'experiments/leaf_refinement/__init__.py',
    'experiments/leaf_refinement/assets.py',
    'experiments/leaf_refinement/evaluate.py',
    'experiments/leaf_refinement/model.py',
    'experiments/leaf_refinement/runtime.py',
    'experiments/leaf_refinement/train.py',
    'experiments/leaf_second_opinion/__init__.py',
    'experiments/leaf_second_opinion/admission.py',
    'experiments/leaf_second_opinion/analysis_admission.py',
    'experiments/leaf_second_opinion/collector.py',
    'experiments/leaf_second_opinion/contracts.py',
    'experiments/leaf_second_opinion/cuda_kit.py',
    'experiments/leaf_second_opinion/cuda_monitor.py',
    'experiments/leaf_second_opinion/evaluation.py',
    'experiments/leaf_second_opinion/features.py',
    'experiments/leaf_second_opinion/journal.py',
    'experiments/leaf_second_opinion/lifecycle.py',
    'experiments/leaf_second_opinion/native.py',
    'experiments/leaf_second_opinion/native_preflight.py',
    'experiments/leaf_second_opinion/qwen_native.py',
    'experiments/leaf_second_opinion/replay.py',
    'experiments/leaf_second_opinion/selector.py',
    'experiments/leaf_second_opinion/source_analysis.py',
    'experiments/leaf_second_opinion/source_campaign.py',
    'experiments/leaf_second_opinion/source_export.py',
    'experiments/leaf_second_opinion/specialist_assets.py',
    'experiments/leaf_second_opinion/specialists.py',
    'experiments/leaf_second_opinion/views.py',
    'src/leaflab/__init__.py',
    'src/leaflab/app/__init__.py',
    'src/leaflab/app/schema.py',
    'src/leaflab/assistant/__init__.py',
    'src/leaflab/assistant/records.py',
    'src/leaflab/assistant/understand.py',
    'src/leaflab/curation/__init__.py',
    'src/leaflab/curation/contracts.py',
    'src/leaflab/curation/records.py',
    'src/leaflab/curation/selection.py',
    'src/leaflab/evidence/__init__.py',
    'src/leaflab/evidence/persistence.py',
    'src/leaflab/evidence/robustness.py',
    'src/leaflab/evidence/robustness_store.py',
    'src/leaflab/inference/__init__.py',
    'src/leaflab/inference/contracts.py',
    'src/leaflab/inference/session.py',
    'src/leaflab/inspector/__init__.py',
    'src/leaflab/inspector/contracts.py',
    'src/leaflab/inspector/records.py',
    'src/leaflab/models/__init__.py',
    'src/leaflab/models/legacy.py',
    'src/leaflab/storage/__init__.py',
    'src/leaflab/storage/backup.py',
    'src/leaflab/storage/errors.py',
    'src/leaflab/storage/exports.py',
    'src/leaflab/storage/files.py',
    'src/leaflab/storage/images.py',
    'src/leaflab/storage/schema.py',
    'src/leaflab/storage/store.py',
    'src/leaflab/storage/validation.py',
    'src/leaflab/testbench/__init__.py',
    'src/leaflab/testbench/contracts.py',
    'src/leaflab/testbench/qwen.py',
    'src/leaflab/testbench/records.py',
    'src/leaflab/testbench/schema.py',
    'src/leaflab/testbench/transforms.py',
)
MAX_BYTES = 8*2**20
HEADROOM = 15*2**30


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _read(path, limit=2**20):
    path = Path(path).absolute()
    require(path.resolve() == path, 'linked input refused')
    before = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            'bounded regular single-link file required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        raw = stream.read(limit+1)
        after = os.fstat(stream.fileno())
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)
    require(len(raw) <= limit and signature(before) == signature(after)
            == signature(path.stat(follow_symlinks=False)), 'input changed during read')
    return raw


def available_bytes(path):
    return shutil.disk_usage(path).free


def _root(path):
    value = Path(path).absolute()
    require(value.resolve() == value and value.is_dir(), 'existing real directory required')
    return value


def _write(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def inactive_template(mapping):
    # Import metadata only; neither function may query devices or read assets.
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from experiments.leaf_second_opinion.source_campaign import CAMPAIGN_LIMITS, PURPOSE
    from experiments.leaf_second_opinion.contracts import historical_profile, canonical_bytes, sha
    return dict(active=False, approval=None,
        reason='Preparation only. A new human-authorized manifest and independently supplied approval digest are required.',
        example=dict(schema_version=1, purpose=PURPOSE, run_id=None,
            package_sha256s=mapping, admission_sha256=None,
            profile_sha256=sha(canonical_bytes(historical_profile())), output_root=None,
            host_id=None, gpu_uuid=None, pci_bus_id=None, limits=CAMPAIGN_LIMITS,
            repository_root=None, source_root=None, specialist_root=None, qwen_root=None))


def build_package(source_root, destination):
    source = _root(source_root)
    destination = Path(destination).absolute()
    require(destination.resolve() == destination and not destination.exists()
            and destination.parent.is_dir(), 'fresh exact destination required; no overwrite')
    require(len(set(ALLOWLIST)) == len(ALLOWLIST), 'duplicate package entry')
    payloads = {name: _read(source/name) for name in ALLOWLIST}
    total = sum(map(len, payloads.values()))
    require(total <= MAX_BYTES, 'code package ceiling')
    mapping = {name: digest(raw) for name, raw in payloads.items()}
    template = canonical(inactive_template(mapping))
    manifest = dict(schema_version=1, purpose='inactive_second_opinion_source_package',
        native_execution_authorized=False, file_count=len(mapping), code_bytes=total,
        code_sha256s=mapping, code_sizes={name: len(raw) for name, raw in payloads.items()},
        code_map_sha256=digest(canonical(mapping)), inactive_template_sha256=digest(template))
    receipt = canonical(manifest)
    incoming = total+len(template)+len(receipt)
    require(incoming <= MAX_BYTES and available_bytes(destination.parent)-incoming >= HEADROOM,
            'package ceiling or retained headroom')
    destination.mkdir(mode=0o700)
    for name, raw in payloads.items():
        path = destination/'code'/name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        require(available_bytes(destination)-len(raw) >= HEADROOM, 'retained headroom')
        _write(path, raw)
    _write(destination/'inactive-run.json', template)
    # Completion marker last; a failed partial package is never repaired/reused.
    _write(destination/'package.json', receipt)
    for directory in sorted((p for p in destination.rglob('*') if p.is_dir()), reverse=True):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try: os.fsync(fd)
        finally: os.close(fd)
    fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
    return verify_package(destination)


def verify_package(destination):
    destination = _root(destination)
    raw = _read(destination/'package.json', 65536)
    manifest = json.loads(raw)
    require(canonical(manifest) == raw and manifest.get('schema_version') == 1
            and manifest.get('purpose') == 'inactive_second_opinion_source_package'
            and manifest.get('native_execution_authorized') is False, 'inactive canonical package required')
    require(set(manifest['code_sha256s']) == set(ALLOWLIST)
            and set(manifest['code_sizes']) == set(ALLOWLIST)
            and manifest['file_count'] == len(ALLOWLIST), 'literal code closure differs')
    expected = {'code/'+name for name in ALLOWLIST} | {'package.json', 'inactive-run.json'}
    actual = set()
    for path in destination.rglob('*'):
        require(not path.is_symlink(), 'linked package entry')
        if path.is_file(): actual.add(path.relative_to(destination).as_posix())
        else: require(path.is_dir(), 'special package entry')
    require(actual == expected, 'unexpected/missing package member')
    total = 0
    for name in ALLOWLIST:
        data = _read(destination/'code'/name)
        total += len(data)
        require(digest(data) == manifest['code_sha256s'][name]
                and len(data) == manifest['code_sizes'][name], 'code member changed')
    require(total == manifest['code_bytes'] and total <= MAX_BYTES
            and digest(canonical(manifest['code_sha256s'])) == manifest['code_map_sha256'], 'package totals differ')
    template_raw = _read(destination/'inactive-run.json', 65536)
    template = json.loads(template_raw)
    require(digest(template_raw) == manifest['inactive_template_sha256']
            and canonical(template) == template_raw and template['active'] is False
            and template['approval'] is None and template['example']['run_id'] is None
            and template['example']['package_sha256s'] == manifest['code_sha256s'], 'inactive template changed')
    require(total+len(raw)+len(template_raw) <= MAX_BYTES, 'package aggregate ceiling')
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'verify'))
    parser.add_argument('--source-root')
    parser.add_argument('--destination', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'build':
            require(args.source_root is not None, 'source root required')
            result = build_package(args.source_root, args.destination)
        else:
            result = verify_package(args.destination)
    except (ValueError, OSError, KeyError, TypeError):
        print('Source package refused; existing files preserved.', file=sys.stderr)
        return 2
    print(canonical(result).decode(), end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
