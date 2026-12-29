"""Check that the paired target audit tolerates rounding only in its per-seed values."""
import copy
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "paper/ijcai2027/evidence"
if not EVIDENCE.is_dir():
    pytest.skip("requires the local paper/ checkout", allow_module_level=True)


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(EVIDENCE))
    import reproduce_audit
    return reproduce_audit


@pytest.fixture
def reports():
    report = json.loads((EVIDENCE / "inputs/audit_report.json").read_bytes())
    return report, copy.deepcopy(report)


def seed_values(report):
    family = next(iter(report["families"].values()))
    return report["datasets"]["cub"]["absolute_mr_percent"]["G"], family[0]["per_seed_pp"]


@pytest.mark.parametrize("field", [0, 1])
def test_per_seed_values_allow_only_rounding(replay, reports, field):
    stored, fresh = reports
    values = seed_values(fresh)[field]
    original = values[0]
    values[0] = original + 1e-12
    replay.require_match(stored, fresh)
    for changed in (original + 1e-8, float("nan")):
        values[0] = changed
        with pytest.raises(ValueError, match="audit report differs"):
            replay.require_match(stored, fresh)
    values[0] = original
    values.pop()
    with pytest.raises(ValueError, match="audit report differs"):
        replay.require_match(stored, fresh)


@pytest.mark.parametrize("field", ["mean_pp", "p", "q", "by", "holm", "ci95_pp", "decision"])
def test_statistics_must_match_exactly(replay, reports, field):
    stored, fresh = reports
    row = next(iter(fresh["families"].values()))[0]
    if field == "decision":
        row[field] = "changed"
    elif field == "ci95_pp":
        row[field][0] += 1e-12
    else:
        row[field] += 1e-12
    with pytest.raises(ValueError, match="audit report differs"):
        replay.require_match(stored, fresh)
