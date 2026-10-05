"""Fixed pre-call features. No image, model or optional ML imports."""
from dataclasses import dataclass
import math

FEATURE_SETS = ('S', 'S+D+A', 'S+T', 'S+D+A+T')
VIEWS = ('original', 'encoding_control', 'darker', 'brighter', 'mild_blur')


def feature_names(feature_set):
    if feature_set not in FEATURE_SETS:
        raise ValueError('unknown feature set')
    names = ['compact_max', 'compact_margin', 'compact_entropy']
    if 'D+A' in feature_set:
        names += ['dino_max', 'dino_margin', 'dino_entropy', 'disagreement']
    if 'T' in feature_set:
        for model in ('compact', 'dino'):
            names.append(model + '_encoding_tv')
            for view in VIEWS[2:]:
                names += [model + '_' + view + '_tv', model + '_' + view + '_flip']
    return tuple(names)


def binary_columns(feature_set):
    return tuple(i for i, n in enumerate(feature_names(feature_set))
                 if n == 'disagreement' or n.endswith('_flip'))


def argmax(values):
    return max(range(len(values)), key=values.__getitem__)


def tv(left, right):
    return sum(abs(a-b) for a, b in zip(left, right, strict=True)) / 2


def _summary(p):
    order = sorted(p, reverse=True)
    return (order[0], order[0]-order[1], -sum(x*math.log(x) for x in p if x))


def feature_vector(compact, dino, feature_set):
    feature_names(feature_set)
    for model, views, tolerance in (('compact', compact, 1e-5), ('dino', dino, 1e-6)):
        if len(views) != 5:
            raise ValueError('all five views required')
        for p in views:
            if (len(p) != 3 or any(type(x) not in (int, float) or not math.isfinite(x)
                                  or not 0 <= x <= 1 for x in p)
                    or abs(sum(p)-1) > tolerance):
                raise ValueError(model + ' invalid probabilities')
    result = list(_summary(compact[0]))
    if 'D+A' in feature_set:
        result += list(_summary(dino[0])) + [int(argmax(compact[0]) != argmax(dino[0]))]
    if 'T' in feature_set:
        for views in (compact, dino):
            result.append(tv(views[0], views[1]))
            for view in views[2:]:
                result += [tv(view, views[1]), int(argmax(view) != argmax(views[1]))]
    return tuple(result)


def learning_targets(truth, specialist, qwen, status):
    if status not in ('valid', 'invalid', 'failed'):
        raise ValueError('unknown/incomplete Qwen cannot be a fallback')
    s = int(specialist == truth)
    v = int(qwen == truth) if status == 'valid' else s
    return ((1-s)*v, s*(1-v), 1-s)


@dataclass(frozen=True)
class FeatureRow:
    image_id: str
    fold: int
    source: str
    group_id: str
    truth: str
    specialist: str
    qwen: str | None
    status: str
    vectors: tuple
    targets: tuple

    def vector(self, feature_set):
        return self.vectors[FEATURE_SETS.index(feature_set)]


def build_feature_rows(data):
    records = {(r.key.image_id,r.key.model,r.key.view):r for r in data.production}
    result = []
    for item in data.admission.source_items:
        compact = tuple(records[item.image_id,'compact',v].probabilities for v in VIEWS)
        dino = tuple(records[item.image_id,'dino',v].probabilities for v in VIEWS)
        specialist = records[item.image_id,'compact','original'].predicted_label
        qwen = records[item.image_id,'qwen','original']
        result.append(FeatureRow(item.image_id,item.fold,item.dataset_id,item.group_id,item.label_id,
            specialist,qwen.predicted_label,qwen.status,
            tuple(feature_vector(compact,dino,s) for s in FEATURE_SETS),
            learning_targets(item.label_id,specialist,qwen.predicted_label,qwen.status)))
    return tuple(result)
