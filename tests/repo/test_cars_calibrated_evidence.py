"""Check that the anonymous calibrated Cars package reproduces its report and rejects altered data."""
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
            for p in (tables.CARSCAL_PLAN, tables.CARSCAL_OUTCOMES, tables.CARSCAL_REPORT)]


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(EVIDENCE))
    import reproduce_cars_calibrated
    yield reproduce_cars_calibrated
    sys.modules.pop("reproduce_cars_calibrated", None)


def test_package_is_anonymous(study):
    text = json.dumps(study)
    assert "/home/" not in text and "/Users/" not in text and "sha256" not in text


def test_report_reproduces_and_altered_bits_are_rejected(study, replay):
    plan, outcomes, report = study
    assert replay.analyze(plan, outcomes, INPUTS) == report
    altered = copy.deepcopy(outcomes)
    row = altered["selections"][0]
    row["bits"] = ("0" if row["bits"][0] == "1" else "1") + row["bits"][1:]
    with pytest.raises(ValueError, match="selection"):
        replay.analyze(plan, altered, INPUTS)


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
