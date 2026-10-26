"""Recorded synthetic slots only. No Qwen, text-generation or network adapter."""
from dataclasses import dataclass
import numpy as np

from leaflab.reliability.contracts import ReliabilityError, finite, validate_roles

VIEWS = ('original', 'crop', 'target', 'control')
TARGET_VERSION = 'qo-qc_minus_qo-qo_minus_qt-qb_minus_qt-v1'


@dataclass(frozen=True)
class TeacherSlot:
    view: str
    status: str
    score: float | None = None

    def __post_init__(self):
        if self.view not in VIEWS or self.status not in ('valid', 'failed', 'unavailable'):
            raise ReliabilityError('invalid teacher slot')
        if self.status == 'valid':
            finite(self.score)
            if not 0 <= self.score <= 1:
                raise ReliabilityError('teacher score outside normalized range')
        elif self.score is not None:
            raise ReliabilityError('failed teacher slot cannot contain a success score')


@dataclass(frozen=True)
class TargetVector:
    values: tuple[float | None, ...]

    def __post_init__(self):
        if type(self.values) is not tuple or len(self.values) != 4:
            raise ReliabilityError('invalid teacher vector')
        for value in self.values:
            if value is not None:
                finite(value)
                if not -1 <= value <= 1:
                    raise ReliabilityError('teacher vector outside range')

    @property
    def valid(self):
        return tuple(v is not None for v in self.values)


def teacher_targets(slots):
    slots = tuple(slots)
    if len(slots) != 4 or any(type(s) is not TeacherSlot for s in slots) or set(s.view for s in slots) != set(VIEWS):
        raise ReliabilityError('exactly one recorded slot per view required')
    q = {s.view: s.score if s.status == 'valid' else None for s in slots}

    def delta(first, second):
        return None if q[first] is None or q[second] is None else q[first] - q[second]

    return TargetVector((q['original'], delta('crop', 'original'),
                         delta('original', 'target'), delta('control', 'target')))


@dataclass(frozen=True)
class TargetScaler:
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    available: tuple[bool, ...]
    fit_ids: tuple[str, ...]

    @classmethod
    def fit(cls, records, vectors):
        records, vectors = tuple(records), tuple(vectors)
        validate_roles(records)
        if len(records) != len(vectors) or any(r.role != 'fit' for r in records):
            raise ReliabilityError('auxiliary statistics must use fitting records only')
        means, scales, available = [], [], []
        for i in range(4):
            values = np.array([v.values[i] for v in vectors if v.valid[i]], dtype=float)
            available.append(bool(len(values)))
            means.append(float(values.mean()) if len(values) else 0.)
            scales.append(1. if len(values) == 0 or np.ptp(values) == 0 else max(float(values.std()), 1e-6))
        return cls(tuple(means), tuple(scales), tuple(available), tuple(r.sample_id for r in records))

    def transform(self, vectors):
        vectors = tuple(vectors)
        values = np.zeros((len(vectors), 4), dtype=np.float32)
        valid = np.zeros_like(values, dtype=bool)
        for row, vector in enumerate(vectors):
            for i, value in enumerate(vector.values):
                if value is not None and self.available[i]:
                    values[row, i] = (value - self.mean[i]) / self.scale[i]
                    valid[row, i] = True
        # Zeros are numerical placeholders behind False masks, never valid targets.
        if not np.isfinite(values).all():
            raise ReliabilityError('auxiliary standardization overflow')
        return values, valid

    def to_dict(self):
        return {k: list(getattr(self, k)) for k in self.__dataclass_fields__}
