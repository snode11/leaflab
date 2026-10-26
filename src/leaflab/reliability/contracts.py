"""Cheap original-image contracts. Known groups are not proven physical independence."""
from dataclasses import dataclass
import math


class ReliabilityError(ValueError):
    """A malformed or incompatible experimental contract."""


DEVELOPMENT = frozenset(('pcb1', 'pcb2', 'candle', 'capsules', 'cashew', 'chewinggum'))
HELD = frozenset(('pcb3', 'pcb4', 'fryum', 'macaroni1', 'macaroni2', 'pipe_fryum'))
ROLES = frozenset(('bank', 'score_reference', 'fit', 'tune', 'policy_cal', 'evaluation'))


def identifier(value):
    if type(value) is not str or not value or not value.isascii() or any(ord(c) < 33 for c in value):
        raise ReliabilityError('invalid identifier')


def finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ReliabilityError('nonfinite numerical value')


@dataclass(frozen=True)
class DataRecord:
    sample_id: str
    group_id: str
    category: str
    role: str
    label: int
    related_groups: tuple[str, ...] = ()

    def __post_init__(self):
        for value in (self.sample_id, self.group_id, self.category):
            identifier(value)
        if self.role not in ROLES or type(self.label) is not int or self.label not in (0, 1):
            raise ReliabilityError('invalid data role or binary label')
        if type(self.related_groups) is not tuple:
            raise ReliabilityError('related groups must be immutable')
        for group in self.related_groups:
            identifier(group)


def _components(records):
    parent = {}

    def root(group):
        parent.setdefault(group, group)
        while parent[group] != group:
            group = parent[group]
        return group

    for row in records:
        root(row.group_id)
        for related in row.related_groups:
            parent[root(related)] = root(row.group_id)
    return {group: root(group) for group in parent}


def validate_roles(records):
    records = tuple(records)
    if not records or any(type(r) is not DataRecord for r in records):
        raise ReliabilityError('missing typed data records')
    if len({r.sample_id for r in records}) != len(records):
        raise ReliabilityError('duplicate sample identity')
    components = _components(records)
    seen = {}
    for row in records:
        if row.category not in DEVELOPMENT | HELD:
            raise ReliabilityError('unknown category')
        if row.role in ('fit', 'tune', 'policy_cal') and row.category not in DEVELOPMENT:
            raise ReliabilityError('held category entered development')
        if row.role == 'evaluation' and row.category not in HELD:
            raise ReliabilityError('development category entered locked evaluation')
        if row.role in ('bank', 'score_reference') and row.label != 0:
            raise ReliabilityError('reference must be normal')
        binding = (row.role, row.category)
        component = components[row.group_id]
        if seen.setdefault(component, binding) != binding:
            raise ReliabilityError('known group crosses data roles or categories')


def eligible_references(query, records):
    """Defensively exclude query/known-related groups even before role admission."""
    records = tuple(records)
    components = _components(records + (query,))
    return tuple(r for r in records if r.role == 'bank' and r.label == 0
                 and r.category == query.category and r.sample_id != query.sample_id
                 and components[r.group_id] != components[query.group_id])


def validate_profile_roles(records, profiles):
    """Join reference groups into admission, including latent transitive links."""
    reference_rows = []
    for p in profiles.values():
        for role, groups in (('bank', p.bank_groups), ('score_reference', p.score_groups)):
            reference_rows.extend(DataRecord(f'__reference__:{p.profile_id}:{role}:{i}',
                                             group, p.category, role, 0)
                                  for i, group in enumerate(groups))
    validate_roles(tuple(records) + tuple(reference_rows))


@dataclass(frozen=True)
class ReferenceProfile:
    profile_id: str
    category: str
    bank_id: str
    specialist_id: str
    bank_groups: tuple[str, ...]
    score_groups: tuple[str, ...]
    normal_scores: tuple[float, ...]

    def __post_init__(self):
        for value in (self.profile_id, self.category, self.bank_id, self.specialist_id):
            identifier(value)
        if self.category not in DEVELOPMENT | HELD:
            raise ReliabilityError('unknown profile category')
        if any(type(v) is not tuple for v in (self.bank_groups, self.score_groups, self.normal_scores)):
            raise ReliabilityError('reference records must be immutable')
        if not self.bank_groups or len(set(self.bank_groups)) != len(self.bank_groups):
            raise ReliabilityError('invalid bank groups')
        if len(self.score_groups) < 100 or len(set(self.score_groups)) != len(self.score_groups):
            raise ReliabilityError('insufficient distinct score-reference groups')
        if len(self.score_groups) != len(self.normal_scores) or set(self.bank_groups) & set(self.score_groups):
            raise ReliabilityError('reference identity overlap or count mismatch')
        for group in self.bank_groups + self.score_groups:
            identifier(group)
        for score in self.normal_scores:
            finite(score)

    @property
    def threshold(self):
        return sorted(self.normal_scores)[math.ceil(.99 * len(self.normal_scores)) - 1]

    def decision(self, score):
        finite(score)
        return int(score > self.threshold)


@dataclass(frozen=True)
class SpecialistOutput:
    sample_id: str
    group_id: str
    profile_id: str
    bank_id: str
    specialist_id: str
    raw_score: float
    global_descriptor: tuple[float, ...]
    region_descriptor: tuple[float, ...]
    heatmap: tuple[tuple[float, ...], ...]
    decision: int

    def __post_init__(self):
        for value in (self.sample_id, self.group_id, self.profile_id, self.bank_id, self.specialist_id):
            identifier(value)
        finite(self.raw_score)
        if type(self.decision) is not int or self.decision not in (0, 1):
            raise ReliabilityError('invalid specialist decision')
        for vector in (self.global_descriptor, self.region_descriptor):
            if type(vector) is not tuple or not vector:
                raise ReliabilityError('invalid descriptor')
            for value in vector:
                finite(value)
        if len(self.global_descriptor) != len(self.region_descriptor):
            raise ReliabilityError('same-backbone descriptor dimensions differ')
        if type(self.heatmap) is not tuple or not self.heatmap:
            raise ReliabilityError('invalid heatmap')
        width = len(self.heatmap[0])
        for row in self.heatmap:
            if type(row) is not tuple or not row or len(row) != width:
                raise ReliabilityError('invalid heatmap shape')
            for value in row:
                finite(value)


def bind_output(output, profile):
    if type(output) is not SpecialistOutput or type(profile) is not ReferenceProfile:
        raise ReliabilityError('typed specialist/profile required')
    if (output.profile_id, output.bank_id, output.specialist_id) != (
            profile.profile_id, profile.bank_id, profile.specialist_id):
        raise ReliabilityError('specialist/profile identity mismatch')
    if output.group_id in profile.bank_groups + profile.score_groups:
        raise ReliabilityError('query enters its own reference population')
    if output.decision != profile.decision(output.raw_score):
        raise ReliabilityError('specialist decision changed')
