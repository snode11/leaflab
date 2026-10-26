"""Fit-only 32+32+8 features. No teacher, image decoder or label-derived feature."""
from dataclasses import dataclass
import math
import numpy as np

from .contracts import ReliabilityError, bind_output, validate_profile_roles


FEATURE_CONVENTION = 'original-uniform-frame-pca32x2-scalars8-v1'
FEATURE_ORDER = tuple(f'global_pca_{i}' for i in range(32)) + tuple(
    f'region_pca_{i}' for i in range(32)) + (
        'right_cdf', 'signed_margin', 'absolute_margin', 'heatmap_mean',
        'heatmap_std_ddof0', 'heatmap_max', 'heatmap_p90_linear', 'heatmap_top5_ceil_mean')
CONVENTIONS = {
    'version': FEATURE_CONVENTION, 'order': list(FEATURE_ORDER),
    'pooling': 'mean-uniform-cell-centres-in-target-half-open-box',
    'frame': 'synthetic-uniform-rgb-not-native-inverse-crop',
    'quantiles': 'linear', 'constant_scale': 1,
    'reference': 'one-normal-image-per-known-group-right-inclusive-cdf-ceil99-strict-above',
    'pca': 'fit-only-full-svd-no-whitening-largest-entry-positive',
}


def pool_descriptors(descriptor_map, rectangle, width, height):
    """Generated uniform frame only; native inverse preprocessing is NOT implemented."""
    d = np.asarray(descriptor_map, dtype=np.float64)
    if d.ndim != 3 or min(d.shape) < 1 or not np.isfinite(d).all():
        raise ReliabilityError('invalid aligned descriptor map')
    if type(width) is not int or type(height) is not int or min(width, height) < 1:
        raise ReliabilityError('invalid uniform frame')
    if len(rectangle) != 4 or any(type(c) is not int for c in rectangle):
        raise ReliabilityError('invalid pooling box')
    x0, y0, x1, y1 = rectangle
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ReliabilityError('pooling box outside frame')
    xs = (np.arange(d.shape[1]) + .5) * width / d.shape[1]
    ys = (np.arange(d.shape[0]) + .5) * height / d.shape[0]
    mask = (ys[:, None] >= y0) & (ys[:, None] < y1) & (xs >= x0) & (xs < x1)
    if not mask.any():
        raise ReliabilityError('empty target-region pool')
    return tuple(d.mean(axis=(0, 1))), tuple(d[mask].mean(axis=0))


def scalar_features(output, profile):
    bind_output(output, profile)
    normal = np.asarray(profile.normal_scores, dtype=np.float64)
    margin = (output.raw_score - profile.threshold) / max(float(np.quantile(normal, .75)
                                                              - np.quantile(normal, .25)), 1e-6)
    h = np.asarray(output.heatmap, dtype=np.float64).ravel()
    top_count = max(1, math.ceil(.05 * len(h)))
    return np.array((np.mean(normal <= output.raw_score), margin, abs(margin), h.mean(),
                     h.std(), h.max(), np.quantile(h, .9), np.sort(h)[-top_count:].mean()))


def _pca(values):
    if values.ndim != 2 or values.shape[0] < 33 or values.shape[1] < 32:
        raise ReliabilityError('32D PCA needs at least 33 fitting rows and 32 descriptor dimensions')
    mean = values.mean(axis=0)
    _, _, components = np.linalg.svd(values - mean, full_matrices=False)
    components = components[:32].copy()
    for row in components:
        if row[np.argmax(np.abs(row))] < 0:
            row *= -1
    return mean, components


@dataclass(frozen=True)
class FeatureTransform:
    global_mean: np.ndarray
    global_components: np.ndarray
    region_mean: np.ndarray
    region_components: np.ndarray
    input_mean: np.ndarray
    input_scale: np.ndarray
    fit_ids: tuple[str, ...]

    def __post_init__(self):
        for name in ('global_mean', 'global_components', 'region_mean', 'region_components',
                     'input_mean', 'input_scale'):
            a = np.array(getattr(self, name), dtype=np.float64, copy=True)
            if not np.isfinite(a).all():
                raise ReliabilityError('nonfinite fitted transform')
            a.setflags(write=False)
            object.__setattr__(self, name, a)
        for mean, components in ((self.global_mean, self.global_components),
                                 (self.region_mean, self.region_components)):
            if mean.ndim != 1 or mean.size < 32 or components.shape != (32, mean.size):
                raise ReliabilityError('invalid PCA dimensions')
        if self.input_mean.shape != (72,) or self.input_scale.shape != (72,) or (self.input_scale <= 0).any():
            raise ReliabilityError('invalid input scaler')
        if len(self.fit_ids) < 33 or len(set(self.fit_ids)) != len(self.fit_ids):
            raise ReliabilityError('invalid fitting identity')

    @classmethod
    def fit(cls, records, outputs, profiles):
        records, outputs = tuple(records), tuple(outputs)
        validate_profile_roles(records, profiles)
        if len(records) != len(outputs) or any(r.role != 'fit' for r in records):
            raise ReliabilityError('transforms may fit on fitting records only')
        for r, o in zip(records, outputs):
            if (r.sample_id, r.group_id) != (o.sample_id, o.group_id):
                raise ReliabilityError('record/output identity mismatch')
            if o.profile_id not in profiles or profiles[o.profile_id].category != r.category:
                raise ReliabilityError('record/profile category mismatch')
            bind_output(o, profiles[o.profile_id])
        try:
            g = np.array([o.global_descriptor for o in outputs], dtype=np.float64)
            r = np.array([o.region_descriptor for o in outputs], dtype=np.float64)
        except ValueError:
            raise ReliabilityError('descriptor dimensions differ') from None
        gm, gc = _pca(g)
        rm, rc = _pca(r)
        initial = cls(gm, gc, rm, rc, np.zeros(72), np.ones(72), tuple(o.sample_id for o in outputs))
        x = initial.transform(outputs, profiles)
        scales = np.where(np.ptp(x, axis=0) == 0, 1., np.maximum(x.std(axis=0), 1e-6))
        return cls(gm, gc, rm, rc, x.mean(axis=0), scales, initial.fit_ids)

    def transform(self, outputs, profiles):
        rows = []
        for o in outputs:
            if o.profile_id not in profiles:
                raise ReliabilityError('profile unavailable')
            if len(o.global_descriptor) != len(self.global_mean) or len(o.region_descriptor) != len(self.region_mean):
                raise ReliabilityError('descriptor dimension mismatch')
            x = np.concatenate(((np.asarray(o.global_descriptor) - self.global_mean) @ self.global_components.T,
                                (np.asarray(o.region_descriptor) - self.region_mean) @ self.region_components.T,
                                scalar_features(o, profiles[o.profile_id])))
            row = (x - self.input_mean) / self.input_scale
            if not np.isfinite(row).all():
                raise ReliabilityError('feature overflow')
            rows.append(row)
        return np.array(rows).reshape((-1, 72))

    def to_dict(self):
        return {name: getattr(self, name).tolist() if name != 'fit_ids' else list(self.fit_ids)
                for name in self.__dataclass_fields__}

    @classmethod
    def from_dict(cls, value):
        if type(value) is not dict or set(value) != set(cls.__dataclass_fields__):
            raise ReliabilityError('invalid fitted-transform fields')
        return cls(**{k: tuple(v) if k == 'fit_ids' else np.asarray(v) for k, v in value.items()})
