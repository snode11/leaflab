"""Prospective analysis plan. Only development configurations and validation receipts enter the freeze."""
from pathlib import Path

from ..gcal_plan import check, read

HERE = Path(__file__).resolve().parent
WORK = Path("outputs/ravd/target_audit")
SEEDS = [101, 211, 307, 401, 503]
DATASETS = ["cub", "aircraft"]
CELLS = ("00", "10", "01", "11")
# First bit changes teacher temperature, second bit changes the loss coefficient.
ARMS = ["G", "Gcal", "S", "SV", "SM", "SD", "Sc", "S9", "Vr", "Dr", "Dm", "Mc"] + [
    base + cell for base in ("R", "V", "D", "Rc") for cell in CELLS]


REUSED = ("G", "Gcal", "R00", "V00", "D00", "Rc00", "R11", "V11", "D11", "S")
NEW = [a for a in ARMS if a not in REUSED]


def contrasts():
    families = {}
    for family, pairs in {
        "sdd": [("S", "G"), ("S", "SV"), ("SV", "G"), ("SM", "G"), ("SM", "S"),
                ("SD", "G"), ("S", "SD"), ("Sc", "Gcal"), ("S9", "G"), ("S", "S9"), ("SM", "S9")],
        "calibrated_mean": [("Mc", "Gcal"), ("Rc00", "Mc")],
        "assignment": [("Vr", "G"), ("R00", "Vr"), ("Vr", "V00"), ("Dr", "G"), ("R00", "Dr"),
                       ("Dr", "D00"), ("Dm", "G"), ("R00", "Dm"), ("Dm", "Dr")],
    }.items():
        families[family] = {a + "-" + b: {a: 1, b: -1} for a, b in pairs}
    families.update(recipe={}, recipe_controls={})
    for a in ("R", "V", "D", "Rc"):
        recipe = families["recipe" if a in ("R", "Rc") else "recipe_controls"]
        ref = "Gcal" if a == "Rc" else "G"
        for cell in CELLS:
            recipe[a + cell + "-" + ref] = {a + cell: 1, ref: -1}
        for end, start in (("10", "00"), ("01", "00")):
            recipe[a + end + "-" + a + start] = {a + end: 1, a + start: -1}
        recipe[a + "_interaction"] = {a + "11": 1, a + "10": -1, a + "01": -1, a + "00": 1}
    return families


def plan(sources):
    return dict(
        datasets=DATASETS, seeds=SEEDS, arms=ARMS, families=contrasts(),
        student="MobileNetV3-Large 352, DINOv2-B/14, modern_ft, 60 epochs, center-crop global view",
        selection="Earliest maximum recalibrated validation macro recall. Two native R seed-101 repeats "
                  "must match all raw and recalibrated validation metrics for 60 epochs and selection. "
                  "Exclude both from test. Publish and verify selections before official inference.",
        disclosure="The main and follow-up results, including both endpoints of the joint swap, were "
                   "visible at design. Archived rows are reused. New adjustments apply only within this "
                   "study and do not replace the original decisions. V and D are secondary controls.",
        reuse={d: {arm: {seed: [row["model_id"], row["epoch"]] for seed, row in s["reuse"][arm].items()}
                   for arm in REUSED} for d, s in sources.items()},
        new_arms=NEW,
        settings={d: dict(native_lambda=s["native"]["coef_a"], swap_lambda=s["swap"]["coef_a"],
                          swap_tau=s["swap_tau"], sdd_lambda=s["S"]["config"]["coef_a"],
                          sdd_kd_weight=s["native"]["config"]["method_params"]["kd_weight"]) for d, s in sources.items()},
        interventions={
            "S": "Archived RegSDD. Preserve the complete global objective and add the separately calibrated "
                 "weighted nine-site loss with fold temperatures. Double local weight when correctness "
                 "differs between receiver full-frame overview and assigned local target.",
            "SV": "Fixed image-ID cycle on native fold-temperature targets before flips.",
            "SD": "Fixed same-class cross-fold donor supplies the nine local S targets.",
            "SM": "Broadcast mean of all same-class cross-fold S crop distributions. All S arms keep the "
                  "receiver overview for weighting except Sc. Recompute the gate on each assigned target.",
            "S9": "Repeat receiver global teacher distribution as each local S target.",
            "Sc": "Aligned S with Gcal center logits for both the global term and correctness gate.",
            "Mc": "Native cross-fold ClassMean and lambda with the same calibrated global term as Gcal.",
            "recipe": "R aligned, V fixed cycle, D fixed donor, Rc aligned with Gcal global target. "
                      "First bit 0 native fold temperatures, 1 fixed override. Second bit 0 native lambda, "
                      "1 swapped lambda. Change lambda on the entire regional term. No gradient refit.",
            "Vr": "Native V with an independent deterministic nine-cycle per seed and image, before flipping.",
            "Dr": "Native D with cross-fold same-class donor redrawn per seed and receiver by salted hash.",
            "Dm": "Nearest cross-fold same-class donor by absolute gap in mean of nine max KD probabilities "
                  "computed in float64 from stored float32 targets. Break ties by the Dr key. Record mean "
                  "absolute gaps for fixed, redrawn and matched donors. Reuse allowed.",
        },
        statistics=dict(root=20270417, draws=20000, alpha=0.05,
                        sampling="Dataset order as listed, SeedSequence.spawn then one uint64 per child. "
                                 "Paired seed and class-stratified photo bootstrap shared across all arms. "
                                 "Use the integer macro-recall grid and linear 95% and 90% percentile intervals.",
                        testing="Two-sided p=(1+count(abs(draw-point)>=abs(point)))/(draws+1). "
                                "BH within each listed family across BOTH datasets, BY and Holm sensitivity. "
                                "Report all rows. q<=0.05 determines direction, otherwise unresolved. "
                                "No equivalence claims. Positive interaction means larger temperature-swap "
                                "effect at swapped weight. Swaps run in opposite directions across datasets."),
        interpretation="Report external reference inflation only for S>SV and SV<G. Require SM>G to claim "
                       "a position-free gain, and Sc>Gcal for a matched gain. No extrapolation to full SDD. "
                       "Redraw intervals include joint training and mapping variability, not isolated variance. "
                       "Dm tests one confidence summary, not occlusion. No independent attribution to J alone.",
        failure="Require all five seeds for every arm on both datasets. Stop on anchor drift, missing, "
                "nonfinite or failed jobs. No substitution or tuning. Pool OOM retries only per policy.")


