"""Check that the anonymous Swin-T class-mean package reproduces its report and rejects altered data."""
import copy
import json

import pytest

from tests.repo._evidence import (INPUTS, assert_anonymous, assert_reproduces_and_rejects_bit_flip,
                                  replay_fixture, study_fixture, tables)

study = study_fixture(tables.SWINT_PLAN, tables.SWINT_OUTCOMES, tables.SWINT_REPORT)
replay = replay_fixture("reproduce_swint_class_mean")


def test_package_is_anonymous(study):
    assert_anonymous(study)


def test_report_reproduces_and_altered_bits_are_rejected(study, replay):
    plan, outcomes, report = study
    assert_reproduces_and_rejects_bit_flip(plan, outcomes, report, replay,
                                           context=replay.archived(plan, INPUTS), dataset="cub")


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
