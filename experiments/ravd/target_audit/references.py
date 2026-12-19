"""Bind reused models to their archived configurations, development histories and anonymous IDs."""
import csv
from pathlib import Path

from .. import train
from ..gcal_plan import read, check
from ..nine_development import variant, git

GROUPS = {
    "R00": ("modern_ft_mnv3l_bnfix", "region_uniform_val_recal"),
    "G": ("modern_ft_mnv3l_mech", "G_modern"),
    "S": ("modern_ft_mnv3l_mech", "region_sdd"),
    "V00": ("modern_ft_mnv3l_mech", "region_uniform_vfixed"),
    "D00": ("modern_ft_mnv3l_mech", "region_uniform_donor"),
    "R11": ("W2", "RegKL"), "V11": ("W2", "VFixed"), "D11": ("W2", "Donor"),
    "Gcal": ("gcal", "Gcal"), "Rc00": ("nine", "Rcal"),
}
EVIDENCE = Path("paper/ijcai2027/evidence")


def order_digest(rows):
    check([r["epoch"] for r in rows] == list(range(1, 61)), "order coverage")
    return train._json_sha256([[r[k] for k in ("order_sha256", "steps", "samples", "lr_head", "lr_encoder")]
                               for r in rows])


def match(c, record, expected):
    check(record["status"] == "completed" and record["selected_epoch"] == expected["epoch"]
          and record["config_sha256"] == train.config_sha256(c) == expected["config_sha256"]
          and record["input_sha256"] == expected["input_sha256"]
          and record["initial_state_sha256"] == expected["initial_state_sha256"], c["run_name"])


