"""Inactive expansion accounting, not selection or permission to execute.

Consume C/Main's frozen metadata; never select/refill by errors or teacher scores.
No file, image, model, environment, network or native collector access. A digest
is an identity binding only: Main still authenticates the supplied documents.
"""
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import PurePosixPath

CATEGORIES = ('pcb1', 'pcb2', 'candle', 'capsules', 'cashew', 'chewinggum')
VIEWS = ('original', 'crop', 'target', 'control')


class ExpansionError(ValueError):
    pass


def _identifier(value):
    if type(value) is not str or not value or not value.isascii() or any(ord(c) < 33 for c in value):
        raise ExpansionError('exact metadata identifier required')


def _digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise ExpansionError('exact SHA256 identity required')


def _sha(document):
    data = json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class ExpansionRow:
    sample_id: str
    component_id: str
    category: str
    role: str
    label: int


@dataclass(frozen=True)
class ExpansionSlot:
    slot_id: str
    kind: str
    sample_id: str
    view: str
    repeat_ordinal: int
    recipe_sha256: str | None
    alternate_reference_id: str | None = None
    alternate_reference_rgb_sha256: str | None = None


@dataclass(frozen=True)
class ExpansionSchedule:
    rows: tuple[ExpansionRow, ...]
    repeat_ids: tuple[str, ...]
    slots: tuple[ExpansionSlot, ...]
    selection_sha256: str
    census_completion_sha256: str
    original_rgb_completion_sha256: str
    main_recipe_sha256: str
    alternative_recipe_sha256: str | None
    alternate_reference_bindings: tuple | None

    def document(self):
        pending = ['main_authenticated_selection', 'actual_six_category_bank_catalogs',
            'additional_original_and_reference_rgb_admission', 'linux_exact_rgb_parity',
            'publisher_12_file_asset_admission', 'measured_native_runtime_resources',
            'reviewed_expansion_collector', 'main_host_lifecycle_authority']
        if self.alternative_recipe_sha256 is None:
            pending.append('alternative_operator_recipe')
        if self.alternate_reference_bindings is None:
            pending.append('alternate_reference_bindings')
        return dict(schema_version=1, kind='inactive_teacher_expansion_schedule',
            native_ready=False, selection_sha256=self.selection_sha256,
            census_completion_sha256=self.census_completion_sha256,
            original_rgb_completion_sha256=self.original_rgb_completion_sha256,
            main_recipe_sha256=self.main_recipe_sha256,
            alternative_recipe_sha256=self.alternative_recipe_sha256,
            alternate_reference_bindings=self.alternate_reference_bindings,
            rows=[asdict(row) for row in self.rows], repeat_ids=list(self.repeat_ids),
            slots=[asdict(slot) for slot in self.slots],
            original_limit=240, view_limit=1020, forward_limit=2040, load_limit=1,
            maximum_image_encodings_without_reuse=4080, pending_gates=pending)

    @property
    def schedule_id(self):
        return _sha(self.document())


def _rows(rows):
    if type(rows) is not tuple or not rows or any(type(row) is not ExpansionRow for row in rows):
        raise ExpansionError('immutable exact expansion metadata required')
    seen, groups = set(), {}
    for row in rows:
        for value in (row.sample_id, row.component_id, row.category, row.role):
            _identifier(value)
        if (row.category not in CATEGORIES or row.role not in ('fit', 'tune')
                or type(row.label) is not int or row.label not in (0, 1)
                or row.sample_id in seen):
            raise ExpansionError('unique admitted Fit/Tune development rows required')
        seen.add(row.sample_id)
        binding = (row.category, row.role)
        if groups.setdefault(row.component_id, binding) != binding:
            raise ExpansionError('known group crosses roles or categories')


def _ids(values, count, selected):
    if type(values) is not tuple or len(values) != count:
        raise ExpansionError('exact immutable control membership required')
    for value in values:
        _identifier(value)
    if len(set(values)) != count or not set(values) <= set(selected):
        raise ExpansionError('unique selected control membership required')


