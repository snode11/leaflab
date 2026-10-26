"""Paired saved-outcome bridge analysis; never imports models or reads assets."""
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import tempfile

BOOTSTRAP_REPLICATES = 10000
BOOTSTRAP_SEED = 20261020
COST_RECONCILIATION_ABS_SECONDS = 1e-9
COST_RECONCILIATION_REL_TOLERANCE = 1e-12
PRIMARY_CONTRASTS = (("adaptive:N", "bridge:VM"), ("adaptive:N", "bridge:REL"))
METHODS = ("adaptive:R", "adaptive:A", "adaptive:N", "adaptive:C_cubic", "bridge:VM", "bridge:REL")
SEEDS = (17, 29, 43)
EXPLORATORY_CONTRASTS = tuple((bridge, control) for bridge in METHODS[4:] for control in (METHODS[0], METHODS[1], METHODS[3])) + (("bridge:REL", "bridge:VM"),)
COVERAGE = ("97.5% two-sided percentile interval for each primary contrast, "
            "Bonferroni-adjusted to target approximately 95% simultaneous family coverage; "
            "conditional on the trained seeds/checkpoints and exposed photographs")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def finite(value):
    require(type(value) in (int, float) and math.isfinite(value), "Finite built-in number required")
    return float(value)


def canonical_bytes(value):
    try:
        return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ValueError("Canonical finite JSON required") from error


def digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def mean(values):
    values = tuple(values)
    return finite(math.fsum(value / len(values) for value in values))


def _total(values):
    try:
        return finite(math.fsum(values))
    except OverflowError as error:
        raise ValueError("Cost total is not finite") from error


