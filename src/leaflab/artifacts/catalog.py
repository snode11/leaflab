from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re

LABELS = ("early_blight", "late_blight", "leaf_mold")
MAX_BYTES = 1048576
KINDS = {"model", "cohort", "study", "backup", "closeout", "asset"}
AXES = {
    "execution": {"unknown", "not_started", "running", "completed", "failed", "interrupted"},
    "scientific": {"unknown", "not_evaluated", "criteria_met", "criteria_not_met", "invalid"},
    "preservation": {"unknown", "absent", "partial", "verified", "failed"},
    "provider": {"unknown", "running", "stop_requested", "stopped_confirmed"},
    "monitor": {"unknown", "absent", "active", "deleted"},
    "deployment": {"unknown", "research_only", "explicit_candidate", "approved_release"},
}

class CatalogError(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise CatalogError(message)

def text(value):
    require(type(value) is str and 0 < len(value) <= 2048
            and all(ord(c) >= 32 and ord(c) != 127 for c in value), "invalid text")
    return value

def identifier(value):
    text(value)
    require(re.fullmatch(r"[a-z][a-z0-9_-]{0,95}", value) is not None, "invalid ID")
    return value

def fields(value, names):
    require(type(value) is dict and set(value) == set(names.split()), "unexpected fields")
    return value

def array(value):
    require(type(value) is list and len(value) <= 4096, "expected bounded list")
    return value

def timestamp(value):
    if value is None:
        return None
    text(value)
    require(value.endswith("Z"), "timestamp must be UTC Z")
    try:
        result = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise CatalogError("invalid timestamp") from exc
    require(result.tzinfo is not None and result.utcoffset().total_seconds() == 0,
            "timestamp must be UTC")
    return result

@dataclass(frozen=True)
class Location:
    root: str
    relative: str

def location(value):
    fields(value, "root relative")
    root, relative = identifier(value["root"]), text(value["relative"])
    require(all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) and part not in (".", "..")
                for part in relative.split("/")), "unsafe relative path")
    return Location(root, relative)

@dataclass(frozen=True)
class Evidence:
    id: str
    location: Location

@dataclass(frozen=True)
class Reference:
    id: str
    kind: str

@dataclass(frozen=True)
class Observation:
    axis: str
    value: str
    source: str
    observed_at: datetime | None
    scope: str

@dataclass(frozen=True)
class Record:
    id: str
    kind: str
    labels: tuple[str, ...]
    location: Location | None
    recorded_sha256: str | None
    references: tuple[Reference, ...]
    evidence_ids: tuple[str, ...]
    facts: tuple[tuple[str, str | int], ...]
    observations: tuple[Observation, ...]
    limitations: tuple[str, ...]

@dataclass(frozen=True)
class Catalog:
    labels: tuple[str, ...]
    records: tuple[Record, ...]
    evidence: tuple[Evidence, ...]

def unique(values):
    require(len(values) == len(set(values)), "duplicate identity")

def record(value):
    fields(value, "id kind labels location recorded_sha256 references evidence_ids facts observations limitations")
    kind = text(value["kind"])
    require(kind in KINDS, "unknown kind")
    labels = tuple(text(x) for x in array(value["labels"]))
    require(labels == (LABELS if kind in {"model", "cohort", "study"} else ()), "label order mismatch")
    digest = value["recorded_sha256"]
    require(digest is None or (type(digest) is str and re.fullmatch(r"[0-9a-f]{64}", digest)), "invalid SHA256")
    refs = []
    for item in array(value["references"]):
        fields(item, "id kind")
        target_kind = text(item["kind"])
        require(target_kind in KINDS, "unknown reference kind")
        refs.append(Reference(identifier(item["id"]), target_kind))
    unique([r.id for r in refs])
    evidence_ids = tuple(identifier(x) for x in array(value["evidence_ids"]))
    require(bool(evidence_ids), "record needs evidence")
    unique(evidence_ids)
    facts = value["facts"]
    require(type(facts) is dict and len(facts) <= 64, "invalid facts")
    for key, fact in facts.items():
        identifier(key)
        require(type(fact) is str or (type(fact) is int and fact >= 0), "invalid fact")
        if type(fact) is str:
            text(fact)
    observations = []
    for item in array(value["observations"]):
        fields(item, "axis value source observed_at scope")
        axis, state = text(item["axis"]), text(item["value"])
        require(axis in AXES and state in AXES[axis], "invalid axis/state")
        observations.append(Observation(axis, state, identifier(item["source"]),
                                        timestamp(item["observed_at"]), text(item["scope"])))
    unique([o.axis for o in observations])
    return Record(identifier(value["id"]), kind, labels,
                  None if value["location"] is None else location(value["location"]),
                  digest, tuple(refs), evidence_ids, tuple(sorted(facts.items())),
                  tuple(observations), tuple(text(x) for x in array(value["limitations"])))

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def invalid_constant(value):
    raise CatalogError("non-finite JSON constant")

def parse_catalog(raw: bytes) -> Catalog:
    require(type(raw) is bytes and len(raw) <= MAX_BYTES, "catalog byte limit/type")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates,
                           parse_constant=invalid_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise CatalogError("invalid catalog JSON") from exc
    fields(value, "schema_version labels evidence records")
    require(type(value["schema_version"]) is int and value["schema_version"] == 2, "schema must be 2")
    require(tuple(text(x) for x in array(value["labels"])) == LABELS, "label order mismatch")
    evidence = []
    for item in array(value["evidence"]):
        fields(item, "id location")
        evidence.append(Evidence(identifier(item["id"]), location(item["location"])))
    records = tuple(record(x) for x in array(value["records"]))
    require(bool(records), "empty catalog")
    unique([e.id for e in evidence] + [r.id for r in records])
    sources = {e.id for e in evidence}
    targets = {r.id: r.kind for r in records}
    for item in records:
        require(set(item.evidence_ids) <= sources, "missing evidence")
        require(all(o.source in item.evidence_ids for o in item.observations), "unbound observation")
        require(all(targets.get(r.id) == r.kind for r in item.references), "typed reference mismatch")
    return Catalog(LABELS, records, tuple(evidence))
