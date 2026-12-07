"""Extraction, cross-seed consistency and byte-for-byte checks of the setup appendix."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

from tools import paper_setup_appendix as paper

DIAG = paper.RETURNS / "synthetic_D1-D3"


def write(root, rel, obj):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def config(arm, method, seed, *, ds="cub", teacher="dinov2", student="mnv3l", group="", budget="",
           a=0, b=0, params=None):
    name = "_".join(filter(None, (group, ds, teacher, student, budget, arm, f"s{seed}")))
    return dict(run_name=name, dataset=ds, seed=seed, student_backbone=paper.BACKBONES[student], method=method,
                method_params=params or {}, coef_a=a, coef_b=b, input_resolution=222, trainable_stages=3,
                epochs=37, batch_size=13, lr_head=0.0037, lr_encoder=0.00031, weight_decay=0.00019,
                drop_last=False, selection_metric="macro_recall",
                teacher_global_cache="/home/ET/private/train_global.npz")


def registration(configs, methods):
    return {"jobs": [{"train_config": c} for c in configs], "seeds": sorted({c["seed"] for c in configs}),
            "methods": {k: {"name": v, "config": {"method": v}} for k, v in methods.items()}}


def comparison(name, a, b):
    return {"name": name, "dataset": "cub", "student": "mnv3l", "a": a, "b": b}


@pytest.fixture
def bundle(tmp_path):
    seeds = [11, 23]
    v3 = []
    for s in seeds:
        v3.extend([config("G_075", "A", s),
                   config("G_050", "A", s, teacher="vitb16", student="effb0", params={"kd_weight": 0.5}),
                   config("replay", "replay", s, a=1.257812345678, b=0.1234567,
                          params={"kd_weight": 0.75, "score_type": "p%#&",
                                  "nested": {"weights_path": "/Users/private/x.bin"}})])
    v3.append(dict(config("G_075", "A", seeds[0], budget="wall"), epochs=300))
    write(tmp_path, paper.V3, registration(v3, {"main": "replay"}))

    compare = ["replay", "soft", "fixed"]
    v4 = [config(m, m, s, a=n + 0.1875, b=n * 0.3, params={"scale_multiplier": 0.375})
          for n, m in enumerate(compare) for s in (71, 83)]
    reg = registration(v4, dict(zip(("main", "comparator", "fixed_mismatch"), compare)))
    reg.update(primary_family=[comparison("primary", "replay", "soft")],
               secondary_family=[comparison("mismatch", "replay", "fixed")],
               reported=[comparison("descriptive", "replay", "soft")], validation_gate={"enabled": False},
               statistics={"h1": {"confidence": 0.987, "min_effect_pp": 0.375},
                           "h2": {"confidence": 0.975, "requires": "h1"},
                           "metric": "macro_recall", "script": "/home/ET/code/stats.py"})
    write(tmp_path, paper.V4, reg)

    index = []
    for group, arm in (("D1", "G"), ("D2", "crop_replay_hard"), ("D3", "region_sdd")):
        for s in seeds:
            c = config(arm, "A" if arm == "G" else arm, s, group="diag_" + group)
            filename = c["run_name"] + ".json"
            index.append("/home/ET/dispatch/" + filename)
            write(tmp_path, DIAG / "configs" / filename, c)
    write(tmp_path, DIAG / "diag_job_configs.json", index)

    coeffs = {}
    for i, ds in enumerate(("cub", "aircraft"), 1):
        for j, teacher in enumerate(("dinov2", "vitb16"), 1):
            kl, ce = 1.5 * i + j, 0.125 * i + 0.25 * j
            coeffs[f"{ds}/{teacher}"] = {"a_KL": kl, "a_CE": ce, "a_CE_over_a_KL": ce / kl}
            for s in seeds:
                if teacher == "dinov2":
                    group = "diag_R1"
                    c = config("crop_replay_vfixed", "crop_replay_vfixed", s, ds=ds, teacher=teacher, group=group, a=kl)
                else:
                    group = "diag_R2"
                    c = config("crop_replay_hard", "crop_replay", s, ds=ds, teacher=teacher, group=group,
                               a=ce, params={"replay_target": "hard", "scale_multiplier": 0.125})
                write(tmp_path, paper.VERSION_A / "runs" / group / c["run_name"] / "config.json", c)
            if teacher == "vitb16":
                write(tmp_path, paper.VERSION_A / "calibrations" / f"{ds}_{teacher}_crop_replay_hard.json",
                      {"seed": 19, "scale_inputs": {"dataset": ds, "batch_size": 2}, "ratio": ce / 0.125,
                       "image_ids": [["a", "b"], ["c", "d"], ["e", "f"]]})
    write(tmp_path, paper.E1_E2, {"seeds": seeds, "coefficients": coeffs})
    return tmp_path


def run_cli(root, *args):
    return subprocess.run([sys.executable, "-B", str(paper.ROOT / paper.GENERATOR),
                           "--root", str(root), *map(str, args)], capture_output=True, text=True)


def test_synthetic_sources_and_registered_axes(bundle):
    files = paper.build(bundle)
    m = json.loads(files[paper.MANIFEST])
    v3 = m["v3"]
    assert v3["job_count"] == 7
    assert [(r["teacher"], r["student"], r["kd_weight"]) for r in v3["g_weights"]] == [
        ("dinov2", "mnv3l", 0.75), ("vitb16", "effb0", 0.5)]
    by_method = {(r["teacher"], r["method"], r["recipe"]["name"]): r for r in v3["rows"]}
    assert by_method["dinov2", "A", "wall-clock"]["recipe"]["epochs"] == 300
    assert by_method["dinov2", "A", "wall-clock"]["seeds"] == [11]
    replay = by_method["dinov2", "replay", "standard"]
    assert (replay["coef_a"], replay["coef_b"]) == (1.257812345678, 0.1234567)
    assert replay["seeds"] == [11, 23]
    assert replay["method_params"] == {"kd_weight": 0.75, "score_type": "p%#&", "nested": {"weights_path": "x.bin"}}
    assert replay["recipe"] == dict(input_resolution=222, trainable_stages=3, epochs=37, batch_size=13,
                                    lr_head=0.0037, lr_encoder=0.00031, weight_decay=0.00019,
                                    selection_metric="macro_recall", drop_last=False, name="standard")

    v4 = m["v4"]
    assert (v4["job_count"], v4["seeds"], v4["methods"]["comparator"]["method"]) == (6, [71, 83], "soft")
    assert {r["method"]: (r["coef_a"], r["coef_b"]) for r in v4["rows"]} == {
        "replay": (0.1875, 0.0), "soft": (1.1875, 0.3), "fixed": (2.1875, 0.6)}
    assert {k: v[0]["name"] for k, v in v4["families"].items()} == {
        "H1": "primary", "H2": "mismatch", "Reported": "descriptive"}
    assert v4["statistics"]["h1"] == {"confidence": 0.987, "min_effect_pp": 0.375}
    assert m["diagnostics"]["job_counts"] == {"D1": 2, "D2": 2, "D3": 2}
    version = m["version_a"]
    assert version["coefficients"] == json.loads((bundle / paper.E1_E2).read_bytes())["coefficients"]
    assert version["calibrations"]["cub"] == {"seed": 19, "batches": 3, "batch_size": 2, "ratio": 5, "coef_a": 0.625}
    assert "version_c" not in m
    for rel, digest in m["sources"].items():
        assert not Path(rel).is_absolute()
        assert sha256((bundle / rel).read_bytes()).hexdigest() == digest
    assert paper.V3.as_posix() in m["sources"] and paper.E1_E2.as_posix() in m["sources"]
    assert all(files[k].startswith(paper.HEADER.encode()) for k in (paper.V3_TABLE, paper.OTHER_TABLE))
    assert f"% Source: {paper.V3.as_posix()}\n".encode() in files[paper.V3_TABLE]
    assert f"% Source: {paper.V4.as_posix()}\n".encode() in files[paper.OTHER_TABLE]
    assert f"% Source: {paper.E1_E2.as_posix()}\n".encode() in files[paper.OTHER_TABLE]
    assert b"1.25781" in files[paper.V3_TABLE] and b"p\\%\\#\\&" in files[paper.V3_TABLE]
    assert b"0.987" in files[paper.OTHER_TABLE] and b"0.625000" in files[paper.OTHER_TABLE]
    for data in files.values():
        for forbidden in (b"/Users/", b"/home/", str(bundle).encode(), rb"\pending"):
            assert forbidden not in data


@pytest.mark.parametrize("rel,method,field,value", [
    (paper.V3, "replay", "coef_a", 0.4), (paper.V3, "replay", "method_params", {}),
    (paper.V4, "soft", "coef_b", 1.25), (paper.V4, "fixed", "batch_size", 2),
])
def test_conflicting_seeds_fail_before_publication(bundle, rel, method, field, value):
    assert paper.main(["--root", str(bundle)]) == 0
    dest = bundle / paper.OUTPUT
    before = {p: p.read_bytes() for p in dest.iterdir()}
    prereg = json.loads((bundle / rel).read_bytes())
    changed = next(j["train_config"] for j in prereg["jobs"] if j["train_config"]["method"] == method)
    changed[field] = value
    write(bundle, rel, prereg)
    run = run_cli(bundle)
    assert run.returncode != 0 and "conflicting" in run.stderr and changed["run_name"] in run.stderr
    assert {p: p.read_bytes() for p in dest.iterdir()} == before


def test_check_is_read_only_and_byte_exact_for_all_outputs(bundle):
    dest = bundle / paper.OUTPUT
    assert run_cli(bundle, "--check").returncode == 1 and not dest.exists()
    assert run_cli(bundle).returncode == run_cli(bundle, "--check").returncode == 0
    v3, v4, manifest = (dest / f for f in (paper.V3_TABLE, paper.OTHER_TABLE, paper.MANIFEST))
    crlf = v3.read_bytes().replace(b"\n", b"\r\n")
    v3.write_bytes(crlf)
    v4.unlink()
    manifest.write_bytes(b"{}")
    check = run_cli(bundle, "--check")
    assert check.returncode == 1
    assert all(p.name in check.stderr for p in (v3, v4, manifest))
    assert v3.read_bytes() == crlf and not v4.exists() and manifest.read_bytes() == b"{}"

    # Rebuild cleanly, then verify --check ignores .DS_Store and catches unexpected extra files
    assert run_cli(bundle).returncode == 0
    (dest / ".DS_Store").write_bytes(b"finder metadata")
    assert run_cli(bundle, "--check").returncode == 0
    extra = dest / "stray.tex"
    extra.write_text("stray", encoding="utf-8")
    check_extra = run_cli(bundle, "--check")
    assert check_extra.returncode == 1 and "stray.tex" in check_extra.stderr


def test_external_paths_are_rejected_and_canonical_hidden_diag_is_pinned(bundle, tmp_path):
    outside_audit = tmp_path.parent / f"{tmp_path.name}_outside_audit.json"
    outside_diag = tmp_path.parent / f"{tmp_path.name}_outside_diag"
    outside_audit.write_text("{}", encoding="utf-8")
    outside_diag.mkdir(exist_ok=True)
    try:
        for flag, arg in (("--c-audit", outside_audit), ("--c-audit", "../" + outside_audit.name),
                          ("--diag-dir", outside_diag), ("--diag-dir", "../" + outside_diag.name)):
            res = run_cli(bundle, flag, arg)
            assert res.returncode == 1 and "outside the repository" in res.stderr
        assert not (bundle / paper.OUTPUT).exists()
    finally:
        outside_audit.unlink(missing_ok=True)
        if outside_diag.exists():
            outside_diag.rmdir()

    # When only hidden .D1-D3-* dirs exist, canonical .D1-D3-00ovfcks wins even over lexicographically earlier .D1-D3-000aaa
    src = bundle / DIAG
    canonical = bundle / paper.CANONICAL_HIDDEN_DIAG
    earlier = bundle / paper.RETURNS / ".D1-D3-000aaa"
    src.rename(canonical)
    earlier.mkdir(parents=True)
    (earlier / "diag_job_configs.json").write_text("[]", encoding="utf-8")
    m = json.loads(paper.build(bundle)[paper.MANIFEST])
    assert m["diagnostics"]["source_index"] == (paper.CANONICAL_HIDDEN_DIAG / "diag_job_configs.json").as_posix()


def test_report_fallback_and_inconsistent_calibration(bundle):
    for p in (bundle / paper.VERSION_A / "calibrations").glob("*.json"):
        p.unlink()
    report = paper.VERSION_A / "REPORT.md"
    rows = ["| 数据集 | 种子 | 批数 × 每批图像 | 新标定 ratio | E2 coef_a | 五项配对 |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
            "| cub | 19 | 3 × 2 | 5 | 0.625 | 一致 |", "| aircraft | 19 | 3 × 2 | 6 | 0.75 | 一致 |"]
    (bundle / report).write_text("\n".join(rows))
    m = json.loads(paper.build(bundle)[paper.MANIFEST])
    assert report.as_posix() in m["sources"]
    assert m["version_a"]["calibrations"]["aircraft"]["ratio"] == 6
    (bundle / report).write_text("\n".join(rows).replace("| 6 |", "| 7 |"))
    with pytest.raises(ValueError, match="E2 calibration"):
        paper.build(bundle)


def c_return(root):
    folder = Path("outputs/ravd/returns/version-c")
    checks = []
    for ds in ("cub", "aircraft"):
        for group, arm, ratio in (("R3", "crop_replay_deploy_176", 1.125), ("R4", "crop_replay", 2.125),
                                  ("R4", "region_uniform", 3.125)):
            checks.append({"kind": "calibration", "group": group, "dataset": ds, "arm": arm,
                           "ratio": ratio, "status": "passed"})
            for s in (11, 23):
                c = config(arm, "region_uniform" if arm == "region_uniform" else "crop_replay", s, ds=ds,
                           group="diag_" + group, a=ratio * 0.375, params={"scale_multiplier": 0.375})
                if group == "R4":
                    c.update(recipe="modern_ft", epochs=47, lr_scheduler={"name": "cosine", "T_max": 47},
                             bn_mode={"overview": "train", "crops": "eval"}, trainable_stages=0, drop_last=True)
                else:
                    c["lr_encoder"] = 0.00037
                rel = Path("runs", "diag_" + group, c["run_name"], "config.json")
                write(root, folder / rel, c)
                checks.append({"kind": "config", "path": rel.as_posix(), "status": "passed"})
    checks.append({"kind": "calibration", "group": "reference", "dataset": "cub", "arm": "crop_replay",
                   "ratio": 8, "status": "passed"})
    path = Path("outputs/ravd/analysis/audit_c.json")
    write(root, path, {"ok": True, "issues": [], "checks": checks, "return_dir": str(root / folder)})
    return path


def test_optional_c_uses_native_audit_ratios_and_returned_recipes(bundle):
    path = c_return(bundle)
    args = ("--c-audit", bundle / path)
    assert run_cli(bundle, *args).returncode == run_cli(bundle, "--check", *args).returncode == 0
    dest = bundle / paper.OUTPUT
    m = json.loads((dest / paper.MANIFEST).read_bytes())
    c = m["version_c"]
    assert len(c["calibrations"]) == 6
    assert dict(study="E4", dataset="cub", arm="crop_replay", ratio=2.125, coef_a=0.796875) in c["calibrations"]
    modern = next(r["recipe"] for r in c["rows"] if r["study"] == "E4")
    e3_rows = [r for r in c["rows"] if r["study"] == "E3"]
    assert {(r["recipe"]["lr_encoder"], tuple(r["seeds"])) for r in e3_rows} == {(0.00037, (11, 23))}
    assert (modern["epochs"], modern["lr_scheduler"], modern["bn_mode"]) == (
        47, {"name": "cosine", "T_max": 47}, {"overview": "train", "crops": "eval"})
    assert path.as_posix() in m["sources"]
    other = (dest / paper.OTHER_TABLE).read_bytes()
    assert f"% Source: {path.as_posix()}\n".encode() in other
    assert b"E4" in other and b"0.796875" in other and b"cosine" in other
    assert str(bundle).encode() not in other

    # Conflicting E3 seed recipe must raise rather than silently splitting into multiple rows
    e3_cfg_path = bundle / "outputs/ravd/returns/version-c/runs/diag_R3/diag_R3_cub_dinov2_mnv3l_crop_replay_deploy_176_s23/config.json"
    e3_cfg = json.loads(e3_cfg_path.read_bytes())
    write(bundle, e3_cfg_path.relative_to(bundle), {**e3_cfg, "lr_encoder": 0.00099})
    conflict = run_cli(bundle, *args)
    assert conflict.returncode == 1 and "conflicting" in conflict.stderr
    write(bundle, e3_cfg_path.relative_to(bundle), e3_cfg)

    audit = json.loads((bundle / path).read_bytes())
    broken = deepcopy(audit)
    broken["checks"].pop(0)
    write(bundle, path, broken)
    assert "six distinct" in run_cli(bundle, *args).stderr
    write(bundle, path, dict(audit, ok=False))
    assert "did not pass" in run_cli(bundle, *args).stderr


def test_real_repository_returns_match_published_bytes():
    if not any((paper.ROOT / path).exists() for path in (paper.V3, paper.V4, paper.E1_E2)):
        pytest.skip("Local RAVD return bundles are outside the Git distribution")
    run = run_cli(paper.ROOT, "--check")
    assert run.returncode == 0, run.stderr
    dest = paper.ROOT / paper.OUTPUT
    m = json.loads((dest / paper.MANIFEST).read_bytes())
    assert (m["v3"]["job_count"], len(m["v3"]["g_weights"]), m["v4"]["job_count"]) == (441, 7, 80)
    assert m["diagnostics"]["job_counts"] == {"D1": 100, "D2": 40, "D3": 50}
    assert len(m["version_a"]["coefficients"]) == 4
    for key in ("v3", "v4"):
        reg = json.loads((paper.ROOT / m[key]["source"]).read_bytes())
        configs = {j["train_config"]["run_name"]: j["train_config"] for j in reg["jobs"]}
        for row in m[key]["rows"]:
            budget = {"strong": "strong_", "wall-clock": "wall_"}.get(row["recipe"]["name"], "")
            prefix = f"{row['dataset']}_{row['teacher']}_{row['student']}_{budget}{row['arm']}"
            for seed in row["seeds"]:
                cfg = configs.pop(f"{prefix}_s{seed}")
                for field in ("method", "method_params", "coef_a", "coef_b", "student_backbone"):
                    assert row[field] == cfg[field]
                for field in ("input_resolution", "trainable_stages", "epochs", "batch_size",
                              "lr_head", "lr_encoder", "weight_decay"):
                    assert row["recipe"][field] == cfg[field]
        assert not configs
    for path in dest.glob("*.tex"):
        data = path.read_bytes()
        assert all(token not in data for token in (rb"\pending", b"/Users/", b"/home/"))
