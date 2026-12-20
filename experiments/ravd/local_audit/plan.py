"""Register the development archives, training interventions and two prospective families."""
import argparse
from pathlib import Path

from ..gcal_development import save
from ..gcal_plan import check, read
from ..target_audit.plan import DATASETS, SEEDS
from ..train import _json_sha256

HERE = Path(__file__).resolve().parent
WORK = Path("outputs/ravd/local_audit")
TAU = {"Rt080": .8, "Rt090": .9, "Rt111": 1 / .9, "Rt125": 1 / .8}
WEIGHT = {"Rl067": 2 / 3, "Rl080": .8, "Rl125": 1.25, "Rl150": 1.5}
NEIGHBORHOOD = [*TAU, *WEIGHT]
NEW = [*NEIGHBORHOOD, "Mh", "Mch", "DV"]
REUSED = ["G", "Gcal", "Rc00", "D00", "V00", "M", "Mc"]
ARMS = REUSED + NEW


def contrasts():
    pairs = dict(neighborhood=[(a, b) for a in NEIGHBORHOOD for b in ("Gcal", "Rc00")],
                 dispersion=[("Mh", "M"), ("Mch", "Mc"), ("Mch", "Gcal"), ("Mh", "G"),
                             ("D00", "DV"), ("DV", "Mh"), ("DV", "G")])
    return {k: {a + "-" + b: {a: 1, b: -1} for a, b in rows} for k, rows in pairs.items()}


def plan(sources):
    return dict(
        datasets=DATASETS, seeds=SEEDS, arms=ARMS, new_arms=NEW, families=contrasts(),
        sources_sha256=_json_sha256(sources),
        reuse={d: {a: {s: [r["name"], r["epoch"]] for s, r in src["reuse"][a].items()}
                   for a in REUSED} for d, src in sources.items()},
        student="MobileNetV3-Large 352, frozen DINOv2-B/14, modern_ft, 60 epochs, center-crop global view.",
        selection="Earliest maximum recalibrated validation macro recall. Before paired training, native R "
                  "seed 101 on each dataset must reproduce all 60 raw and recalibrated validation metrics, "
                  "training orders and selection bit for bit. Exclude both anchors. Publish and verify "
                  "frozen selections before separately authorized official inference.",
        disclosure="Main results, joint recipe swaps and external preliminary reviews were visible at design. "
                   "Reuse does not change decisions in the original frozen families. Report all outcomes "
                   "regardless of sign or support. No tuning, substitutions or incomplete pairs.",
        native={d: dict(coef_a=s["native"]["coef_a"], tau_by_fold=s["targets"]["tau_by_fold"])
                for d, s in sources.items()},
        tau_multipliers=TAU, lambda_multipliers=WEIGHT,
        interventions=dict(
            neighborhood="Rc00 with formal_cal center target. Change one axis only. Multiply each native "
                         "fold tau before recomputing q from the original formal logits at T=4, or multiply "
                         "native coef_a directly. Never refit gradient ratios.",
            dispersion="Keep native coef_a. M and Mh use G, Mc and Mch use formal_cal. For each class and "
                       "held-out training fold use the exact W3 mean m. Match H(softmax(log(m)/tau_match)) "
                       "to the mean entropy of the other folds' native nine-site targets in that class. "
                       "Float64 bisection on (0,1], tolerance 1e-10. Record tau=1 if target >= H(m). "
                       "Require maximum absolute error <=1e-8. Broadcast over sites. DV uses G and the "
                       "fixed D donor followed by V's receiver-ID nine-cycle before horizontal flips.",
            diagnostics="Record per-class/fold tau_match, boundary flags and maximum error for Mh/Mch. "
                        "For each paired initialization measure lambda times mean T^2 KL over all full "
                        "epoch-one minibatches with synchronized flips, no parameter updates, train-mode "
                        "replica. Also record epoch-one and selected training means for new arms."),
        statistics=dict(root=20270420, draws=20000, alpha=.05,
                        sampling="SeedSequence.spawn in dataset order, one uint64 per child. Shared paired "
                                 "seed and within-class image resampling. Integer macro recall grid, pp. "
                                 "Linear percentile 95% and 90% intervals.",
                        testing="Two-sided p=(1+count(abs(draw-point)>=abs(point)))/(draws+1). BH within "
                                "each family across both datasets (32, 14). BY and Holm sensitivity. "
                                "Direction by sign only if q<=0.05, otherwise unresolved. No equivalence."),
        interpretation=dict(
            aircraft="Stable within the tested neighborhood only if all eight perturbed Rc-Gcal contrasts "
                     "are positive with BH q<=0.05. Otherwise report the number supported and all directions "
                     "losing support.",
            cub="Native Rc00-Gcal is unresolved. No cell can establish a CUB net gain. Never select a best cell.",
            dispersion="Mh-M measures sharpness at fixed nominal lambda, inseparable from changes in effective "
                       "gradient magnitude. Only D00-DV isolates class-level positional information. DV-Mh "
                       "measures cross-site/instance diversity without positional alignment at matched mean "
                       "entropy. Mh does not remove all dispersion confounding."))


def load():
    sources, registered = read(HERE / "sources.json"), read(HERE / "plan.json")
    check(list(sources) == DATASETS and registered == plan(sources), "local audit plan drift")
    return sources, registered


def main():
    from .references import extract
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sources = extract()
    if args.check:
        check(load()[0] == sources, "local archive mismatch")
    else:
        save(HERE / "sources.json", sources)
        save(HERE / "plan.json", plan(sources))
    n = len(DATASETS) * len(SEEDS)
    server = sum("server" in r for src in sources.values() for rows in src["reuse"].values() for r in rows.values())
    print(len(REUSED)*n, "reused,", server, "require server replay,", len(NEW)*n, "new paired runs plus",
          len(DATASETS), "anchors", {k: len(v)*len(DATASETS) for k, v in contrasts().items()})


if __name__ == "__main__":
    main()
