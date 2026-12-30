"""Shared loaders, anonymity checks and bit-tampering helpers for study evidence tests."""
import copy
import importlib
import json
from pathlib import Path
import sys

import pytest

if not (Path(__file__).resolve().parents[2] / "paper").is_dir():
    pytest.skip("requires the local paper/ checkout", allow_module_level=True)

from tools import paper_analysis_tables as tables

EVIDENCE = tables.REPO / "paper/ijcai2027/evidence"
INPUTS = EVIDENCE / "inputs"


def study_fixture(*paths):
    @pytest.fixture(scope="module")
    def study():
        return [json.loads((tables.REPO / p).read_bytes()) for p in paths]
    return study


def replay_fixture(module_name):
    @pytest.fixture
    def replay(monkeypatch):
        monkeypatch.syspath_prepend(str(EVIDENCE))
        yield importlib.import_module(module_name)
        sys.modules.pop(module_name, None)
    return replay


def assert_anonymous(items, *, ascii_only=False):
    text = json.dumps(items)
    if ascii_only:
        assert text.isascii()
    assert "/home/" not in text and "/Users/" not in text and "sha256" not in text


def flip_first_bit(outcomes, dataset=None):
    altered = copy.deepcopy(outcomes)
    row = (altered["datasets"][dataset] if dataset else altered)["selections"][0]
    row["bits"] = ("0" if row["bits"][0] == "1" else "1") + row["bits"][1:]
    return altered


def assert_reproduces_and_rejects_bit_flip(plan, outcomes, report, replay, *, context=INPUTS, dataset=None):
    assert replay.analyze(plan, outcomes, context) == report
    match = f"selection {dataset}" if dataset else "selection"
    with pytest.raises(ValueError, match=match):
        replay.analyze(plan, flip_first_bit(outcomes, dataset), context)
