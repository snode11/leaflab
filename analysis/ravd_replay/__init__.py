"""Exploratory replay analysis and job generation (S1–S4, E1–E4).

Implements the statistical recalculations, teacher-target mismatch diagnostics,
Version A (E1, baseline reruns, E2) and Version C (E3, E4) job generation,
cross-batch reuse checks, and prespecified exploratory interpretation rules
defined in ``docs/current/新研究方案.md`` (section "重放探索 E1–E4").

This package is outside the v4 frozen analysis snapshot and never reads test
splits or writes to ``step4_main`` / ``step4_mechanism``.
"""
from __future__ import annotations

from experiments.ravd import single_diag_jobs as diag_jobs, single_diag_stats as diag_stats

DATASETS = diag_jobs.DATASETS          # ("cub", "aircraft")
TEACHERS = diag_jobs.TEACHERS          # ("dinov2", "vitb16")
SEEDS = diag_jobs.SEEDS                # (101, 211, 307, 401, 503)
STUDENT = "mnv3l"
STUDENT_BACKBONE = "mobilenet_v3_large"
RESOLUTION = 352

SUPPORT = diag_stats.SUPPORT           # "支持"
OPPOSITE = diag_stats.OPPOSITE         # "相反"
UNDECIDED = diag_stats.UNDECIDED       # "未决"

FORBIDDEN_RUN_DIRS = frozenset(("step4_main", "step4_mechanism"))
VERSION_A_COMMIT_PREFIX = "e40ca15"

__all__ = [
    "DATASETS",
    "FORBIDDEN_RUN_DIRS",
    "OPPOSITE",
    "RESOLUTION",
    "SEEDS",
    "STUDENT",
    "STUDENT_BACKBONE",
    "SUPPORT",
    "TEACHERS",
    "UNDECIDED",
    "VERSION_A_COMMIT_PREFIX",
]
