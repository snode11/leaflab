"""Immutable collection exchange, without image, model, or optional imports."""
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
import hashlib
import json
import math
import re
from types import MappingProxyType

LABELS = ("early_blight", "late_blight", "leaf_mold")
VIEWS = ("original", "encoding_control", "darker", "brighter", "mild_blur")
TIMING_FIELDS = ("read", "prepare", "transfer", "predict", "decode_parse", "write", "cleanup", "total")
ERRORS = ("preparation_failed", "load_failed", "prediction_failed", "timeout", "cancelled",
          "worker_exit", "invalid_output", "identity_mismatch")
REVISION = "ebb281ec70b05090aa6165b016eac8ec08e71b17"
PARSER = "qwen_leaf_exact_v1"
PROMPT = "c2f47bd3fb18ea05c9212f291d836064bee769c170a3307f4a3723d73bc1bc4d"


class CollectionError(ValueError):
    """A bounded integrity, lifecycle, or input refusal."""


def require(condition, message):
    if not condition:
        raise CollectionError(message)


def text(value):
    try:
        return type(value) is str and 0 < len(value.encode("utf-8")) <= 1024
    except UnicodeError:
        return False


def digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def plain(value):
    if is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {k: plain(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [plain(v) for v in value]
    return value


def freeze(value):
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if type(value) in (tuple, list):
        return tuple(freeze(v) for v in value)
    return value


def canonical_bytes(value):
    try:
        return (json.dumps(plain(value), sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    except (ValueError, TypeError, UnicodeError):
        raise CollectionError("noncanonical JSON value") from None


def sha(value):
    return hashlib.sha256(value).hexdigest()


def decode_json(raw):
    def pairs(entries):
        result = {}
        for key, value in entries:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def number(value):
        parsed = float(value)
        require(math.isfinite(parsed), "nonfinite JSON number")
        return parsed
    def constant(_):
        raise CollectionError("nonfinite JSON constant")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_float=number, parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError):
        raise CollectionError("invalid UTF-8/JSON") from None


def historical_profile():
    return dict(model="Qwen/Qwen3-VL-4B-Instruct", revision=REVISION, adapter=None,
                prompt_sha256=PROMPT, parser_version=PARSER, device="cuda:0",
                precision="bfloat16", attention="sdpa", seed=20260921, image_size=384,
                image_tokens=144, max_context=2048, max_new_tokens=32, do_sample=False,
                num_beams=1, use_cache=True, labels=list(LABELS),
                views=list(VIEWS), brightness=[0.85, 1.15],
                blur="min(4.0,max(0.25,min(width,height)/384.0))")


@dataclass(frozen=True)
class AttemptKey:
    purpose: str
    model: str
    image_id: str
    fold: int
    view: str

    def __post_init__(self):
        require(self.purpose in ("production", "cold") and self.model in ("compact", "dino", "qwen")
                and text(self.image_id) and type(self.fold) is int and self.fold in (0, 1, 2)
                and self.view in VIEWS, "invalid attempt key")
        require(self.model != "qwen" or self.view == "original", "Qwen originals only")
        require(self.purpose != "cold" or self.view == "original", "cold originals only")


@dataclass(frozen=True)
class SourceItem:
    image_id: str
    dataset_id: str
    group_id: str
    label_id: str
    image_sha256: str
    relative_path: str
    fold: int


@dataclass(frozen=True)
class FoldState:
    model: str
    fold: int
    seed: int
    checkpoint_sha256: str
    receipt_sha256: str
    producer_sha256s: tuple
    fit_ids: tuple
    held_ids: tuple


@dataclass(frozen=True)
class Admission:
    schema_version: int
    synthetic: bool
    source_items: tuple
    labels: tuple
    bindings: tuple
    fold_states: tuple
    profile_sha256: str
    admission_sha256: str


@dataclass(frozen=True)
class AttemptRecord:
    schema_version: int
    run_id: str
    admission_sha256: str
    synthetic: bool
    key: AttemptKey
    attempt_id: str
    reservation_sha256: str
    load_id: str
    dataset_id: str
    group_id: str
    true_label_id: str
    labels: tuple
    input_sha256: str
    view: Mapping | None
    checkpoint_sha256: str | None
    profile_sha256: str
    status: str
    error_code: str | None
    probabilities: tuple | None
    predicted_label: str | None
    raw_text: str | None
    parser_version: str | None
    timing: Mapping
    worker_reaped: bool

    def __post_init__(self):
        object.__setattr__(self, "labels", tuple(self.labels))
        if self.probabilities is not None:
            object.__setattr__(self, "probabilities", tuple(self.probabilities))
        object.__setattr__(self, "view", freeze(self.view))
        object.__setattr__(self, "timing", freeze(self.timing))


@dataclass(frozen=True)
class LoadRecord:
    schema_version: int
    run_id: str
    load_id: str
    purpose: str
    model: str
    fold: int | None
    profile_sha256: str
    checkpoint_sha256: str | None
    reserved_sequence: int
    status: str
    error_code: str | None
    elapsed_seconds: float | None
    cleanup_seconds: float | None
    worker_reaped: bool


@dataclass(frozen=True)
class SessionSpec:
    purpose: str
    model: str
    fold: int | None
    keys: tuple


@dataclass(frozen=True)
class LoadReservation:
    load_id: str
    sequence: int
    sha256: str


@dataclass(frozen=True)
class AttemptReservation:
    attempt_id: str
    key: AttemptKey
    load_id: str
    sequence: int
    sha256: str


@dataclass(frozen=True)
class Limits:
    attempts: int = 6389
    qwen_attempts: int = 583
    specialist_attempts: int = 5806
    loads: int = 16
    load_seconds: float = 600.
    prediction_seconds: float = 300.
    total_seconds: float = 14400.
    output_bytes: int = 512 * 2**20
    record_bytes: int = 64 * 1024
    headroom_bytes: int = 15 * 2**30

    def __post_init__(self):
        ceilings = dict(attempts=6389, qwen_attempts=583, specialist_attempts=5806,
                        loads=16, output_bytes=512*2**20, record_bytes=65536)
        for name, maximum in ceilings.items():
            value = getattr(self, name)
            require(type(value) is int and 0 < value <= maximum, "invalid limit")
        for name, maximum in (("load_seconds", 600), ("prediction_seconds", 300),
                              ("total_seconds", 14400)):
            require(finite(getattr(self, name)) and 0 < getattr(self, name) <= maximum, "invalid limit")
        require(type(self.headroom_bytes) is int and self.headroom_bytes >= 15*2**30,
                "headroom cannot be reduced")


@dataclass(frozen=True)
class CollectionResult:
    status: str
    attempts: tuple
    loads: tuple
    bindings: tuple
    elapsed_seconds: float
    output_sha256s: tuple
    timing_events: tuple = ()


def validate_attempt(row, admission):
    require(type(row) is dict and set(row) == {f.name for f in fields(AttemptRecord)},
            "attempt closed fields")
    try:
        key = AttemptKey(**row["key"]) if type(row["key"]) is dict else row["key"]
        require(type(key) is AttemptKey, "attempt key type")
        item = next(x for x in admission.source_items if x.image_id == key.image_id)
    except (TypeError, StopIteration):
        raise CollectionError("attempt source identity") from None
    require(key.fold == item.fold and row["dataset_id"] == item.dataset_id
            and row["group_id"] == item.group_id and row["true_label_id"] == item.label_id
            and row["input_sha256"] == item.image_sha256
            and tuple(row["labels"]) == LABELS, "attempt source binding")
    require(type(row["schema_version"]) is int and row["schema_version"] == 1
            and type(row["synthetic"]) is bool and row["synthetic"] is admission.synthetic
            and row["admission_sha256"] == admission.admission_sha256
            and row["profile_sha256"] == admission.profile_sha256, "attempt admission binding")
    for name in ("run_id", "attempt_id", "reservation_sha256", "load_id"):
        require(digest(row[name]), "attempt identity format")
    checkpoint = None if key.model == "qwen" else next(
        x.checkpoint_sha256 for x in admission.fold_states if (x.model, x.fold) == (key.model, key.fold))
    require(row["checkpoint_sha256"] == checkpoint, "fold checkpoint mismatch")
    status = row["status"]
    require(status in ("valid", "invalid", "failed", "unknown")
            and row["error_code"] in (None, *ERRORS)
            and type(row["worker_reaped"]) is bool, "attempt status")
    require((status == "valid") == (row["error_code"] is None), "status/error mismatch")
    timing = row["timing"]
    require(isinstance(timing, Mapping) and set(timing) == set(TIMING_FIELDS)
            and all(v is None or finite(v) for v in timing.values()), "attempt timing")
    view = row["view"]
    if view is not None:
        require(isinstance(view, Mapping) and set(view) == {
            "view_id", "original_sha256", "encoded_sha256", "rgb_sha256",
            "width", "height", "parameters", "pillow_version"}, "view fields")
        require(view["view_id"] == key.view and view["original_sha256"] == item.image_sha256
                and all(digest(view[n]) for n in ("original_sha256", "encoded_sha256", "rgb_sha256"))
                and type(view["width"]) is int and type(view["height"]) is int
                and view["width"] == view["height"] == 448 and text(view["pillow_version"]), "view binding")
        expected = ({"factor": .85} if key.view == "darker" else {"factor": 1.15}
                    if key.view == "brighter" else {"radius": 448/384} if key.view == "mild_blur" else {})
        require(dict(view["parameters"]) == expected, "view parameters")
        if key.view == "original":
            require(view["encoded_sha256"] == item.image_sha256, "original encoded binding")
    else:
        require(status in ("failed", "unknown"), "successful attempt needs view")
    if key.model == "qwen":
        require(row["probabilities"] is None and row["parser_version"] == PARSER, "Qwen output schema")
        raw = row["raw_text"]
        require(raw is None or (type(raw) is str and len(raw.encode("utf-8")) <= 32768),
                "Qwen raw output bound")
        parsed = raw if raw in LABELS else None
        require(row["predicted_label"] == (parsed if status == "valid" else None),
                "Qwen exact parser")
        require(status != "valid" or parsed is not None, "invalid exact label")
        require(status != "invalid" or (raw is not None and parsed is None), "invalid raw label")
    else:
        require(row["raw_text"] is None and row["parser_version"] is None, "specialist output schema")
        scores = row["probabilities"]
        if status == "valid":
            require(type(scores) in (list, tuple) and len(scores) == 3
                    and all(finite(v) and v <= 1 for v in scores), "specialist probability values")
            require(abs(sum(scores)-1) <= (1e-5 if key.model == "compact" else 1e-6)
                    and row["predicted_label"] == LABELS[max(range(3), key=scores.__getitem__)],
                    "specialist probability sum/argmax")
        else:
            require(scores is None and row["predicted_label"] is None, "failed specialist invented scores")
    require(len(canonical_bytes(row)) <= 65536, "attempt record bound")
    return AttemptRecord(**dict(row, key=key))
