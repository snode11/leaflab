"""Bind test inputs to the v4 records and to the gate recomputed from validation."""
from __future__ import annotations

from pathlib import Path

from .statistics import gate


def authorize(matrix, frozen, unlock):
    if not frozen or not unlock:
        raise PermissionError("v4 test requires --frozen and --unlock")
    try:
        token = Path(unlock).read_text(encoding="ascii").strip().lower()
        from experiments.ravd import freeze_v4

        check = freeze_v4.verify_preregistration(matrix.path)
        if not check["ok"] or check["digest"] != matrix.digest:
            raise ValueError("v4 preregistration or code changed")
        record, digest = freeze_v4.load_frozen(frozen)
        if (record["label"] != "v4" or token != digest
                or record["preregistration"]["sha256"] != matrix.digest
                or record["preregistration"]["record"] != matrix.reg):
            raise ValueError("v4 freeze, preregistration and TEST_UNLOCK must match")
        if not freeze_v4.verify_frozen(frozen, expected_sha256=digest)["ok"]:
            raise ValueError("v4 frozen code differs from the registered code")
        return digest, record["test_checkpoints"]
    except (ImportError, OSError, ValueError, KeyError, TypeError) as exc:
        raise PermissionError(f"v4 test authorization denied: {exc}") from exc


def require_validation_gate(matrix):
    from analysis.ravd_step3.predictions import Inputs

    validation = Inputs(matrix, "val")
    decision = gate(validation)
    if decision["decision"] == "stop":
        raise PermissionError("v4 validation gate stopped; test remains sealed")
    return decision, validation.sources


def open_test(matrix, frozen, unlock, test_manifests, test_image_roots):
    from analysis.ravd_step3.predictions import Inputs

    digest, entries = authorize(matrix, frozen, unlock)
    decision, sources = require_validation_gate(matrix)
    # Keep split-specific manifest caches and source paths separate.
    inputs = Inputs(matrix, "val", test_manifests=test_manifests, test_image_roots=test_image_roots)
    inputs.split = "test"
    inputs.frozen_digest, inputs.entries = digest, entries
    inputs.sources["authorization"] = [str(Path(p).resolve()) for p in (matrix.path, frozen, unlock)]
    inputs.sources["validation_gate"] = sources
    return inputs, decision
