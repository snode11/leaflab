"""Normal metadata joins only; no actual bank, FAISS or score generation."""
from dataclasses import dataclass
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError, ReferenceProfile
from .local_inputs import KIND


@dataclass(frozen=True)
class NormalPoolBoundary:
    manifest_id: str
    profile_id: str
    bank_members: tuple
    score_representatives: tuple
    profile: ReferenceProfile
    bank_ready: bool
    scoring_ready: bool = False
    evidence_kind: str = KIND


def validate_normal_pool(manifest, spec, score_rows, *, bank_receipt):
    if type(manifest) is not n.RoleManifest or type(spec) is not n.ProfileSpec:
        raise ReliabilityError('typed fixture manifest/spec required')
    n.validate_role_manifest(n.to_document(manifest))
    n.validate_profile_spec(n.to_document(spec), manifest)
    expected = dict(evidence_kind=KIND, manifest_id=manifest.manifest_id, profile_id=spec.profile_id,
                    bank_id=spec.bank_id, backend_id=spec.backend_id,
                    bank_member_ids=list(spec.bank_member_ids), bank_component_ids=list(spec.bank_component_ids),
                    index_available=False)
    if type(bank_receipt) is not dict or set(bank_receipt) != set(expected):
        raise ReliabilityError('fixture bank unavailable or invalid')
    if type(bank_receipt['index_available']) is not bool:
        raise ReliabilityError('invalid fixture index declaration')
    expected['index_available'] = bank_receipt['index_available']
    if bank_receipt != expected:
        raise ReliabilityError('fixture bank binding mismatch')
    if (type(score_rows) is not tuple or any(type(r) is not n.NormalScoreRow for r in score_rows)
            or tuple((r.component_id, r.representative_id) for r in score_rows)
            != tuple((r.component_id, r.sample_id) for r in spec.score_representatives)):
        raise ReliabilityError('ordered representative score join required')
    profile = n.compile_profile(spec, score_rows, manifest)
    return NormalPoolBoundary(manifest.manifest_id, spec.profile_id, spec.bank_member_ids,
                              spec.score_representatives, profile, bank_receipt['index_available'])


def require_real_backend(pool):
    raise ReliabilityError('native backend unavailable')
