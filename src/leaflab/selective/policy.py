"""A single frozen empirical-CDF conjunction, not calibration fitting."""
from bisect import bisect_right
from dataclasses import dataclass
import json
from .contracts import finite,require,probabilities,canonical,validate_policy


@dataclass(frozen=True)
class FrozenCDF:
    values: tuple

    def __post_init__(self):
        require(type(self.values) is tuple and 0<len(self.values)<=1000
            and all(finite(x) for x in self.values) and tuple(sorted(self.values))==self.values)

    def percentile(self,x):
        require(finite(x))
        return bisect_right(self.values,x)/len(self.values)


@dataclass(frozen=True)
class Policy:
    identity_json: str
    scope_cdf: FrozenCDF
    msp_cdf: FrozenCDF
    tau: float

    def __post_init__(self):
        d=validate_policy(json.loads(self.identity_json))
        require(canonical(d)==self.identity_json and self.scope_cdf.values==tuple(d['scope_reference'])
            and self.msp_cdf.values==tuple(d['msp_reference']) and self.tau==d['tau'])

    def to_dict(self):return json.loads(self.identity_json)


def policy_from_dict(value):
    d=validate_policy(value)
    return Policy(canonical(d),FrozenCDF(tuple(d['scope_reference'])),FrozenCDF(tuple(d['msp_reference'])),d['tau'])


def score_scope(cosines):
    require(type(cosines) is tuple and len(cosines)==10
        and all(finite(x) and -1.00001<=x<=1.00001 for x in cosines))
    return max(cosines[:3])-max(cosines[3:])


def decide(policy,cosines,probs):
    require(type(policy) is Policy)
    a=policy.scope_cdf.percentile(score_scope(cosines))
    b=policy.msp_cdf.percentile(max(probabilities(probs))) if probs is not None else None
    q=min(a,b) if b is not None else None
    scope_fail=a<policy.tau
    status=('withheld_scope' if scope_fail else 'needs_specialist' if b is None
            else 'withheld_uncertainty' if b<policy.tau else 'predicted')
    return dict(status=status,scope_percentile=a,msp_percentile=b,q=q,scope_failed=scope_fail,
        uncertainty_failed=b<policy.tau if b is not None else None,
        specialist_evidence='computed' if probs is not None else 'not_run_scope_withheld' if scope_fail else 'not_run_yet')
