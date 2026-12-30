"""Check that the anonymous crop-replay class-mean package reproduces its report and rejects altered data."""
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
    return [json.loads((tables.REPO / p).read_bytes()) for p in (
        tables.CROPMEAN_PLAN, tables.CROPMEAN_OUTCOMES, tables.CROPMEAN_REPORT, tables.TRAINING_SETTINGS)]


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(EVIDENCE))
    import reproduce_replay_class_mean
    yield reproduce_replay_class_mean
    sys.modules.pop("reproduce_replay_class_mean", None)


def test_package_is_anonymous(study):
    text = json.dumps(study[:3])
    assert text.isascii()
    assert "/home/" not in text and "/Users/" not in text and "sha256" not in text


def test_report_reproduces_and_altered_bits_are_rejected(study, replay):
    plan, outcomes, report, _ = study
    assert replay.analyze(plan, outcomes, INPUTS) == report
    altered = copy.deepcopy(outcomes)
    row = altered["selections"][0]
    row["bits"] = ("0" if row["bits"][0] == "1" else "1") + row["bits"][1:]
    with pytest.raises(ValueError, match="selection"):
        replay.analyze(plan, altered, INPUTS)


def test_table_reports_every_registered_statistic(study):
    report = study[2]
    text = tables.build_replay_class_mean_table(report, [tables.CROPMEAN_REPORT])
    assert "Primary family (6 tests)" in text and "Secondary family (4 tests)" in text
    for r in (r for family in report["families"].values() for r in family):
        cells = [tables._fmt_ci(r["ci95_pp"]), tables._fmt_ci(r["ci90_pp"]), f"{r['wins']}/5",
                 *(f"{r[k]:.5f}" for k in ("p", "q", "by", "holm")), r["decision"]]
        assert " & ".join(cells) in text


def test_generator_rejects_results_that_contradict_the_paper(study):
    plan, outcomes, report, settings = study
    rows, scores = tables.replay_class_mean(plan, outcomes, report, settings)
    assert len(rows) == 10 and len(scores) == 20

    altered = copy.deepcopy(outcomes)
    altered["selections"][0]["mr"] += 1e-4
    with pytest.raises(ValueError, match="disagree with the report"):
        tables.replay_class_mean(plan, altered, report, settings)
    shifted = copy.deepcopy(report)
    shifted["families"]["primary"][0]["per_seed_pp"][0] += 1e-4
    with pytest.raises(ValueError, match="paired difference"):
        tables.replay_class_mean(plan, outcomes, shifted, settings)
    flipped = copy.deepcopy(report)
    next(r for r in flipped["families"]["secondary"] if r["decision"] == "unresolved")["decision"] = "positive"
    with pytest.raises(ValueError, match="disagrees with q"):
        tables.replay_class_mean(plan, outcomes, flipped, settings)
    resolved = copy.deepcopy(report)
    next(r for r in resolved["families"]["secondary"] if r["decision"] == "unresolved").update(q=.04, decision="positive")
    with pytest.raises(ValueError, match="contradict the text"):
        tables.replay_class_mean(plan, outcomes, resolved, settings)
    weights = copy.deepcopy(plan)
    weights["regional_weight"]["swint"] += .1
    with pytest.raises(ValueError, match="crop-replay coefficient"):
        tables.replay_class_mean(weights, outcomes, report, settings)
