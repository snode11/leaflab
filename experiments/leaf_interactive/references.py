"""Illustrative source-training retrieval; never modifies classifier scores.

The caller supplies the admitted training manifest records and embeddings from
the fixed encoder recipe. This module does not discover datasets or fit a bank.
"""

from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat

from .adapter import LABELS


def _document(path, expected_sha256):
    """Read a bounded real metadata file and authenticate the opened bytes."""
    path = Path(path).absolute()
    if path.resolve() != path or not re.fullmatch('[0-9a-f]{64}', expected_sha256):
        raise ValueError('Real metadata path and expected digest required.')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= 32 * 1024 * 1024:
            raise ValueError('Reference metadata is not a bounded regular file.')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(32 * 1024 * 1024 + 1)
        after = os.fstat(fd)
        named = path.stat(follow_symlinks=False)
        if (before != after or (named.st_dev, named.st_ino) != (before.st_dev, before.st_ino)
                or hashlib.sha256(raw).hexdigest() != expected_sha256):
            raise ValueError('Reference metadata integrity failure.')
    finally:
        os.close(fd)
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate reference metadata key.')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def load_reference_bank(source_manifest, index_path, *, source_sha256, index_sha256,
                        encoder_identity, preprocess_identity):
    """Join a frozen embedding index to the admitted 580-image training source.

    Expected hashes come from the launcher's admitted source/index receipts, not
    from untrusted fields inside these files. No images or model are opened.
    """
    manifest = _document(source_manifest, source_sha256)
    index = _document(index_path, index_sha256)
    if (type(manifest) is not dict or manifest.get('schema_version') != 1
            or manifest.get('synthetic') is not False or manifest.get('labels') != list(LABELS)
            or type(manifest.get('items')) is not list):
        raise ValueError('Admitted real source manifest required.')
    expected = dict(schema_version=1, source_manifest_sha256=source_sha256,
                    encoder_identity=encoder_identity, preprocess_identity=preprocess_identity,
                    embedding_recipe='normalized-cls-and-mean-patch-v1')
    if (type(index) is not dict or set(index) != set(expected) | {'embeddings'}
            or any(index.get(k) != v for k, v in expected.items())
            or type(index['embeddings']) is not dict):
        raise ValueError('Reference index source/encoder/recipe differs.')
    seen, rows = set(), []
    for row in manifest['items']:
        if type(row) is not dict or row.get('image_id') in seen:
            raise ValueError('Invalid source membership.')
        seen.add(row.get('image_id'))
        if row.get('split') != 'train':
            continue
        if row.get('eligibility') != 'leaf':
            raise ValueError('Unadmitted source image.')
        rows.append(dict(image_id=row.get('image_id'), group_id=row.get('group_id'),
            label=row.get('label_id'), source=row.get('dataset_id'), split='train',
            content_sha256=row.get('image_sha256')))
    if len(rows) != 580 or {r['label'] for r in rows} != set(LABELS):
        raise ValueError('Exact admitted training population required.')
    return ReferenceBank(rows, index['embeddings'], identity=dict(expected, index_sha256=index_sha256))


def _unit(values):
    if type(values) not in (list, tuple) or len(values) != 768:
        raise ValueError('Reference embedding must have 768 finite values.')
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in values):
        raise ValueError('Reference embedding is invalid.')
    norm = math.sqrt(sum(x * x for x in values))
    if not math.isfinite(norm) or norm < 1e-6:
        raise ValueError('Reference embedding is invalid.')
    return tuple(x / norm for x in values)


class ReferenceBank:
    def __init__(self, training_records, embeddings, *, identity):
        if type(identity) is not dict or not identity:
            raise ValueError('Reference identity required.')
        rows = []
        seen = set()
        for record in training_records:
            fields = ('image_id', 'group_id', 'label', 'source', 'split', 'content_sha256')
            if any(type(record.get(k)) is not str or not record[k] for k in fields):
                raise ValueError('Invalid reference record.')
            if (record['split'] != 'train' or record['source'] not in ('plantvillage', 'plantseg')
                    or record['label'] not in LABELS or record['image_id'] in seen
                    or not re.fullmatch('[0-9a-f]{64}', record['content_sha256'])):
                raise ValueError('Reference bank must contain unique source-training records.')
            seen.add(record['image_id'])
            if record['image_id'] not in embeddings:
                raise ValueError('Reference embedding is missing.')
            rows.append(({key: record[key] for key in fields}, _unit(embeddings[record['image_id']])))
        if not rows or set(embeddings) != seen:
            raise ValueError('Reference membership differs from training records.')
        self._rows = tuple(sorted(rows, key=lambda row: row[0]['image_id']))
        self._identity = deepcopy(identity)
        payload = {'identity': identity, 'rows': self._rows}
        self.digest = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()

    @property
    def identity(self):
        return deepcopy(self._identity)

    def query(self, features, predicted_label, *, query_group=None, query_sha256=None):
        if predicted_label not in LABELS:
            raise ValueError('Unknown predicted label.')
        vector = _unit(features)
        excluded_groups = {query_group}
        excluded_groups.update(record['group_id'] for record, _ in self._rows
                               if record['content_sha256'] == query_sha256)
        ranked = []
        for record, embedding in self._rows:
            if record['group_id'] in excluded_groups or record['content_sha256'] == query_sha256:
                continue
            score = sum(a * b for a, b in zip(vector, embedding))
            ranked.append((score, record))
        ranked.sort(key=lambda row: (-row[0], row[1]['image_id']))
        cards, used_groups = [], set()
        for label in (predicted_label,) + tuple(x for x in LABELS if x != predicted_label):
            remaining = 2 if label == predicted_label else 1
            for score, record in ranked:
                if record['label'] != label or record['group_id'] in used_groups:
                    continue
                cards.append(dict(record, similarity=score, bank_sha256=self.digest))
                used_groups.add(record['group_id'])
                remaining -= 1
                if remaining == 0:
                    break
        return deepcopy(cards)