def load():
    sources, registered = read(HERE / "sources.json"), read(HERE / "plan.json")
    check(registered == plan(sources) and list(sources) == DATASETS, "audit plan drift")
    return sources, registered


def history_digest(history):
    from ..train import _json_sha256
    check([h["epoch"] for h in history] == list(range(1, 61)), "anchor epoch coverage")
    return _json_sha256([{k: h[k] for k in ("epoch", "val_metrics", "val_metrics_raw", "order_sha256")}
                         for h in history])


def extract(returns=Path("outputs/ravd/returns")):
    """Read only development artifacts. Bind each scale to its own original target table."""
    from .. import train
    sources = {}
    for d in DATASETS:
        source = sources[d] = {}
        for key, pattern in (
            ("native", f"20261208_E4_BN修正重跑/runs/bnfix_val_recal_{d}_dinov2_mnv3l_region_uniform_s101"),
            ("swap", f"20261210_补充实验汇总/runs/w2_tau_swap/w2_tauswap_{d}_*_dinov2_mnv3l_region_uniform_s211"),
        ):
            path, = returns.glob(pattern)
            c = train.validate_config(path / "config.json")
            rec = read(path / "run_record.json")
            check(rec["status"] == "completed" and c["dataset"] == d and c["run_name"] == path.name
                  and rec["config_sha256"] == train.config_sha256(c) and c["epochs"] == 60
                  and c["selection_source"] == "recal" and c["student_backbone"] == "mobilenet_v3_large"
                  and c["method"] == "region_uniform", path.name)
            source[key] = dict(config=c, coef_a=c["coef_a"], inputs=rec["input_sha256"])
            if key == "native":
                source.update(anchor=history_digest(read(path / "history.json")), epoch=rec["selected_epoch"],
                              initial=rec["initial_state_sha256"])
            if key == "swap":
                source["swap_tau"] = float(path.name.split("_t")[-1].split("_")[0].replace("p", "."))
    from .references import bind
    bind(sources, returns, SEEDS)
    return sources


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sources = extract()
    if args.check:
        check(load()[0] == sources, "archive mismatch")
        anonymous = Path("paper/ijcai2027/evidence/inputs/audit_plan.json")
        check(read(anonymous) == plan(sources), "anonymous plan drift")
        print("Original training records checked locally", sum("server" not in r for v in sources.values() for rows in v["reuse"].values() for r in rows.values()), "of", len(REUSED)*len(SEEDS)*len(DATASETS))
    else:
        from ..gcal_development import save
        save(HERE / "sources.json", sources)
        save(HERE / "plan.json", plan(sources))
    print(len(REUSED)*len(SEEDS)*len(DATASETS), "reused,", len(NEW)*len(SEEDS)*len(DATASETS), "new paired runs plus", len(DATASETS), "anchors",
          {k: len(v)*len(DATASETS) for k, v in contrasts().items()})
