"""Failure-aware generated census. Never promotes an actual native gate."""
from dataclasses import dataclass
from types import MappingProxyType
from collections.abc import Mapping

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError


def _specs(manifest, specs):
    if type(manifest) is not n.RoleManifest or type(specs) is not tuple:
        raise ReliabilityError('typed full manifest/specs required')
    n.validate_role_manifest(n.to_document(manifest))
    categories = {r.category for r in manifest.rows if r.role in ('fit', 'tune')}
    result = {}
    for spec in specs:
        if type(spec) is not n.ProfileSpec or spec.category in result:
            raise ReliabilityError('duplicate or invalid profile category')
        n.validate_profile_spec(n.to_document(spec), manifest)
        result[spec.category] = spec
    if not categories <= result.keys():
        raise ReliabilityError('missing census profile')
    return result


def census_id_for(manifest, profile_specs):
    specs = _specs(manifest, profile_specs)
    return n.canonical_digest(dict(manifest=n.to_document(manifest),
                                    profiles=[n.to_document(specs[k]) for k in sorted(specs)],
                                    expected_ids=[r.sample_id for r in manifest.rows
                                                  if r.role in ('fit', 'tune')]))


@dataclass(frozen=True)
class CensusReport:
    schema_version: int
    census_id: str
    manifest_id: str
    evidence_kind: str
    complete_receipt: bool
    technical_complete: bool
    minima_observed: bool
    support_met: bool
    gate_status: str
    rows: tuple
    totals: Mapping
    missing_ids: tuple[str, ...]

    def __post_init__(self):
        object.__setattr__(self, 'rows', tuple(MappingProxyType(dict(r)) for r in self.rows))
        object.__setattr__(self, 'totals', MappingProxyType({k: MappingProxyType(dict(v))
                                                           for k, v in self.totals.items()}))

    def to_dict(self):
        return dict(schema_version=self.schema_version, census_id=self.census_id,
                    manifest_id=self.manifest_id, evidence_kind=self.evidence_kind,
                    complete_receipt=self.complete_receipt, technical_complete=self.technical_complete,
                    minima_observed=self.minima_observed, support_met=self.support_met,
                    gate_status=self.gate_status, rows=[dict(r) for r in self.rows],
                    totals={k: dict(v) for k, v in self.totals.items()}, missing_ids=list(self.missing_ids))


COUNTERS = ('expected_images', 'terminal_images', 'ok_images', 'correct_images', 'error_images',
            'invalid_images', 'unavailable_images', 'failed_images', 'expected_components',
            'complete_components', 'incomplete_components', 'error_components',
            'observed_errors_in_incomplete_components')


def census(manifest, profile_specs, terminal_attempts, *, profiles, observations, census_id,
           evidence_kind='generated'):
    """Revalidate actual envelopes on EVERY call; IDs/claimed scores are not evidence."""
    if evidence_kind != 'generated' or type(evidence_kind) is not str:
        raise ReliabilityError('native census not implemented; generated evidence only')
    specs = _specs(manifest, profile_specs)
    if census_id != census_id_for(manifest, profile_specs):
        raise ReliabilityError('census scope identity mismatch')
    if not isinstance(profiles, Mapping) or not isinstance(observations, Mapping):
        raise ReliabilityError('compiled profiles and loaded observations required')
    for spec in specs.values():
        if spec.profile_id not in profiles:
            raise ReliabilityError('compiled profile missing')
        n.validate_profile_binding(spec, profiles[spec.profile_id], manifest)
    expected = {r.sample_id: r for r in manifest.rows if r.role in ('fit', 'tune')}
    if type(terminal_attempts) is not tuple:
        raise ReliabilityError('immutable terminal receipt required')
    indexed = {}
    for terminal in terminal_attempts:
        if type(terminal) is not n.TerminalAttempt or terminal.sample_id not in expected:
            raise ReliabilityError('extra or invalid terminal')
        if terminal.sample_id in indexed:
            raise ReliabilityError('duplicate terminal')
        spec = specs[expected[terminal.sample_id].category]
        obs = observations.get(terminal.observation_id) if terminal.status == 'ok' else None
        indexed[terminal.sample_id] = n.validate_terminal(n.to_document(terminal), census_id=census_id,
            manifest=manifest, spec=spec, profile=profiles[spec.profile_id], observation=obs)
    missing = tuple(sorted(expected.keys() - indexed.keys()))
    rows = []
    error_categories = set()
    for role, category in sorted({(r.role, r.category) for r in expected.values()}):
        subset = [r for r in expected.values() if (r.role, r.category) == (role, category)]
        counter = {key: 0 for key in COUNTERS}
        counter.update(role=role, category=category, expected_images=len(subset))
        groups = {}
        for r in subset:
            groups.setdefault(r.component_id, []).append(r.sample_id)
            t = indexed.get(r.sample_id)
            if t is None:
                continue
            counter['terminal_images'] += 1
            if t.status == 'ok':
                counter['ok_images'] += 1
                counter['error_images' if t.error else 'correct_images'] += 1
            else:
                counter[{'invalid_input': 'invalid_images', 'unavailable': 'unavailable_images',
                         'failed': 'failed_images'}[t.status]] += 1
        counter['expected_components'] = len(groups)
        for ids in groups.values():
            terminals = [indexed.get(i) for i in ids]
            complete = all(t is not None and t.status == 'ok' for t in terminals)
            errors = sum(t.error for t in terminals if t is not None and t.status == 'ok')
            counter['complete_components' if complete else 'incomplete_components'] += 1
            if complete and errors:
                counter['error_components'] += 1
                error_categories.add(category)
            if not complete:
                counter['observed_errors_in_incomplete_components'] += errors
        rows.append(counter)
    totals = {role: {key: sum(r[key] for r in rows if r['role'] == role) for key in COUNTERS}
              for role in ('fit', 'tune')}
    receipt = not missing
    technical = receipt and all(t.status == 'ok' for t in indexed.values())
    minima = (totals['fit']['error_components'] >= 50 and totals['tune']['error_components'] >= 20
              and len(error_categories) >= 3)
    support = technical and minima
    status = ('generated_technical_incomplete' if not technical else 'generated_support_met'
              if support else 'generated_support_insufficient')
    return CensusReport(1, census_id, manifest.manifest_id, 'generated', receipt, technical,
                        minima, support, status, tuple(rows), totals, missing)
