"""Check that the anonymous Swin-T class-mean package reproduces its report and rejects altered data."""
import copy
import json
from pathlib import Path
import sys

import pytest

if not (Path(__file__).resolve().parents[2] / "paper").is_dir():
    pytest.skip("requires the local paper/ checkout", allow_module_level=True)

from tools import paper_analysis_tables as tables

EVIDENCE = tables.REPO / "paper/ijcai2027/evidence"
INPUTS = EVIDENCE / "inputs"


@pytest.fixture(scope="module")
def study():
    return [json.loads((tables.REPO / p).read_bytes())
            for p in (tables.SWINT_PLAN, tables.SWINT_OUTCOMES, tables.SWINT_REPORT)]


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(EVIDENCE))
    import reproduce_swint_class_mean
    yield reproduce_swint_class_mean
    sys.modules.pop("reproduce_swint_class_mean", None)


def test_package_is_anonymous(study):
    text = json.dumps(study)
    assert "/home/" not in text and "/Users/" not in text and "sha256" not in text


def test_report_reproduces_and_altered_bits_are_rejected(study, replay):
    plan, outcomes, report = study
    archive = replay.archived(plan, INPUTS)
    assert replay.analyze(plan, outcomes, archive) == report
    altered = copy.deepcopy(outcomes)
    row = altered["datasets"]["cub"]["selections"][0]
    row["bits"] = ("0" if row["bits"][0] == "1" else "1") + row["bits"][1:]
    with pytest.raises(ValueError, match="selection cub"):
        replay.analyze(plan, altered, archive)


def test_generator_rejects_inconsistent_recalls_and_decisions(study):
    plan, outcomes, report = study
    altered = copy.deepcopy(outcomes)
    altered["datasets"]["aircraft"]["selections"][0]["mr"] += 1e-4
    with pytest.raises(ValueError, match="paired difference"):
        tables.swint_arm_scores(plan, altered, report)
    flipped = copy.deepcopy(report)
    flipped["families"]["native"][0]["decision"] = "positive"
    with pytest.raises(ValueError, match="disagrees with q"):
        tables.swint_class_mean(flipped)


def test_calibration_change_reproduces_and_generator_rejects_altered_means(study, replay):
    import swint_calibration_change as post_hoc
    plan, outcomes, report = study
    change = json.loads((tables.REPO / tables.SWINT_CHANGE).read_bytes())
    assert post_hoc.analyze(plan, outcomes, report, replay.archived(plan, INPUTS)) == change
    scores = tables.swint_arm_scores(plan, outcomes, report)
    rows = tables.swint_calibration_change(change, scores)
    for d in ("Cub", "Air"):
        shift = {k: rows[f"Swin{d}{k}"]["mean_pp"] for k in ("BaseShift", "AlignShift", "NetShift")}
        assert shift["NetShift"] == pytest.approx(shift["AlignShift"] - shift["BaseShift"])
    altered = copy.deepcopy(change)
    altered["contrasts"][0]["mean_pp"] += .01
    with pytest.raises(ValueError, match="disagrees with the recalls"):
        tables.swint_calibration_change(altered, scores)


def test_generator_requires_four_class_mean_wins(study):
    audit = json.loads((INPUTS / "audit_report.json").read_bytes())
    cars = json.loads((INPUTS / "cars_calibrated_report.json").read_bytes())
    tables.require_class_mean_wins(audit, study[2], cars)
    altered = copy.deepcopy(cars)
    next(r for r in altered["family"] if (r["left"], r["right"]) == ("Mc", "Gc"))["decision"] = "unresolved"
    with pytest.raises(ValueError, match="four of six"):
        tables.require_class_mean_wins(audit, study[2], altered)
