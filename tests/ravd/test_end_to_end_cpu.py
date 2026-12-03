"""CPU integration using a synthetic CUB-format catalog and two small neural networks."""
import hashlib
import json

import numpy as np
from PIL import Image
import torch

from experiments.ravd import configs, cub_dev, evaluate, jobs, report, selection, teacher_pipeline, train, weight_tables
from experiments.ravd.data import splits
from tests.ravd.test_train import StubStudent


def put_json(path, value):
    path.write_text(json.dumps(value, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    return path


def get_json(path):
    return json.loads(path.read_bytes())


def make_cub_manifest(root):
    catalog = root / "CUB_200_2011"
    images = catalog / "images"
    images.mkdir(parents=True)
    metadata = {name: [] for name in ("images.txt", "image_class_labels.txt", "train_test_split.txt")}
    rng = np.random.default_rng(3401)
    for label in range(2):
        ids = list(range(1 + 17 * label, 18 + 17 * label))
        for rank, idx in enumerate(sorted(ids, key=lambda i: splits.key("cub", str(i)))):
            # Each held-out fold has both concordant and discordant class signals.
            sign = (2 * label - 1) * (1 if rank < 12 else -1)
            pixels = rng.integers(0, 256, size=(22, 28, 3), dtype=np.uint8)
            pixels[:, :, 0] = 125 + sign * (42 + idx % 9) + np.arange(28) - 14
            Image.fromarray(pixels).save(images / f"{idx}.png")
            metadata["images.txt"].append(f"{idx} {idx}.png")
            metadata["image_class_labels.txt"].append(f"{idx} {label + 1}")
            metadata["train_test_split.txt"].append(f"{idx} 1")
    for name, lines in metadata.items():
        (catalog / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    (catalog / "classes.txt").write_text("1 first\n2 second\n", encoding="utf-8")
    expected = dict(num_classes=2, official_train=34, official_test=0, train=30, val=4,
                    test=0, val_per_class=2)
    manifest = splits.build_manifest("cub", root, per_class=2, expected=expected)
    assert manifest["fold_counts"] == [6] * 5
    return put_json(root / "cub.json", manifest)


class MeanRedEncoder(torch.nn.Module):
    def forward_features(self, pixels):
        return {"x_norm_clstoken": pixels[:, :1].mean(dim=(-1, -2))}


def make_teacher_bundle(root):
    manifest = make_cub_manifest(root)
    teacher_dir = root / "teacher" / "cub"
    table_dir = root / "weights" / "cub"
    encoder_hash = hashlib.sha256(b"synthetic mean red channel v1").hexdigest()
    metrics = teacher_pipeline.run_pipeline(manifest, root, teacher_dir, encoder=MeanRedEncoder(),
                                            encoder_sha256=encoder_hash, device="cpu",
                                            batch_size=4, num_workers=0, teacher_size=224)
    assert metrics["N_train"] == 30 and metrics["N_val"] == 4
    assert len(metrics["tau"]) == 5 and np.isfinite(metrics["tau"]).all()
    assert all((teacher_dir / name).is_file() for name in metrics["artifact_sha256"])
    weight_tables.generate_weight_tables(teacher_dir, manifest, table_dir, [.5, 1, 2])
    index = get_json(table_dir / "index.json")
    for gamma in (.5, 1, 2):
        assert any(row["filename"] == f"bw_tc_g{gamma:g}.npz" for row in index["tables"])
    return manifest, teacher_dir, table_dir


def make_paths(root, manifest, teacher_dir, table_dir):
    state = root / "synthetic_encoder.pt"
    torch.save({"weight": torch.arange(12, dtype=torch.float32).reshape(4, 3) / 12,
                "bias": torch.zeros(4)}, state)
    entry = dict(manifest_path=str(manifest), image_root=str(root), weights_dir=str(table_dir),
                 formal_head_path=str(teacher_dir / "formal_head.npz"),
                 teacher_view_cache=str(teacher_dir / "train_views.npz"),
                 teacher_global_cache=str(teacher_dir / "train_global.npz"),
                 teacher_report_path=str(teacher_dir / "teacher_report.json"),
                 pretrained_state_path={"mobilenet_v3_small": str(state)})
    return put_json(root / "paths.json", {"schema": "ravd_paths_v1", "datasets": {"cub": entry}})


def test_cpu_from_images_to_validation_report(tmp_path):
    manifest, teacher_dir, table_dir = make_teacher_bundle(tmp_path)
    p = make_paths(tmp_path, manifest, teacher_dir, table_dir)
    paths = configs.load_paths(p)
    runs = tmp_path / "runs"
    tau = get_json(teacher_dir / "teacher_report.json")["formal_raw_temperature"]
    ferkd = dict(lower=.15, calib_upper=.30, upper=.95, apply_to="local", denominator="kept",
                 score_type="true", epsilon=.1, score_T=tau)
    methods = [
        ("L", "L", {}, None), ("A", "A", {}, None), ("B", "B", {}, None),
        ("Vmean", "Vmean", {}, None), ("Vfixed", "Vfixed", {}, None),
        ("B_w", "weighted", {}, "bw_tc_g1.npz"), ("Wraw", "weighted", {}, "wraw_match_g1.npz"),
        ("B_oof", "B", {}, None), ("Wm", "weighted", {}, "wm_tc_g1.npz"),
        ("Ws", "weighted", {}, "ws_tc_g1.npz"),
        ("DKD", "dkd", dict(alpha=1, beta=2, target_mode="image_label", warmup_epochs=1), None),
        ("LS", "ls", {"kd_weight": 3}, None), ("FerKD", "ferkd", ferkd, None),
        ("SDD", "sdd", {"weight_mode": "label"}, None),
    ]
    candidates = {"A": {}, "B": {}}
    for group, method, params, table in methods:
        for seed in ((17, 29, 43) if group in candidates else (17,)):
            overrides = {"view_target_logits_path": str(teacher_dir / "oof_view_logits.npz")} if group == "B_oof" else {}
            base = configs.base_config(paths, "cub", "mobilenet_v3_small", seed, group, runs,
                                       epochs=1, batch_size=16, **overrides)
            config = configs.method_config(base, method, params, 0 if method in ("L", "A") else .5, table)
            record = train.run_training(config, device="cpu", num_workers=0, student_factory=StubStudent)
            run = runs / config["run_name"]
            assert record["status"] == "completed" and record["selected_epoch"] == 1
            assert record["config_sha256"] == train.config_sha256(config)
            assert get_json(run / "run_record.json")["input_sha256"]["manifest_path"] == train.file_sha256(manifest)
            epoch, = get_json(run / "history.json")
            assert epoch["steps"] == 2 and epoch["samples"] == 30
            assert np.isfinite(list(epoch["loss_components"].values())).all()
            assert (run / "config.json").is_file() and (run / "last.pt").is_file()
            assert (run / "selected.pt").is_file() and (run / "val_predictions_selected.npz").is_file()
            if group in candidates:
                candidates[group][str(seed)] = run.name
            if group == "B_oof":
                assert record["input_sha256"]["view_target_logits_path"] == train.file_sha256(teacher_dir / "oof_view_logits.npz")
                metrics = evaluate.evaluate_checkpoint(config, run / "selected.pt", "val", device="cpu",
                                                       num_workers=0, student_factory=StubStudent)
                assert metrics == epoch["val_metrics"] == get_json(run / "val_metrics_selected.json")

    spec = dict(schema="ravd_selection_v1", stage="synthetic", seeds=[17, 29, 43],
                manifest_path=str(manifest), output_dir=str(runs), order=list(candidates), candidates=candidates)
    choice = selection.select(put_json(tmp_path / "select.json", spec))
    assert choice["chosen"] in candidates and len(choice["runs"]) == 6
    assert get_json(runs / "_selection/synthetic.json") == choice

    report_runs = {g: {s: str(runs / name) for s, name in seeds.items()} for g, seeds in candidates.items()}
    report_spec = dict(schema="ravd_report_v1", dataset="cub", split="val", manifest_path=str(manifest),
                       runs=report_runs, primary_family=[["B", "A"]], clusters=None, n_boot=10000,
                       rng_seed=20261210, alpha=.05, tost_margin=.5)
    report_dir = tmp_path / "report"
    summary = report.generate_report(put_json(tmp_path / "report_spec.json", report_spec), report_dir)
    assert get_json(report_dir / "report.json")["manifest_sha256"] == train.file_sha256(manifest)
    assert summary["provenance"] and (report_dir / "tables.md").stat().st_size > 0
    with np.load(report_dir / "bootstrap.npz", allow_pickle=False) as boot:
        assert boot["distributions"].shape == (1, 10000)

    queue_dir = tmp_path / "queue"
    assert cub_dev.main(["step1", "--paths", str(p), "--out", str(queue_dir), "--gpus", "0",
                         "--per-gpu", "1", "--gpu-hour-budget", "0", "--num-workers", "0"]) == 0
    queue = jobs.load_queue(queue_dir / "cub_step1.json")
    assert len(queue.jobs) == 18 and queue.gpu_hour_budget == 0