def build_expansion_schedule(*, rows, eligible_rows, original_ids, original_repeat_ids,
        repeat_ids, alternative_operator_ids, alternate_reference_ids, selection_sha256,
        census_completion_sha256, original_rgb_completion_sha256, main_recipe_sha256,
        alternative_recipe_sha256=None, alternate_reference_bindings=None):
    """Validate supplied metadata/accounting without issuing native authority.

    C owns exact IDs/order, group ranking and the one score-blind support join.
    This adapter checks preservation, quotas and whole-group membership against
    supplied eligible metadata. It never recomputes C's rank or inspects errors.
    Control IDs and recipes must later be frozen by Main, not chosen here.
    """
    _rows(rows)
    _rows(eligible_rows)
    if len(rows) != 240:
        raise ExpansionError('exact 240-original proposed expansion required')
    eligible = {row.sample_id:row for row in eligible_rows}
    selected = {row.sample_id:row for row in rows}
    if any(eligible.get(row.sample_id) != row for row in rows):
        raise ExpansionError('selected row differs from eligible authority metadata')
    selected_groups = {row.component_id for row in rows}
    if any(row.component_id in selected_groups and row.sample_id not in selected for row in eligible_rows):
        raise ExpansionError('whole eligible groups required; no partial group selection')
    counts = Counter((row.category, row.label) for row in rows)
    if counts != Counter({(category, label):20 for category in CATEGORIES for label in (0, 1)}):
        raise ExpansionError('40 per category, 20 normal and 20 anomalous required')
    _ids(original_ids, 60, selected)
    if tuple(row.sample_id for row in rows[:60]) != original_ids:
        raise ExpansionError('original 60 ordered rows must remain the exact prefix')
    old_counts = Counter((selected[sample].category, selected[sample].label) for sample in original_ids)
    if old_counts != Counter({(category, label):10 for category in ('pcb1','candle','cashew') for label in (0,1)}):
        raise ExpansionError('original 60 category and label contract changed')
    _ids(original_repeat_ids, 12, set(original_ids))
    _ids(repeat_ids, 24, selected)
    if repeat_ids[:12] != original_repeat_ids:
        raise ExpansionError('original 12 repeat identities/order must remain unchanged')
    if len({selected[sample].component_id for sample in repeat_ids}) != 24:
        raise ExpansionError('24 distinct repeat groups required')
    _ids(alternative_operator_ids, 12, selected)
    _ids(alternate_reference_ids, 12, selected)
    for value in (selection_sha256, census_completion_sha256,
                  original_rgb_completion_sha256, main_recipe_sha256):
        _digest(value)
    if alternative_recipe_sha256 is not None:
        _digest(alternative_recipe_sha256)
        if alternative_recipe_sha256 == main_recipe_sha256:
            raise ExpansionError('alternative recipe must have a distinct identity')
    reference_map = {}
    if alternate_reference_bindings is not None:
        if type(alternate_reference_bindings) is not tuple or len(alternate_reference_bindings) != 12:
            raise ExpansionError('exact 12 alternate reference bindings required')
        for entry in alternate_reference_bindings:
            if type(entry) is not tuple or len(entry) != 3:
                raise ExpansionError('closed alternate reference binding required')
            sample, reference, rgb_sha = entry
            _identifier(sample)
            _identifier(reference)
            _digest(rgb_sha)
            if sample in reference_map or sample == reference:
                raise ExpansionError('distinct alternate reference binding required')
            reference_map[sample] = (reference, rgb_sha)
        if tuple(reference_map) != alternate_reference_ids:
            raise ExpansionError('alternate reference bindings differ from frozen order')
    slots = []

    def append(kind, sample, view, ordinal, recipe):
        reference, rgb_sha = reference_map.get(sample, (None, None)) if kind == 'alternate_reference' else (None, None)
        identity = dict(selection_sha256=selection_sha256, sample_id=sample, kind=kind,
            view=view, repeat_ordinal=ordinal, recipe_sha256=recipe,
            alternate_reference_id=reference, alternate_reference_rgb_sha256=rgb_sha)
        slots.append(ExpansionSlot(_sha(identity), kind, sample, view, ordinal, recipe, reference, rgb_sha))

    for row in rows:
        for view in VIEWS:
            append('main', row.sample_id, view, 0, main_recipe_sha256)
    for sample in repeat_ids:
        append('original_repeat', sample, 'original', 1, main_recipe_sha256)
    for sample in alternative_operator_ids:
        for view in ('target', 'control'):
            append('alternative_operator', sample, view, 0, alternative_recipe_sha256)
    for sample in alternate_reference_ids:
        append('alternate_reference', sample, 'original', 0, main_recipe_sha256)
    return ExpansionSchedule(rows, repeat_ids, tuple(slots), selection_sha256,
        census_completion_sha256, original_rgb_completion_sha256, main_recipe_sha256,
        alternative_recipe_sha256, alternate_reference_bindings)


