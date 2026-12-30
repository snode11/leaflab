"""Check that the anonymous calibrated Cars package reproduces its report and rejects altered data."""
import copy

import pytest

from tests.repo._evidence import (assert_anonymous, assert_reproduces_and_rejects_bit_flip,
                                  replay_fixture, study_fixture, tables)

study = study_fixture(tables.CARSCAL_PLAN, tables.CARSCAL_OUTCOMES, tables.CARSCAL_REPORT)
replay = replay_fixture("reproduce_cars_calibrated")


def test_package_is_anonymous(study):
    assert_anonymous(study)


def test_report_reproduces_and_altered_bits_are_rejected(study, replay):
    assert_reproduces_and_rejects_bit_flip(*study, replay)


def test_generator_rejects_results_that_contradict_the_paper(study):
    plan, outcomes, report = study
    weight = plan["regional_weight"]["mnv3l"]
    rows, scores = tables.cars_calibrated(plan, outcomes, report, weight)
    assert len(rows) == 6 and len(scores) == 30

    altered = copy.deepcopy(outcomes)
    altered["selections"][0]["mr"] += 1e-4
    with pytest.raises(ValueError, match="paired difference"):
        tables.cars_calibrated(plan, altered, report, weight)
    flipped = copy.deepcopy(report)
    unresolved = next(r for r in flipped["family"] if r["decision"] == "unresolved")
    unresolved["decision"] = "positive"
    with pytest.raises(ValueError, match="disagrees with q"):
        tables.cars_calibrated(plan, outcomes, flipped, weight)
    passing = copy.deepcopy(report)
    passing["both_tests"]["cars_mnv3l"].update(class_mean="positive", both=True)
    passing["passed"] = 1
    with pytest.raises(ValueError, match="six pairs"):
        tables.cars_calibrated(plan, outcomes, passing, weight)
    with pytest.raises(ValueError, match="regional coefficient"):
        tables.cars_calibrated(plan, outcomes, report, weight + 0.1)
