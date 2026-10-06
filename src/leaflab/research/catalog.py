"""Finite small-record registry and descriptor-bound, read-only local access."""
import json
import math
import os
from pathlib import Path
import re
import stat
from types import MappingProxyType


RECORDS = MappingProxyType({
    'core': ('outputs/reports/2026-09-27_leaf_core_comparison.json', 256*1024),
    'comparison': ('outputs/reports/2026-09-24_leaf_model_comparison.json', 1024*1024),
    'presentation': ('outputs/reports/2026-09-25_leaf_presentation_evidence.json', 128*1024),
    'dino': ('outputs/analysis/dino_followup_audit_20260926/comparison_audit.json', 64*1024),
    'dino_source': ('outputs/analysis/dino_followup_audit_20260926/source_audit.json', 64*1024),
    'dino_comparators': ('outputs/analysis/dino_followup_audit_20260926/comparator_audit.json', 64*1024),
    'dino_provenance': ('outputs/analysis/dino_followup_audit_20260926/provenance.json', 16*1024),
    'cpu_b': ('outputs/leaf_adaptation/followup_laptop_b_20260926/cpu_b.json', 16*1024),
    'cpu_compact': ('outputs/leaf_reference/deployment_20260924/cpu_benchmark.json', 16*1024),
    'app_compact': ('outputs/leaf_interactive/incumbent_20260925/engineering.json', 128*1024),
    'geometry_audit': ('outputs/analysis/geometry_source_audit_20260928/audit.json', 64*1024),
    'geometry_gate': ('outputs/vast_results/geometry_training_20260928/source_gate.json', 128*1024),
    'geometry_complete': ('outputs/vast_results/geometry_training_20260928/complete.json', 64*1024),
    'geometry_backup': ('outputs/vast_results/geometry_training_20260928/backup_verification.json', 64*1024),
    'patch_gate': ('outputs/vast_results/patch_training_20260929/source_gate.json', 64*1024),
    'patch_complete': ('outputs/vast_results/patch_training_20260929/complete.json', 64*1024),
    'patch_backup': ('outputs/vast_results/patch_training_20260929/backup_verification.json', 64*1024),
    'second_opinion': ('outputs/analysis/second_opinion_source_20261005/summary.json', 512*1024),
})
DOCUMENTS = MappingProxyType({
    'core-narrative': ('outputs/reports/2026-09-27_leaf_core_comparison.md', 32*1024,
                       'text/plain; charset=utf-8', 'leaf-core-comparison.md'),
    'second-opinion-narrative': ('outputs/research_notes/2026-10-05_second_opinion_source_readout.md',
                               32*1024, 'text/plain; charset=utf-8', 'second-opinion-readout.md'),
    'second-opinion-all-arms': ('outputs/analysis/second_opinion_source_20261005/all_arms_by_panel.csv',
                              256*1024, 'text/csv; charset=utf-8', 'second-opinion-all-arms.csv'),
})


class EvidenceSizeError(ValueError):
    """A finite presentation input/output exceeds its accepted byte cap."""


class EvidenceConflict(ValueError):
    """Retained identity, pointer or small-file digest does not agree."""


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _directory_identity(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_uid


def read_allowed(root: Path, record_id: str) -> bytes:
    """Read one code-owned path on a local POSIX filesystem; never repair it."""
    if type(record_id) is not str or record_id not in RECORDS and record_id not in DOCUMENTS:
        raise ValueError('Unknown research record.')
    relative, cap = (RECORDS.get(record_id) or DOCUMENTS[record_id])[:2]
    root = Path(root)
    if not root.is_absolute() or '..' in root.parts:
        raise ValueError('Absolute research root required.')
    # Start at / so a symlink in the trusted root's own ancestors is refused too.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    descriptors = []
    edges = []
    try:
        parent = os.open(root.anchor, directory_flags)
        descriptors.append(parent)
        for name in (*root.parts[1:], *Path(relative).parts[:-1]):
            child = os.open(name, directory_flags, dir_fd=parent)
            descriptors.append(child)
            opened = os.fstat(child)
            named = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISDIR(opened.st_mode) or _directory_identity(opened) != _directory_identity(named):
                raise PermissionError('Research directory changed.')
            edges.append((parent, name, child, _directory_identity(opened)))
            parent = child
        name = Path(relative).name
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                     dir_fd=parent)
        descriptors.append(fd)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_uid != os.getuid():
            raise PermissionError('Unsafe research file.')
        if before.st_size > cap:
            raise EvidenceSizeError('Research evidence too large.')
        if _identity(before) != _identity(os.stat(name, dir_fd=parent, follow_symlinks=False)):
            raise PermissionError('Research file changed.')
        chunks, size = [], 0
        while size <= cap:
            chunk = os.read(fd, min(65536, cap + 1 - size))
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
        if size > cap:
            raise EvidenceSizeError('Research evidence too large.')
        if size != before.st_size or _identity(before) != _identity(os.fstat(fd)):
            raise PermissionError('Research file changed.')
        if _identity(before) != _identity(os.stat(name, dir_fd=parent, follow_symlinks=False)):
            raise PermissionError('Research file changed.')
        for ancestor, component, opened_fd, identity in reversed(edges):
            if identity != _directory_identity(os.fstat(opened_fd)) or identity != _directory_identity(
                    os.stat(component, dir_fd=ancestor, follow_symlinks=False)):
                raise PermissionError('Research directory changed.')
        return b''.join(chunks)
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def decode_record(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate evidence key.')
            result[key] = value
        return result
    def constant(value):
        raise ValueError('Nonfinite evidence number.')
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=constant)
    def check(item, depth=0):
        if depth > 64:
            raise ValueError('Evidence nesting limit.')
        if type(item) is float and not math.isfinite(item):
            raise ValueError('Nonfinite evidence number.')
        if type(item) is dict:
            for child in item.values():
                check(child, depth + 1)
        elif type(item) is list:
            for child in item:
                check(child, depth + 1)
    check(value)
    if type(value) is not dict:
        raise ValueError('Evidence object required.')
    return value


def resolve_pointer(value, pointer):
    if type(pointer) is not str or len(pointer) > 1024:
        raise ValueError('Invalid evidence pointer.')
    if pointer == '':
        return value
    if not pointer.startswith('/'):
        raise ValueError('Invalid evidence pointer.')
    for raw in pointer[1:].split('/'):
        if re.search(r'~(?![01])', raw):
            raise ValueError('Invalid evidence escape.')
        token = raw.replace('~1', '/').replace('~0', '~')
        if type(value) is dict:
            value = value[token]
        elif type(value) is list and re.fullmatch(r'0|[1-9][0-9]*', token):
            value = value[int(token)]
        else:
            raise ValueError('Unresolved evidence pointer.')
    return value


def transport_rational(value, *, signed=False):
    if type(value) is not dict or set(value) != {'numerator','denominator'}:
        raise ValueError('Exact rational required.')
    n, d = value['numerator'], value['denominator']
    if type(n) is not int or type(d) is not int or d <= 0 or abs(n) > d:
        raise ValueError('Exact rational range.')
    if not signed and n < 0:
        raise ValueError('Unsigned rational required.')
    if len(str(abs(n))) > 1024 or len(str(d)) > 1024:
        raise ValueError('Exact rational size.')
    return {'kind':'rational','numerator':str(n),'denominator':str(d)}