def validate_expansion_release(document, *, schedule, expected_host_id, now):
    """Shape/identity check only; no self-issued permission or filesystem claim.

    Main must independently pin this separate expansion release and supply all
    actual joins. The old 60/252 release cannot be reused. Path existence, private
    ownership, publisher bytes, RGB parity and STOP/backup are execution gates
    of the future reviewed collector, not assertions established by this check.
    """
    fields = {'schema_version','phase','record_id','review_record_id','selection_sha256',
        'schedule_id','host_id','expires_utc','cancelled','original_limit','view_limit',
        'forward_limit','load_limit','publisher_sha256','model_receipt_sha256',
        'runtime_recipe_sha256','limits_sha256','catalog_sha256s','rgb_admission_sha256',
        'capture_root','backup_root','claim_path'}
    if type(document) is not dict or set(document) != fields or type(schedule) is not ExpansionSchedule:
        raise ExpansionError('closed separate expansion release required')
    for key in ('record_id','review_record_id','host_id'):
        _identifier(document[key])
    _identifier(expected_host_id)
    expected = dict(schema_version=1, phase='teacher-expansion', cancelled=False,
        original_limit=240, view_limit=1020, forward_limit=2040, load_limit=1,
        selection_sha256=schedule.selection_sha256, schedule_id=schedule.schedule_id,
        host_id=expected_host_id)
    if any(type(document[key]) is not type(value) or document[key] != value
           for key, value in expected.items()):
        raise ExpansionError('expansion identity/host/count conflict or cancellation')
    for key in ('publisher_sha256','model_receipt_sha256','runtime_recipe_sha256',
                'limits_sha256','rgb_admission_sha256'):
        _digest(document[key])
    catalogs = document['catalog_sha256s']
    if type(catalogs) is not dict or set(catalogs) != set(CATEGORIES):
        raise ExpansionError('all six actual catalog identities required')
    for value in catalogs.values():
        _digest(value)
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset().total_seconds() != 0:
        raise ExpansionError('injected exact UTC time required')
    text = document['expires_utc']
    try:
        if type(text) is not str:
            raise ValueError
        expires = datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        if expires.strftime('%Y-%m-%dT%H:%M:%SZ') != text or expires <= now:
            raise ValueError
    except ValueError:
        raise ExpansionError('canonical unexpired UTC lifecycle required') from None
    paths = []
    for key in ('capture_root','backup_root','claim_path'):
        value = document[key]
        if type(value) is not str or '\\' in value:
            raise ExpansionError('explicit absolute local lifecycle path required')
        _identifier(value)
        path = PurePosixPath(value)
        if not path.is_absolute() or len(path.parts) < 3 or '..' in path.parts or str(path) != value:
            raise ExpansionError('canonical scoped lifecycle path required')
        paths.append(path)
    if any(a == b or a in b.parents or b in a.parents for i, a in enumerate(paths) for b in paths[i+1:]):
        raise ExpansionError('disjoint capture, backup and claim required')
    return json.loads(json.dumps(document, sort_keys=True, allow_nan=False))
