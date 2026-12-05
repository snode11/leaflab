"""Exercise Step 3 commands through argv and their on-disk products."""
import json

import numpy as np
import pytest

from analysis.ravd_step3.__main__ import main
from .fixtures import Case


def test_collect_writes_inventory_and_identifies_missing_prediction(tmp_path):
    case = Case(tmp_path)
    out = tmp_path / "products"
    argv = ["collect", *case.common, "--out-dir", str(out)]
    assert main(argv) == 0
    product = out / "collect.json"
    inventory = json.loads(product.read_bytes())["result"]
    assert inventory["complete"]
    assert set(inventory["runs"]) == set(case.configs)

    name = next(iter(case.configs))
    missing = case.directory(name) / "val_predictions_selected.npz"
    missing.unlink()
    assert main(argv) != 0
    inventory = json.loads(product.read_bytes())["result"]
    assert not inventory["complete"]
    assert inventory["missing"] == [name]
    assert str(missing) in inventory["issues"][name]["reason"]


def _macro_recall(path):
    with np.load(path) as prediction:
        labels = prediction["labels"]
        chosen = prediction["fused_probs"].argmax(axis=1)
    return np.mean([(chosen[labels == label] == label).mean() for label in np.unique(labels)])


def test_stop_rule_matches_hand_calculated_paired_macro_recall(tmp_path):
    case = Case(tmp_path, n_val=4)
    recalls = {"cub": {}, "aircraft": {}}
    for name, cfg in case.configs.items():
        dataset, seed, method = cfg["dataset"], cfg["seed"], cfg["method"]
        if (dataset, seed, method) == ("cub", 101, case.main):
            # Only class 0 is correct (two of four images, one of three classes).
            case.prediction(cfg, [True, True, False, False])
        if (dataset, seed, method) == ("aircraft", 307, "crop_replay"):
            case.prediction(cfg, True)
        recalls[dataset].setdefault(seed, {})[method] = _macro_recall(
            case.directory(name) / "val_predictions_selected.npz"
        )

    assert main(["stop-rule", *case.common]) == 0
    result = json.loads((case.out / "stop-rule.json").read_bytes())["result"]
    for dataset, by_seed in recalls.items():
        seeds = sorted(by_seed)
        differences = [100 * (by_seed[s][case.main] - by_seed[s]["crop_replay"]) for s in seeds]
        row = result["datasets"][dataset]
        assert row["seed_ids"] == seeds
        assert row["per_seed_pp"] == pytest.approx(differences)
        assert row["mean_pp"] == pytest.approx(np.mean(differences))
        assert np.mean(differences) > 0
    assert result["decision"] == "proceed"


def test_validation_report_includes_h3_when_zero_mean_stops_the_matrix(tmp_path):
    case = Case(tmp_path, full=True)
    for name, cfg in case.configs.items():
        if name.startswith("cub_dinov2_mnv3l_"):
            if cfg["method"] == case.main:
                case.prediction(cfg, cfg["seed"] == 101)
            elif cfg["method"] == "crop_replay":
                case.prediction(cfg, cfg["seed"] == 211)
        if cfg["dataset"] == "aircraft" and cfg["method"] == "region_entropy_gate":
            case.prediction(cfg, True)

    assert main(["collect", *case.common]) == 0
    assert main(["stop-rule", *case.common]) == 0
    stop = json.loads((case.out / "stop-rule.json").read_bytes())["result"]
    assert stop["datasets"]["cub"]["per_seed_pp"] == [100, -100, 0, 0, 0]
    assert stop["datasets"]["cub"]["mean_pp"] == 0
    assert stop["datasets"]["aircraft"]["mean_pp"] == 100
    assert stop["decision"] == "stop"

    assert main(["h3", "--split", "val", *case.common]) == 0
    h3 = json.loads((case.out / "h3-val.json").read_bytes())
    assert h3["split"] == "val"
    datasets = h3["result"]["datasets"]
    # CUB's DINOv2 gain is 20 pp versus ViT's 100 pp. Only Aircraft gains from gating.
    for dataset, did, gate in [("cub", -80, 0), ("aircraft", 0, 100)]:
        assert datasets[dataset]["difference_in_differences"]["point_pp"] == did
        assert datasets[dataset]["entropy_minus_uniform"]["point_pp"] == gate

    assert main(["report", "--split", "val", *case.common]) == 0
    report = (case.out / "report-val.md").read_text(encoding="utf-8")
    assert "| cub |" in report
    assert "| aircraft |" in report
    assert "](h3-val.json)" in report


@pytest.mark.parametrize("argv", [
    ["generate-test", "--device", "cpu", "--num-workers", "0"],
    ["confirm"],
    ["h3", "--split", "test"],
    ["mechanism", "--split", "test", "--device", "cpu", "--num-workers", "0"],
    ["report", "--split", "test"],
], ids=lambda argv: argv[0])
def test_test_commands_refuse_missing_authorization(tmp_path, capsys, argv):
    case = Case(tmp_path)
    case.authorize()
    assert main([*argv, *case.common]) != 0
    assert "test requires --frozen and --unlock" in capsys.readouterr().err
    assert not list(tmp_path.rglob("test_predictions_selected.npz"))
