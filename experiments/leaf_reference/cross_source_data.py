"""Source-only inputs and equal-source/class/group sampling for leaf learning."""
from collections import defaultdict
import random

from .data import LABELS, SOURCES


def admit_source(source_manifest, *, image_root=None, synthetic=False):
    """Reuse the original leaf authority, hashes, geometry and relocation rules."""
    from .investigator_inspection_diagnostic import _admit
    document, source_sha, records = _admit(source_manifest, synthetic, image_root)
    # The metadata loader canonicalizes order; the image loader preserves file
    # order. Join by identity, never assume their two index orders coincide.
    by_id = {record['item']['image_id']: record for record in records}
    ordered = [by_id[item['image_id']] for item in document['items']]
    if any(record['item'] != item for record, item in zip(ordered, document['items'])):
        raise ValueError('source metadata/image record mismatch')
    return document, source_sha, ordered


def balanced_batches(items, *, seed, steps):
    """Two groups per source/class cell, then one uniform image in each group.

    Indices refer to the caller's fitting-only rows. The local generator avoids
    altering model initialization. All arms receive the same seed and rows.
    """
    if (type(seed) is not int or not 0 <= seed < 2**32
            or type(steps) is not int or not 1 <= steps <= 100000):
        raise ValueError('valid integer seed and bounded positive steps required')
    cells = defaultdict(lambda: defaultdict(list))
    seen = set(); signatures = {}
    for i, row in enumerate(items):
        source, label = row.get('dataset_id'), row.get('label_id')
        identity, group = row.get('image_id'), row.get('group_id')
        if (source not in SOURCES or label not in LABELS or row.get('split') != 'train'
                or type(identity) is not str or not identity or identity in seen
                or type(group) is not str or not group or row.get('eligibility') != 'leaf'):
            raise ValueError('unique source-training leaf rows with known classes required')
        if group in signatures and signatures[group] != (source, label):
            raise ValueError('one group cannot cross sources or classes')
        seen.add(identity); signatures[group] = (source, label)
        cells[source, label][group].append(i)
    if (set(cells) != {(s, c) for s in SOURCES for c in LABELS}
            or any(len(groups) < 2 for groups in cells.values())):
        raise ValueError('at least two fitting groups in each of six source/class cells required')
    rng = random.Random(seed)
    result = []
    for _ in range(steps):
        batch = []
        for cell in sorted(cells):
            groups = cells[cell]
            for group in rng.sample(sorted(groups), 2):
                choices = sorted(groups[group], key=lambda i: items[i]['image_id'])
                batch.append(rng.choice(choices))
        rng.shuffle(batch)
        result.append(batch)
    return result


def image_views(path, *, image_size=224):
    """Ten ImageNet-normalized views from the original oriented pixels."""
    import torch
    from PIL import Image
    from .investigator import prepare_canvas, prepare_region
    if type(image_size) is not int or not 64 <= image_size <= 512:
        raise ValueError('integer image_size between64 and512 required')
    with Image.open(path) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError('image exceeds40-million-pixel decoding bound')
        image.load()
        views = torch.stack([prepare_canvas(image, size=image_size)] + [
            prepare_region(image, i, size=image_size) for i in range(9)])
    mean = torch.tensor([.485, .456, .406])[None, :, None, None]
    std = torch.tensor([.229, .224, .225])[None, :, None, None]
    return (views - mean) / std
