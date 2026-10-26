"""Metadata-only joins. Published validation masks never enter a fit manifest."""
from pathlib import PurePosixPath
import re

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
SCHEMA = 'leaflab_automatic_evidence_v1'


def asset(path, digest, root):
    if (type(path) is not str or not path or '\\' in path
            or PurePosixPath(path).is_absolute() or '..' in PurePosixPath(path).parts
            or str(PurePosixPath(path)) != path
            or not re.fullmatch('[a-f0-9]{64}', str(digest))):
        raise ValueError('invalid relative asset or SHA256')
    return dict(path=path, sha256=digest, root=root)


def build_manifest(source, native):
    lookup = {}
    for row in native['records']:
        key = (row['dataset_id'], row['image_id'])
        if key in lookup:
            raise ValueError('duplicate native identity')
        lookup[key] = row
    result = []; seen = set(); groups = {}; hashes = {}
    for row in source['items']:
        if row.get('eligibility') != 'leaf':
            continue
        key = (row['dataset_id'], row['image_id'])
        split = row['split']
        if key in seen or split not in ('train', 'validation') or row['label_id'] not in LABELS:
            raise ValueError('duplicate identity, unsupported split or label')
        seen.add(key)
        group = (row['dataset_id'], row['group_id'])
        if groups.setdefault(group, split) != split:
            raise ValueError('group crosses split')
        prepared = asset(row['image_path'], row['image_sha256'], 'source')
        image = prepared; mask = None; provenance = {}
        role = 'fit' if split == 'train' else 'calibration'
        if row['dataset_id'] == 'plantseg':
            original = lookup.get(key)
            if original is None or any(original[k] != row[k] for k in ('split', 'label_id')):
                raise ValueError('native split/label identity mismatch')
            image = asset(original['image_path'], original['image_sha256'], 'native')
            if split == 'train':
                if not original.get('mask_path') or not original.get('mask_sha256'):
                    raise ValueError('training annotation missing')
                mask = asset(original['mask_path'], original['mask_sha256'], 'native')
            else:
                role = 'audit'
            provenance = {k: original.get(k) for k in ('source_revision', 'release_license',
                'source_archive_sha256', 'physical_leaf_identity_known', 'local_use_cleared')}
        for digest in {image['sha256'], prepared['sha256']}:
            if hashes.setdefault(digest, split) != split:
                raise ValueError('identical image crosses split')
        result.append(dict(image_id=row['image_id'], dataset_id=row['dataset_id'],
            group_id=row['group_id'], label_id=row['label_id'], split=split, role=role,
            image=image, mask=mask, prepared_image=prepared, provenance=provenance))
    if not result:
        raise ValueError('no admitted leaves')
    return dict(schema=SCHEMA, kind='generated' if source.get('synthetic') is True else 'real',
                items=result)


def fit_rows(manifest, *, masked=False):
    if manifest.get('schema') != SCHEMA:
        raise ValueError('unknown manifest')
    rows = []
    for row in manifest['items']:
        if row['role'] == 'fit':
            if row['split'] != 'train':
                raise ValueError('non-training fit row')
            if not masked or row['mask'] is not None:
                rows.append(row)
        elif row.get('mask') is not None:
            raise ValueError('non-training masks forbidden')
    return rows
