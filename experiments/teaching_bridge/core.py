"""Frozen View-matched/Relative controls and losses; no asset-loading side effects."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import PurePosixPath
import random
import re

METHODS = ('bridge:VM', 'bridge:REL')
SEEDS = (17, 29, 43)
TASK = 'flowers102_teaching_bridge_v1'
INITIAL_SHA256 = {
    17: '1af87eb8d4dcda639c2a4e78c952585c7589b38219bede8ce86331dd010434c8',
    29: '1b37fbe983498b01f31f88820a43bb55e4b2a22ce67973db0599f39fb185ed13',
    43: '95bb0cb07a132f9b4a7ed6c7e4b4e92b440044601726811759dc0024e0b0b7ed',
}


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


@dataclass(frozen=True)
class Config:
    epochs: int = 60
    batch: int = 12
    train_count: int = 1020
    warm_epochs: int = 5

    def __post_init__(self):
        if (self.epochs, self.batch, self.train_count, self.warm_epochs) != (60, 12, 1020, 5):
            raise ValueError('frozen bridge schedule required')
        if any(type(v) is not int for v in vars(self).values()):
            raise ValueError('exact integer schedule required')

    @property
    def steps(self):
        return self.epochs * self.train_count // self.batch

    @property
    def warm_steps(self):
        return self.warm_epochs * self.train_count // self.batch

    @property
    def curve_epochs(self):
        return tuple(range(0, self.epochs + 1, 5))

    def lr_factor(self, completed):
        if type(completed) is not int or completed < 0:
            raise ValueError('nonnegative completed update required')
        update = completed + 1
        if update <= self.warm_steps:
            return update / self.warm_steps
        p = min(1., (update - self.warm_steps) / (self.steps - self.warm_steps))
        return .01 + .99 * (1 + math.cos(math.pi * p)) / 2


def queue():
    return tuple((method, seed) for seed in SEEDS for method in METHODS)


def run_id(method, seed):
    if method not in METHODS or type(seed) is not int or seed not in SEEDS:
        raise ValueError('only six sealed bridge identities are admitted')
    return f'bridge-{"vm" if method == METHODS[0] else "rel"}-{seed}'


def validate_population(rows, generated=False):
    if type(generated) is not bool or type(rows) is not list or not rows:
        raise ValueError('explicit populated record list required')
    ids, paths, counts = set(), set(), Counter()
    for row in rows:
        if type(row) is not dict:
            raise ValueError('population dict required')
        i, path = row.get('image_id'), row.get('path')
        if (type(i) is not str or not i or i in ids or type(path) is not str or not path
                or '\\' in path or PurePosixPath(path).is_absolute()
                or '..' in PurePosixPath(path).parts or path in paths
                or str(PurePosixPath(path)) != path
                or type(row.get('group_id')) is not str or not row['group_id']
                or row.get('split') not in ('train', 'validation')
                or type(row.get('label')) is not int or not 0 <= row['label'] < 102
                or type(row.get('bytes')) is not int or row['bytes'] <= 0
                or type(row.get('sha256')) is not str
                or re.fullmatch('[0-9a-f]{64}', row['sha256']) is None):
            raise ValueError('invalid/duplicate/forbidden population record')
        ids.add(i); paths.add(path); counts[row['split'], row['label']] += 1
    if not all(any(s == split for s, _ in counts) for split in ('train', 'validation')):
        raise ValueError('both original population roles required')
    if not generated and (len(rows) != 2040 or
                          any(counts[s, c] != 10 for s in ('train', 'validation') for c in range(102))):
        raise ValueError('exact balanced 1020 train/1020 validation population required')
    return rows


def _key(*parts):
    raw = json.dumps(parts, separators=(',', ':'), ensure_ascii=True).encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], 'big')


def epoch_order(rows, seed, epoch):
    result = sorted(rows, key=lambda r: r['image_id'])
    random.Random(_key('order', seed, epoch)).shuffle(result)
    return result


def flipped(seed, epoch, image_id):
    return random.Random(_key('flip', seed, epoch, image_id)).random() < .5


def objective(outputs, labels, global_logits, view_logits, method):
    """Original G/V/R, without the unrelated twenty-epoch D permutation.

    Tensor imports are lazy. Generated CPU tensors may test arithmetic, but
    real assets/learners are admitted only by the Linux/CUDA native boundary.
    """
    if method not in METHODS:
        raise ValueError('unknown bridge objective')
    import torch
    import torch.nn.functional as F
    a, b, regions = (outputs[k] for k in ('overview_logits', 'detail_logits', 'region_logits'))
    if (a.ndim != 2 or a.shape[1] != 102 or b.shape != a.shape
            or regions.shape != (len(a), 9, 102) or labels.shape != (len(a),)
            or labels.dtype != torch.int64 or not ((labels >= 0) & (labels < 102)).all()
            or global_logits.shape != a.shape or view_logits.shape != (len(a), 10, 102)
            or not len(a)):
        raise ValueError('exact class/batch/ten-view shapes required')
    tensors = (a, b, regions, global_logits, view_logits)
    if any(not x.is_floating_point() or not torch.isfinite(x).all() for x in tensors):
        raise ValueError('finite floating logits required')
    supervised = .5 * (F.cross_entropy(a, labels) + F.cross_entropy(b, labels))
    logp = torch.logaddexp(a.log_softmax(-1), b.log_softmax(-1)) - math.log(2.)
    g = global_logits.detach().to(logp)
    kd = F.kl_div((logp / 4).log_softmax(-1), (g / 4).log_softmax(-1),
                  reduction='batchmean', log_target=True) * 16
    s = torch.cat((a[:, None], regions), 1)
    t = view_logits.detach().to(s)
    view = F.kl_div((s / 4).log_softmax(-1), (t / 4).log_softmax(-1),
                    reduction='sum', log_target=True) * 16 / (len(a) * 10)
    relative = supervised.new_zeros(())
    if method == 'bridge:REL':
        relative = F.kl_div(((s[:, 1:] - s[:, :1]) / 4).log_softmax(-1),
                            ((t[:, 1:] - t[:, :1]) / 4).log_softmax(-1),
                            reduction='sum', log_target=True) * 16 / (len(a) * 9)
    total = .75 * supervised + .25 * kd + .25 * view + .10 * relative
    values = dict(total=total, supervised=supervised, kd=kd, view=view, relative=relative)
    if not all(torch.isfinite(x).all() for x in values.values()):
        raise ValueError('nonfinite bridge loss')
    return values
