"""Check the anonymous class-prior replay against the archive and corrupted inputs."""
import copy
from pathlib import Path

import pytest

EVIDENCE = Path(__file__).resolve().parents[2] / "paper/ijcai2027/evidence"
if not EVIDENCE.is_dir():
    pytest.skip("requires the local paper/ checkout", allow_module_level=True)

pytestmark = pytest.mark.xdist_group("prior_evidence")


@pytest.fixture(scope="module")
def replay():
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(EVIDENCE))
        import reproduce_prior
        yield reproduce_prior


@pytest.fixture(scope="module")
def study(replay):
    freeze = replay.read("inputs/prior_freeze.json")
    report = replay.read("inputs/prior_report.json")
    protocol = replay.read("protocol.json")["prior"]
    return freeze, protocol, report, replay.plan(freeze, protocol)


@pytest.fixture(scope="module")
def computed(replay, study):
    results, ties, _ = replay.recompute(*study)
    return results, ties, study[0]["statistics"]["n_boot"]


def test_prior_reproduces(replay, study, computed):
    results, ties, _ = computed
    assert set(ties) == {f"P{i:02d}" for i in range(1, 7)}
    assert results.keys() - ties.keys() == {f"D{i:02d}" for i in range(1, 16)}
    replay.verify(study[2], *computed)


def test_changed_decision(replay, study, computed):
    altered = copy.deepcopy(study[2])
    altered["primary"][0]["decision"] = "difference"
    with pytest.raises(ValueError, match="P01 decision"):
        replay.verify(altered, *computed)


@pytest.mark.parametrize("change", ["bit", "seed"])
def test_changed_image_outcomes(replay, study, monkeypatch, change):
    original = replay.rows
    model = next(r for r in original("models.csv") if r["study"] == "prior" and r["dataset"] == "cub"
                 and r["arm"] == "ClassMeanPerm" and r["seed"] == "211")

    def altered(filename):
        for row in original(filename):
            if row.get("model_id") == model["model_id"]:
                if change == "seed" and filename == "models.csv":
                    continue
                if change == "bit" and filename == "correctness.csv":
                    bits = row["correct_bits"]
                    row["correct_bits"] = ("1" if bits[0] == "0" else "0") + bits[1:]
            yield row

    monkeypatch.setattr(replay, "rows", altered)
    with pytest.raises(ValueError) as error:
        replay.load_outcomes(*study)
    if change == "bit":
        assert f"Macro recall mismatch {model['model_id']}" in str(error.value)
    else:
        for key in ("P01", "P02", "D03"):
            assert f"{key} cub ClassMeanPerm missing seeds [211]" in str(error.value)


def test_equivalence_requires_strict_interior_and_no_rejection(replay):
    bounds = [-.5, .5]
    row = dict(q_bh=.05, ci90_pp=[-.49, .49])
    assert replay.decision(row, bounds) == "difference"
    row["q_bh"] = .051
    assert replay.decision(row, bounds) == "practical_equivalence"
    for interval in ([-.5, .49], [-.49, .5]):
        row["ci90_pp"] = interval
        assert replay.decision(row, bounds) == "unresolved"


def test_tail_and_interval_limits(replay, study, computed):
    results, ties, n_boot = computed
    altered = copy.deepcopy(study[2])
    row = altered["primary"][0]
    row["p_two_sided"] = (round(results["P01"]["p_two_sided"] * (n_boot + 1)) + ties["P01"] + 1) / (n_boot + 1)
    with pytest.raises(ValueError, match="P01 p_two_sided"):
        replay.verify(altered, *computed)
    altered = copy.deepcopy(study[2])
    altered["secondary"][0]["ci95_pp"][0] += 2e-9
    with pytest.raises(ValueError, match="D01 ci95_pp"):
        replay.verify(altered, *computed)