def _validated_inputs(runs, population, generated):
    """Validate the supplied metadata/outcomes, not retained checkpoint bytes."""
    require(type(generated) is bool, "generated must be a bool")
    require(type(population) in (list, tuple) and population, "Population required")
    by_id = {}
    for row in population:
        require(type(row) is dict, "Population dict required")
        image_id, label = row.get("image_id"), row.get("label")
        require(type(image_id) is str and image_id and image_id not in by_id, "Unique string image IDs required")
        require(type(label) is int and 0 <= label < 102, "Class label must be 0..101")
        require(row.get("split") in ("train", "validation"), "Only train/validation population allowed")
        require(type(row.get("group_id")) is str and row["group_id"], "Population group required")
        path = row.get("path")
        require(type(path) is str and path and not PurePosixPath(path).is_absolute()
                and ".." not in path.split("/") and "\\" not in path and "\x00" not in path, "Safe relative image path required")
        require(type(row.get("bytes")) is int and row["bytes"] > 0, "Positive image byte size required")
        require(type(row.get("sha256")) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"]), "Image digest required")
        by_id[image_id] = row
    population = sorted(population, key=lambda row: (row["split"], row["label"], row["image_id"]))
    classes = sorted({row["label"] for row in population})
    for split in ("train", "validation"):
        counts = [sum(row["split"] == split and row["label"] == label for row in population) for label in classes]
        require(counts and min(counts) > 0 and len(set(counts)) == 1, "Balanced nonempty split/class domains required")
        if not generated:
            require(classes == list(range(102)) and counts == [10] * 102, "Exact 102 classes x 10 per split required")
    validation = [row for row in population if row["split"] == "validation"]
    expected_ids = {row["image_id"] for row in validation}
    require(type(runs) in (list, tuple) and len(runs) == 18, "Exactly 18 endpoints required")
    indexed = {}
    for run in runs:
        require(type(run) is dict, "Run dict required")
        method, seed = run.get("method"), run.get("seed")
        require(type(method) is str and method in METHODS and type(seed) is int and seed in SEEDS, "Frozen method/seed required")
        require((method, seed) not in indexed, "Duplicate method/seed")
        for field, expected in (("endpoint_epoch", 60), ("endpoint_updates", 5100), ("epoch", 60), ("step", 5100)):
            if field in run:
                require(type(run[field]) is int and run[field] == expected, "Wrong fixed endpoint")
        predictions = run.get("predictions")
        require(type(predictions) is list and len(predictions) == len(validation), "Complete prediction list required")
        seen = set()
        for row in predictions:
            require(type(row) is dict and type(row.get("image_id")) is str, "Prediction dict/ID required")
            image_id = row["image_id"]
            require(image_id in expected_ids and image_id not in seen, "Missing/duplicate/foreign validation ID")
            authority = by_id[image_id]
            require(type(row.get("label")) is int and row["label"] == authority["label"], "Prediction truth differs")
            require(type(row.get("prediction")) is int and row["prediction"] in classes, "Invalid predicted class")
            require("loss" in row and finite(row["loss"]) >= 0., "Nonnegative per-photo NLL required")
            if "group_id" in row:
                require(row["group_id"] == authority["group_id"], "Prediction group differs")
            seen.add(image_id)
        cost = run.get("cost")
        require(type(cost) is dict, "Cost dict required")
        for field in ("physical_seconds", "standalone_seconds", "diagnostic_seconds", "shared_teacher_and_preparation_seconds"):
            require(field in cost and finite(cost[field]) >= 0., "Finite nonnegative cost fields required")
        if "physical_shared_teacher_and_preparation_seconds" in cost:
            require(finite(cost["physical_shared_teacher_and_preparation_seconds"]) >= 0., "Nonnegative measured shared cost required")
        require(cost["diagnostic_seconds"] <= cost["physical_seconds"], "Diagnostic time exceeds physical time")
        if method.startswith("bridge:"):
            require(cost["diagnostic_seconds"] == 0., "Bridge has no adaptive diagnostics")
        minimum_standalone = finite(cost["physical_seconds"] - cost["diagnostic_seconds"]
                                    + cost["shared_teacher_and_preparation_seconds"])
        # Reconcile floating arithmetic only; never round/rewrite old ledgers.
        require(cost["standalone_seconds"] >= minimum_standalone
                or math.isclose(cost["standalone_seconds"], minimum_standalone,
                                rel_tol=COST_RECONCILIATION_REL_TOLERANCE,
                                abs_tol=COST_RECONCILIATION_ABS_SECONDS),
                "Standalone cost cannot omit nondiagnostic execution/required shared preparation")
        copied = dict(run, predictions=sorted(predictions, key=lambda row: (row["label"], row["image_id"])))
        indexed[method, seed] = copied
    require(set(indexed) == {(method, seed) for method in METHODS for seed in SEEDS}, "Complete frozen method/seed domain required")
    shared = [indexed[method, seed]["cost"]["shared_teacher_and_preparation_seconds"] for method in METHODS[4:] for seed in SEEDS]
    require(len(set(shared)) == 1, "One shared physical preparation ledger value must agree across all bridge fits")
    physical_shared = [indexed[method, seed]["cost"].get("physical_shared_teacher_and_preparation_seconds") for method in METHODS[4:] for seed in SEEDS]
    require(len(set(physical_shared)) == 1, "Measured shared receipt must agree or be absent across all bridge fits")
    # Defensive JSON snapshot retains all caller provenance/extra prediction fields.
    return json.loads(canonical_bytes([indexed[m, s] for m in METHODS for s in SEEDS])), json.loads(canonical_bytes(population))


def input_identity(runs, population, *, generated=False):
    runs, population = _validated_inputs(runs, population, generated)
    return digest(dict(runs=runs, population=population, generated=generated))


def paired_intervals(differences_by_seed, labels):
    """Equal-class/equal-seed mean; one sampled photo carries all three seeds.

    Averaging the paired seed vector before resampling is algebraically exact
    for this linear estimand. Never resample seed-photo rows independently.
    Small class domains are permitted here for generated mathematical tests;
    the public endpoint join enforces 102 classes/10 photographs each.
    """
    labels = tuple(labels)
    require(bool(labels) and all(type(v) is int and 0 <= v < 102 for v in labels), "Integer class labels required")
    rows = tuple(tuple(row) for row in differences_by_seed)
    require(len(rows) == 3 and all(len(row) == len(labels) for row in rows), "Three aligned seed vectors required")
    rows = tuple(tuple(finite(value) for value in row) for row in rows)
    import numpy as np  # Lazy, numerical analysis only; no ML runtime.
    try:
        with np.errstate(over="raise", invalid="raise"):
            values = np.asarray(rows, dtype=np.float64).mean(axis=0)
            rng = np.random.Generator(np.random.PCG64(BOOTSTRAP_SEED))
            draws = np.zeros(BOOTSTRAP_REPLICATES, dtype=np.float64)
            classes = sorted(set(labels))
            point = 0.
            for label in classes:
                block = values[[index for index, value in enumerate(labels) if value == label]]
                point += float(block.mean()) / len(classes)
                indices = rng.integers(0, len(block), size=(BOOTSTRAP_REPLICATES, len(block)))
                draws += block[indices].mean(axis=1) / len(classes)
            return dict(point=finite(point), nominal95=np.quantile(draws, [.025, .975], method="linear").tolist(),
                        primary975=np.quantile(draws, [.0125, .9875], method="linear").tolist(),
                        replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED, coverage=COVERAGE)
    except FloatingPointError as error:
        raise ValueError("Bootstrap reduction is not finite") from error


def _interval(rows, labels, *, percentage=False, primary=False):
    result = paired_intervals(rows, labels)
    if not primary:
        del result["primary975"]
        result["coverage"] = "Nominal 95% conditional percentile interval; exploratory unless a primary contrast is explicitly identified"
    if percentage:
        result["point"] *= 100.
        for field in ("nominal95", "primary975"):
            if field in result:
                result[field] = [100. * value for value in result[field]]
    return result


def _costs(runs):
    bridge = [run for run in runs if run["method"].startswith("bridge:")]
    # Native currently carries required standalone teacher work in its legacy
    # shared field. Only an explicit physical receipt can establish new work.
    shared = bridge[0]["cost"].get("physical_shared_teacher_and_preparation_seconds")
    execution = _total(run["cost"]["physical_seconds"] for run in bridge)
    return dict(new_shared_seconds=shared, new_measured_execution_seconds=finite(execution),
                new_physical_seconds=None if shared is None else finite(execution + shared),
                historical_retained_physical_seconds=_total(run["cost"]["physical_seconds"] for run in runs if not run["method"].startswith("bridge:")),
                standalone_counterfactual_seconds={method: _total(run["cost"]["standalone_seconds"] for run in runs if run["method"] == method) for method in METHODS},
                actual_billed_wall_seconds=None, actual_billed_currency=None,
                interpretation="Per-fit physical_seconds excludes the common measured shared receipt; charge that receipt once. Without an explicit physical receipt, new shared/total work is unknown, not zero. Standalone totals are counterfactual, not measured or billed. Historical costs are sunk. No cross-host equal-cost claim or cache-policy approval.")


def compare_runs(runs, population, *, generated=False):
    """Join 6 new + 12 retained authenticated endpoints without inference.

    Callers must authenticate checkpoints, files, evaluator and recipe/source
    identities before supplying them. Optional provenance and old hurdles are
    preserved unchanged; this function does not turn metadata into approval.
    All predictions are keyed then ordered by (label,image_id). The same PCG64
    indices are regenerated for every estimand, coupling all 18 outcomes.
    """
    runs, population = _validated_inputs(runs, population, generated)
    validation = [row for row in population if row["split"] == "validation"]
    labels = [row["label"] for row in validation]
    classes = sorted(set(labels))
    metrics, per_class, confusion = [], [], []
    correct, losses = {}, {}
    for run in runs:
        method, seed = run["method"], run["seed"]
        predictions = run["predictions"]
        values = [int(row["label"] == row["prediction"]) for row in predictions]
        correct[method, seed] = values
        losses[method, seed] = [row["loss"] for row in predictions]
        recalls = []
        for label in classes:
            selected = [row for row in predictions if row["label"] == label]
            count = sum(row["prediction"] == label for row in selected)
            recall = count / len(selected)
            recalls.append(recall)
            per_class.append(dict(method=method, seed=seed, label=label, support=len(selected), correct=count, recall=recall))
            counts = {predicted: 0 for predicted in classes}
            for row in selected:
                counts[row["prediction"]] += 1
            confusion.extend(dict(method=method, seed=seed, true_label=label, predicted_label=predicted, count=counts[predicted]) for predicted in classes)
        accuracy = sum(values) / len(values)
        macro = mean(recalls)
        require(math.isclose(accuracy, macro, abs_tol=1e-14), "Balanced accuracy/macro recall reconciliation failed")
        metrics.append(dict(method=method, seed=seed, correct=sum(values), support=len(values), accuracy=accuracy,
                            macro_recall=accuracy, nll=mean(losses[method, seed])))
    method_metrics = []
    for method in METHODS:
        recalls = _interval([correct[method, seed] for seed in SEEDS], labels)
        method_metrics.append(dict(method=method, accuracy=recalls, macro_recall=recalls,
                                   nll=_interval([losses[method, seed] for seed in SEEDS], labels)))
    contrasts = []
    for left, right in PRIMARY_CONTRASTS + EXPLORATORY_CONTRASTS:
        primary = (left, right) in PRIMARY_CONTRASTS
        differences, nll, counts = [], [], []
        for seed in SEEDS:
            a, b = correct[left, seed], correct[right, seed]
            differences.append([x - y for x, y in zip(a, b)])
            nll.append([finite(x - y) for x, y in zip(losses[left, seed], losses[right, seed])])
            counts.append(dict(seed=seed, both_correct=sum(x and y for x, y in zip(a, b)),
                               both_wrong=sum(not x and not y for x, y in zip(a, b)),
                               left_only_correct=sum(x and not y for x, y in zip(a, b)),
                               right_only_correct=sum(y and not x for x, y in zip(a, b))))
        delta = _interval(differences, labels, percentage=True, primary=primary)
        contrasts.append(dict(left=left, right=right, role="primary" if primary else "exploratory",
                              macro_recall_delta_pp=delta, accuracy_delta_pp=delta,
                              nll_delta=_interval(nll, labels), paired_counts_by_seed=counts))
    result = dict(schema="bridge-analysis-v1", generated=generated, sample_count=len(validation), prediction_count=len(validation) * 18,
                  input_sha256=digest(dict(runs=runs, population=population, generated=generated)),
                  runs=runs, population=population, per_seed_metrics=metrics, per_class_metrics=per_class,
                  confusion=confusion, method_metrics=method_metrics, contrasts=contrasts, costs=_costs(runs),
                  bootstrap_unit="Within-class photograph carrying its entire three-seed vector; no independent seed-photo rows or seed resampling",
                  claim_boundary="Conditional supplementary contrasts on exposed validation, not independent confirmation/general superiority/causal mechanism. Original adaptive hurdles remain unchanged.")
    canonical_bytes(result)
    return result


def _publish_file(path, payload):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".analysis-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)  # Never replace an existing publication.
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_analysis(root, result):
    """Publish canonical analysis.json then complete.json, refuse partial roots.

    Exact completed retry verifies all bytes and performs no writes. Failed
    partial publication remains incomplete for explicit operator handling.
    """
    require(isinstance(root, Path), "Path output root required")
    root = root.absolute()
    for path in (root, *root.parents):
        require(not path.is_symlink(), "Symlink output root/ancestor refused")
    require(type(result) is dict and result.get("schema") == "bridge-analysis-v1", "Bridge result required")
    payload = canonical_bytes(result)
    manifest = dict(schema="bridge-analysis-complete-v1", input_sha256=result["input_sha256"],
                    output_hashes={"analysis.json": hashlib.sha256(payload).hexdigest()})
    complete = canonical_bytes(manifest)
    try:
        if root.exists():
            require(root.is_dir() and {path.name for path in root.iterdir()} == {"analysis.json", "complete.json"}, "Incomplete/conflicting analysis root")
            for name, expected in (("analysis.json", payload), ("complete.json", complete)):
                path = root / name
                require(not path.is_symlink() and path.is_file() and path.read_bytes() == expected, "Changed/tampered analysis publication")
            return manifest
        root.mkdir(parents=True)
        _publish_file(root / "analysis.json", payload)
        _publish_file(root / "complete.json", complete)
        descriptor = os.open(root, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        return manifest
    except OSError as error:
        raise ValueError("Analysis publication failed; partial output is not complete") from error
