"""Metadata-only projection checks; no image decoding, model or network."""
import builtins
import copy
import json
from pathlib import Path

import pytest

from leaflab.app import context_demo

ROOT = Path(__file__).resolve().parents[3]


def test_pinned_outline_projection_retains_all_twelve_source_bindings(monkeypatch):
    original_import = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"PIL", "torch", "torchvision", "transformers", "numpy"}
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    value = context_demo.ContextTrialService(ROOT).read()
    base = ROOT / context_demo.RESULT_PATH
    originals = json.loads((base / "cohort.json").read_text())["records"]
    masks = {r["image_id"]: r for r in json.loads((base / "outlines.json").read_text())["records"]}
    assert len(value["cases"]) == 12
    for case, original in zip(value["cases"], originals):
        assert "preserved_region" in case, "The light table needs the exact pinned, reviewed outline"
        region = case["preserved_region"]
        assert region == dict(width=256, height=256, polygon=masks[case["image_id"]]["polygon"],
                             original_sha256=original["original"]["sha256"], approximate=True, reviewed=True)
    assert value["source"]["outlines_sha256"] == context_demo.PINS["outlines.json"]
    assert value["live_inference"] is False and value["summary"]["model_calls"] == 36


def generated_outline():
    case = dict(image_id="generated-only", original=dict(width=256, height=256, sha256="a" * 64))
    outline = dict(image_id="generated-only", original_sha256="a" * 64, reviewed=True,
                   polygon=[[10, 20], [240, 20], [120, 240]])
    return case, outline


def projection():
    function = getattr(context_demo, "preserved_region_projection", None)
    assert callable(function), "Missing closed outline projection, separate from image/model work"
    return function


def test_outline_projection_does_not_mutate_the_authoritative_record():
    case, outline = generated_outline()
    before = copy.deepcopy((case, outline))
    result = projection()(case, outline)
    assert (case, outline) == before
    result["polygon"][0][0] = 99
    assert (case, outline) == before


@pytest.mark.parametrize("problem", ["unreviewed", "wrong-image", "wrong-hash", "boolean-coordinate",
                                     "outside", "nonfinite", "too-short", "collinear", "wrong-size"])
def test_invalid_outline_cannot_be_presented_as_a_preserved_region(problem):
    case, outline = generated_outline()
    if problem == "unreviewed":
        outline["reviewed"] = False
    elif problem == "wrong-image":
        outline["image_id"] = "another-source"
    elif problem == "wrong-hash":
        outline["original_sha256"] = "b" * 64
    elif problem == "boolean-coordinate":
        outline["polygon"][0][0] = True
    elif problem == "outside":
        outline["polygon"][0][1] = 256
    elif problem == "nonfinite":
        outline["polygon"][0][0] = float("nan")
    elif problem == "too-short":
        outline["polygon"] = [[0, 0], [1, 1]]
    elif problem == "collinear":
        outline["polygon"] = [[0, 0], [1, 1], [2, 2]]
    else:
        case["original"]["width"] = 512
    with pytest.raises(context_demo.ContextTrialError):
        projection()(case, outline)