def bind(sources, returns, seeds):
    with (EVIDENCE / "models.csv").open() as f:
        models = [r for r in csv.DictReader(f) if r["selected_view"] == "1"]
    nine = read(Path("experiments/ravd/nine/frozen.json"))["runs"]
    gcal = read(returns.parent / "gcal/frozen.json")["pairs"]
    recovery = read(returns / "20261212_Stage2_CUB验证/validation_amendment.json")["diagnostics"]
    w2 = read(EVIDENCE / "inputs/stage2_report.json")["jobs"]
    ratios = read(returns / "20261209_E4机制对照启动/queue_receipt.json")["region_sdd_ratios"]
    for d, source in sources.items():
        refs = source["reuse"] = {}
        source["orders"] = {}
        for seed in seeds:
            for arm, (group, label) in GROUPS.items():
                model, = [m for m in models if (m["dataset"], m["group"], m["arm"], int(m["seed"]))
                          == (d, group, label, seed)]
                name = model["run_name"]
                check(model["view"] == "recal", name)
                if arm == "Rc00":
                    r, = [r for r in nine if r["run_name"] == name]
                    c = variant(native, "Rcal")
                    check(r["native"] == native["run_name"] and r["status"] == "completed"
                          and r["coef_a"] == c["coef_a"] and r["seed"] == seed and c["run_name"] == name, name)
                    ref = dict(epoch=r["epoch"], checkpoint_blob=r["checkpoint_blob"], server="nine",
                               config_sha256=train.config_sha256(c), input_sha256=base["input_sha256"],
                               initial_state_sha256=base["initial_state_sha256"])
                else:
                    if arm == "Gcal":
                        path = returns.parent / "gcal/verified/runs" / name
                        cfg = returns.parent / "gcal/configs" / (name + ".json")
                    else:
                        folder = ("20261208_E4_BN修正重跑/runs" if arm == "R00" else
                                  "20261210_补充实验汇总/runs/w2_tau_swap" if group == "W2" else
                                  "20261209_E4机制对照结果/runs")
                        path = returns / folder / name
                        cfg = path / "config.json"
                    c = train.validate_config(cfg)
                    rec = read(path / "run_record.json")
                    if arm == "R00":
                        native, base = c, rec
                        source["orders"][str(seed)] = order_digest(read(path / "history.json"))
                    if seed == seeds[0] and arm in ("S", "Gcal"):
                        source[arm] = dict(config=c, inputs=rec["input_sha256"])
                    owner = "S" if arm == "S" else "swap" if group == "W2" else "native"
                    inputs = dict(source[owner]["inputs"])
                    if arm in ("G", "Gcal"):
                        del inputs["region_targets_path"], inputs["gradient_scale_path"]
                    else:
                        check(c["coef_a"] == source[owner]["config"]["coef_a"], name)
                    if arm in ("D00", "D11"):
                        inputs["control_targets_path"] = rec["input_sha256"]["control_targets_path"]
                    check(rec["config_sha256"] == train.config_sha256(c) and rec["input_sha256"] == inputs
                          and rec["initial_state_sha256"] == base["initial_state_sha256"]
                          and (c["dataset"], c["seed"], c["run_name"]) == (d, seed, name)
                          and c["selection_source"] == "recal" and c["val_bn_recal"] and c["epochs"] == 60, name)
                    ref = dict(epoch=rec["selected_epoch"], **{k: rec[k] for k in
                               ("config_sha256", "input_sha256", "initial_state_sha256")})
                    if group == "W2":
                        job, = [j for j in w2 if j["run_name"] == name]
                        ref["epoch"] = job["selected_epoch"]
                    if rec["status"] == "nan":
                        diag, = [r for r in recovery if r["run_name"] == name]
                        check(group == "W2" and d == "cub" and seed == 101
                              and diag["config_sha256"] == ref["config_sha256"], name)
                        ref["server"] = "recovery"
                    else:
                        match(c, rec, ref)
                        check(order_digest(read(path / "history.json")) == source["orders"][str(seed)], name)
                    if arm == "Gcal":
                        pair, = [p for p in gcal if p["run_name"] == name]
                        check(pair["config_sha256"] == ref["config_sha256"] and pair["input_matches_G"]
                              and pair["epoch"] == ref["epoch"], name)
                    if arm == "S":
                        check(c["method"] == "region_sdd" and c["coef_a"] ==
                              ratios[d] * c["method_params"]["scale_multiplier"], "SDD calibration receipt")
                    if seed != seeds[0]:
                        check(inputs == refs[arm][str(seeds[0])]["input_sha256"], name)
                refs.setdefault(arm, {})[str(seed)] = dict(ref, name=name, model_id=model["model_id"])
        path, = returns.glob(f"20261210_补充实验汇总/runs/w3_reg_baselines/w3_reg_baselines_{d}_*class_mean_s101")
        c = train.validate_config(path / "config.json")
        rec = read(path / "run_record.json")
        check(rec["status"] == "completed" and rec["config_sha256"] == train.config_sha256(c)
              and c["method"] == "region_uniform_class_mean" and c["coef_a"] == source["native"]["coef_a"]
              and rec["input_sha256"] == dict(source["native"]["inputs"],
                  control_targets_path=rec["input_sha256"]["control_targets_path"]), "class mean")
        source["Mc"] = dict(config=c, inputs=rec["input_sha256"])


def check_server(sources, nine=Path("outputs/ravd/nine/runs"),
                 recovery=Path("/home/ET/chenhan/fyp-ravd/run/stage2_cub_recovery_20261212/runs")):
    """Require completed records absent from the local extracts before any new training."""
    for src in sources.values():
        for rows in src["reuse"].values():
            for seed, ref in rows.items():
                if "server" not in ref:
                    continue
                folder = (nine if ref["server"] == "nine" else recovery) / ref["name"]
                c = train.validate_config(folder / "config.json")
                match(c, read(folder / "run_record.json"), ref)
                check(order_digest(read(folder / "history.json")) == src["orders"][seed], ref["name"])
                if "checkpoint_blob" in ref:
                    check(git("hash-object", str(folder / "selected.pt")) == ref["checkpoint_blob"], ref["name"])
