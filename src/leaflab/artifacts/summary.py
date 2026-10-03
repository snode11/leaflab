from datetime import datetime
from .catalog import AXES, require

def summarize(catalog, *, now: datetime) -> tuple[dict, ...]:
    require(type(now) is datetime and now.tzinfo is not None
            and now.utcoffset().total_seconds() == 0, "explicit UTC now required")
    sources = {e.id: {"id": e.id, "root": e.location.root, "relative": e.location.relative}
               for e in catalog.evidence}
    result = []
    for record in sorted(catalog.records, key=lambda r: r.id):
        observations = {o.axis: o for o in record.observations}
        states = {}
        for axis in AXES:
            obs = observations.get(axis)
            age = None
            if obs is not None and obs.observed_at is not None:
                age = (now - obs.observed_at).total_seconds()
                require(age >= 0, "observation is in the future")
            states[axis] = {
                "value": obs.value if obs else "unknown",
                "source": sources[obs.source].copy() if obs else None,
                "observed_at": obs.observed_at.isoformat() if obs and obs.observed_at else None,
                "age_seconds": age,
                "time_status": "historical" if age is not None else "unknown_time",
                "evidence_status": "recorded_not_live" if obs else "not_recorded",
                "scope": obs.scope if obs else "No observation recorded; no inference made.",
            }
        result.append({"id": record.id, "kind": record.kind, "states": states,
                       "recorded_sha256": record.recorded_sha256,
                       "digest_status": "recorded_not_reverified" if record.recorded_sha256 else "unknown",
                       "facts": dict(record.facts), "limitations": list(record.limitations)})
    return tuple(result)
