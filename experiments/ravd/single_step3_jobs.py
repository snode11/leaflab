"""Materialize the step-3 confirmation matrix of the single-image research plan.

Input is one spec JSON (relative paths resolve against its directory)::

    {"settings": [{"dataset": "cub", "teacher": "dinov2", "student": "mnv3l",
                   "g_config": "<seed-17 G config of this setting>",
                   "targets": "<directory of teacher target tables>",
                   "scales": "<directory of gradient calibrations>"}, ...],
     "cstar_audit": "<single_dev_audit --cstar output>",
     "step2_audit": "<single_dev_audit --step2 output>",
     "weak_dev_audit": "<weak_dev_audit output>",
     "preregistration": "<freeze preregister output>",
     "work": "<directory for configs and queues>",
     "runs": "<root of the step-3 run directories>"}

``settings`` lists the seven dataset x teacher x student settings of the plan's matrix table:
CUB and Aircraft x DINOv2 x both students, CUB and Aircraft x ViT-B/16 x MobileNetV3-Large, and
Flowers x DINOv2 x EfficientNet-B0. Each setting has its own seed-17 G configuration, and every
calibrated coefficient is that setting's own ratio (``scales/<method>.json`` from
``single_training --base <g_config>``) times the multiplier selected on CUB development.

Subcommands:

- ``prepare``: list the target tables and calibrations each setting still lacks, with the commands
  that produce them. Every other subcommand refuses to write a configuration while a file it needs
  is missing.
- ``weak_dev``: the development group for the RLD and entropy-gate multipliers (CUB x DINOv2 x
  MobileNetV3-Large, {0.25, 1} x seeds 17 and 29); not part of the matrix table.
- ``weak_dev_audit --out``: select those multipliers (mean validation macro recall over both seeds,
  exact ties to the first listed multiplier); the budget-matched uniform term takes the entropy
  gate's multiplier.
- ``configs``: write every job configuration the preregistration freezes, the list of their paths
  (``step3_job_configs.json``, the preregistration spec's ``job_configs``) and a summary of the matrix
  (``step3_matrix.json``). Wall-clock jobs are written without ``wall_clock_limit_seconds`` under
  ``configs/wall_templates``. No queue is written.
- ``matrix``: after ``freeze.verify_preregistration`` passes and the preregistration freezes exactly
  these jobs, write the queues of the main table, mechanism, strong recipe, weak teacher and ceiling
  groups.
- ``wallclock``: after the preregistration verifies and the main-method runs of the same dataset,
  student and seed have completed, set each wall-clock job's limit to their
  ``train.training_wall_seconds`` under the preregistered wall-clock rule and write that group's queue.

No subcommand overwrites an existing file with different content.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import itertools
import json
from pathlib import Path
import re
import shlex
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from experiments.ravd import single_step3 as step3
from experiments.ravd import single_training, train
from experiments.ravd.single_dev_audit import CSTAR_BASELINES
from experiments.ravd.single_dev_jobs import dump, macro_recall, read


SEEDS = (101, 211, 307, 401, 503)
SHORT_SEEDS = (101, 211, 307)
DEV_SEEDS = (17, 29)
MULTIPLIERS = (0.25, 1.0)
STUDENTS = {"mnv3l": "mobilenet_v3_large", "effb0": "efficientnet_b0"}
MAIN_STUDENT = "mnv3l"
TEACHERS = ("dinov2", "vitb16")
STRONG_TEACHER, WEAK_TEACHER = TEACHERS
PRIMARY = ("cub", "aircraft")
CEILING = ("flowers", STRONG_TEACHER, "effb0")
DEV_SETTING = ("cub", STRONG_TEACHER, MAIN_STUDENT)
SETTINGS = (*((d, STRONG_TEACHER, s) for d in PRIMARY for s in STUDENTS),
            *((d, WEAK_TEACHER, MAIN_STUDENT) for d in PRIMARY), CEILING)
STANDARD_EPOCHS, STRONG_EPOCHS, WALL_EPOCHS = 20, 60, 200
STRONG_METHODS = ("A", "crop_replay", "replay_region_rank")
MATRIX_GROUPS = ("main", "mechanism", "strong", "weak_teacher", "ceiling")
WALL = "wall_clock"
EXPECTED_FITS = {"main": 240, "mechanism": 80, "strong": 30, "weak_teacher": 70, "ceiling": 9, WALL: 12,
                 "weak_dev": 8}
WEAK_DEV_METHODS = ("region_rld", "region_entropy_gate")
BUDGET = step3.BUDGET_UNIFORM

# Replay jobs encode nine crops per image and share a GPU two ways; the others three ways.
PER_GPU = {"replay": 2, "single": 3}

TARGET_FILES = {"crop": "crop.npz", "edges": "edges.npz", "edges_formal": "edges_formal.npz",
                "edges_oof_frequency": "edges_oof_frequency.npz", "edges_donor": "edges_donor.npz",
                "gate": "gate.npz", "gradcam": "gradcam.npz"}
# The target each gradient calibration measures; "view_cache" is the G configuration's teacher_view_cache.
SCALE_TARGET = {"whole_ensemble": "crop", "crop_replay": "crop", "region_uniform": "crop", "region_sdd": "crop",
                "region_ckd": "crop", "region_dkd": "crop", "region_rld": "crop", "ferkd_replay_max": "crop",
                "ferkd_replay_true": "crop", "region_rank": "edges", "edge_rank": "edges", "strip_rank": "edges",
                "explain_kd": "gradcam", "roi_align": "view_cache"}
FERKD_RULES = {"ferkd_replay_max": "max", "ferkd_replay_true": "true"}
REPLAY_COMBOS = {"replay_region_rank": "region_rank", "replay_edge_rank": "edge_rank"}
SWAPPED_READOUT = {"replay_region_rank": "replay_edge_rank", "replay_edge_rank": "replay_region_rank"}
STRIP_CONTROL = step3.STRIP_CONTROL
# The eight mechanism controls in the order of the plan; READOUT stands for the swapped readout.
READOUT = "readout"
MECHANISM = (step3.RANK_VFIXED, step3.DONOR_CONTROL, "control_formal_confuser", "control_sampled_confuser",
             READOUT, STRIP_CONTROL, "control_region_ret", "control_deletion_ce")
CONTROL_TABLES = {step3.DONOR_CONTROL: "edges_donor", "control_formal_confuser": "edges_formal",
                  "control_sampled_confuser": "edges_oof_frequency"}
_CANDIDATE = re.compile(r"^(?P<method>[a-z_]+)_x(?P<x>25|100)$")


class Setting:
    def __init__(self, entry, base):
        if not isinstance(entry, dict) or set(entry) != {"dataset", "teacher", "student", "g_config", "targets",
                                                        "scales"}:
            raise ValueError("each setting needs dataset, teacher, student, g_config, targets and scales")
        self.key = (entry["dataset"], entry["teacher"], entry["student"])
        if self.key not in SETTINGS:
            raise ValueError(f"setting {self.key} is not in the step-3 matrix")
        self.dataset, self.teacher, self.student = self.key
        self.g_path, self.targets, self.scales = (base / entry[k] for k in ("g_config", "targets", "scales"))
        g = train.validate_config(self.g_path)
        if (g["method"] != "A" or g["seed"] != 17 or g["dataset"] != self.dataset or g["epochs"] != STANDARD_EPOCHS
                or g["student_backbone"] != STUDENTS[self.student] or g["selection_metric"] != "macro_recall"
                or g["coef_a"] != 0 or g["coef_b"] != 0 or train.WALL_CLOCK_LIMIT in g or "recipe" in g):
            raise ValueError(f"{self.g_path} is not the standard seed-17 G configuration of setting {self.key}")
        self.g = g
        self.kd_weight = g["method_params"].get("kd_weight", 0.25)
        self._ratios = {}

    @property
    def tag(self):
        return "_".join(self.key)

    def target(self, kind):
        return Path(self.g["teacher_view_cache"]) if kind == "view_cache" else self.targets / TARGET_FILES[kind]

    def scale(self, key):
        return self.scales / f"{key}.json"

    def ratio(self, key):
        if key not in self._ratios:
            self._ratios[key] = read(self.scale(key))["ratio"]
        return self._ratios[key]


def parse_candidate(candidate):
    """(method key, multiplier) of a development candidate name; G and augmentations have no multiplier."""
    if candidate in ("mixup", "cutmix") or re.fullmatch(r"G_0(25|50)", candidate):
        return candidate, None
    match = _CANDIDATE.fullmatch(candidate)
    if not match:
        raise ValueError(f"unrecognized candidate name {candidate!r}")
    return match["method"], int(match["x"]) / 100


def tag(key, x):
    return key if x is None else f"{key}_x{int(round(100 * x))}"


class Plan:
    """Selections read from the development audits and the cross-checked main method."""

    def __init__(self, cstar, step2, weak=None):
        for key in ("seeds", "valid_runs", "groups", "main_candidate", "baselines", "cstar"):
            if key not in cstar:
                raise ValueError(f"C* audit lacks {key}")
        if cstar["seeds"] != list(DEV_SEEDS) or set(cstar["baselines"]) != set(CSTAR_BASELINES):
            raise ValueError("C* audit seeds or baselines differ from the main-table rule")
        if cstar["cstar"] not in CSTAR_BASELINES:
            raise ValueError("C* is not a main-table baseline")
        selected = step2.get("selected_method")
        if selected not in REPLAY_COMBOS or step2.get("main_method") != "replay_combo":
            raise ValueError("step-3 jobs require a replay ranking combination as the main method")
        main = step2["methods"][selected]
        if main["selected_candidate"] != cstar["main_candidate"]:
            raise ValueError("the C* audit and the step-2 audit name different main candidates")
        self.main = cstar["main_candidate"]
        method, x = parse_candidate(self.main)
        if method != selected or x not in MULTIPLIERS:
            raise ValueError("main candidate differs from the selected step-2 method")
        if main["method_params"].get("rank_scale_multiplier") != x or main["method_params"].get("scale_multiplier") != 0.25:
            raise ValueError("step-2 audit multipliers differ from the main candidate")
        self.main_method, self.rank_x = selected, x
        self.rows = {m: cstar["baselines"][m]["selected_candidate"] for m in CSTAR_BASELINES}
        self.cstar = self.rows[cstar["cstar"]]
        self.cstar_audit, self.step2_main = cstar, main
        self.weak = None
        if weak is not None:
            methods = weak.get("methods", {})
            chosen = {}
            for m in (*WEAK_DEV_METHODS, BUDGET):
                name = methods.get(m, {}).get("selected_candidate")
                key, x = parse_candidate(name) if isinstance(name, str) else (None, None)
                if key != m or x not in MULTIPLIERS or methods[m].get("multiplier") != x:
                    raise ValueError(f"weak_dev audit has no valid selection for {m}")
                chosen[m] = name
            if parse_candidate(chosen[BUDGET])[1] != parse_candidate(chosen[step3.ENTROPY_GATE])[1]:
                raise ValueError("the budget-matched uniform term must take the entropy gate multiplier")
            self.weak = chosen

    def rows_of(self, group):
        g, uniform = self.rows["G"], self.rows["region_uniform"]
        if group == "main":
            return [*(self.rows[m] for m in CSTAR_BASELINES), self.main]
        if group == "mechanism":
            x = tag("", self.rank_x)
            return [tag(SWAPPED_READOUT[self.main_method], self.rank_x) if c == READOUT else f"{c}{x}"
                    for c in MECHANISM]
        if group == "strong":
            return list(dict.fromkeys((g, self.rows["crop_replay"], self.cstar, self.main)))
        if group == "weak_teacher":
            if self.weak is None:
                raise ValueError("the weak-teacher rows need the weak_dev audit")
            return [g, uniform, self.rows["ferkd_replay"], self.weak["region_rld"],
                    self.weak[step3.ENTROPY_GATE], self.weak[BUDGET], self.main]
        if group in ("ceiling", WALL):
            return [g, uniform, self.main] if group == "ceiling" else [g, uniform]
        raise ValueError(f"unknown group {group}")

    def strong_note(self):
        listed = {"G": self.rows["G"], "crop_replay": self.rows["crop_replay"], "C*": self.cstar, "main": self.main}
        kept = self.rows_of("strong")
        merged = [f"{role} = {name}" for role, name in listed.items() if list(listed.values()).count(name) > 1]
        return {"listed": listed, "kept": kept,
                "reason": ("rows naming the same candidate are trained once: " + ", ".join(merged)) if merged
                          else "no duplicate rows"}


GROUP_LAYOUT = {
    "main": ([(d, STRONG_TEACHER, s) for d in PRIMARY for s in STUDENTS], SEEDS),
    "mechanism": ([(d, STRONG_TEACHER, MAIN_STUDENT) for d in PRIMARY], SEEDS),
    "strong": ([(d, STRONG_TEACHER, MAIN_STUDENT) for d in PRIMARY], SEEDS),
    "weak_teacher": ([(d, WEAK_TEACHER, MAIN_STUDENT) for d in PRIMARY], SEEDS),
    "ceiling": ([CEILING], SHORT_SEEDS),
    WALL: ([(d, STRONG_TEACHER, MAIN_STUDENT) for d in PRIMARY], SHORT_SEEDS),
}


def needs(candidate, main_method):
    """(target kinds, calibration keys) a candidate's configuration reads; controls inherit main_method."""
    key, _ = parse_candidate(candidate)
    if key in ("mixup", "cutmix") or key.startswith("G_"):
        return set(), set()
    if key in (step3.ENTROPY_GATE, BUDGET):
        return {"crop", "gate"}, {"region_uniform"}
    if key in REPLAY_COMBOS:
        return {"crop", "edges"}, {"crop_replay", REPLAY_COMBOS[key]}
    if key.startswith("control_"):
        targets, scales = needs(tag(main_method, 0.25), main_method)
        if key in CONTROL_TABLES:
            targets.add(CONTROL_TABLES[key])
        if key == STRIP_CONTROL:
            scales.add("strip_rank")
        return targets, scales
    if key not in SCALE_TARGET:
        raise ValueError(f"no calibration target is known for {candidate}")
    return {SCALE_TARGET[key]}, {key}


def candidate_config(setting, plan, candidate, seed, group, out):
    """The training configuration of one candidate in one setting, seed and group."""
    key, x = parse_candidate(candidate)
    g, kd = setting.g, setting.kd_weight
    token = {"strong": "strong", WALL: "wall"}.get(group)
    name = "_".join(p for p in (setting.tag, token, candidate, f"s{seed}") if p)
    cfg = {**g, "seed": seed, "run_name": name, "output_dir": str(out)}
    if key.startswith("G_"):
        if Fraction(key[2:]) / 100 != Fraction(str(kd)):
            raise ValueError(f"{setting.tag} G uses a KD weight other than the selected {candidate}")
    elif key in ("mixup", "cutmix"):
        cfg.update(method=key, method_params={})
    elif key in REPLAY_COMBOS or key.startswith("control_"):
        combo = plan.main_method if key.startswith("control_") else key
        rank_x = plan.rank_x if key.startswith("control_") else x
        rank = REPLAY_COMBOS[combo]
        cfg.update(method=combo, coef_a=setting.ratio("crop_replay") * 0.25,
                   coef_b=setting.ratio(rank) * rank_x,
                   gradient_scale_path=str(setting.scale("crop_replay")),
                   region_targets_path=str(setting.target("crop")),
                   rank_gradient_scale_path=str(setting.scale(rank)),
                   edge_targets_path=str(setting.target("edges")),
                   method_params={"kd_weight": kd, "scale_multiplier": 0.25, "rank_scale_multiplier": rank_x})
        if key.startswith("control_"):
            if x != plan.rank_x:
                raise ValueError(f"{candidate} must carry the main method's multiplier")
            cfg.update(method=key, method_params={"main": combo, **cfg["method_params"]})
            if key in CONTROL_TABLES:
                cfg["control_targets_path"] = str(setting.target(CONTROL_TABLES[key]))
            if key == STRIP_CONTROL:
                cfg.update(coef_b=setting.ratio("strip_rank") * rank_x,
                           rank_gradient_scale_path=str(setting.scale("strip_rank")))
    else:
        source = "region_uniform" if key in (step3.ENTROPY_GATE, BUDGET) else key
        method = "ferkd_replay" if key in FERKD_RULES else key
        params = {"kd_weight": kd, "scale_multiplier": x}
        if key in FERKD_RULES:
            params["score_type"] = FERKD_RULES[key]
        coef = setting.ratio(source) * x
        cfg.update(method=method, coef_a=coef, coef_b=0, method_params=params,
                   gradient_scale_path=str(setting.scale(source)),
                   region_targets_path=str(setting.target(SCALE_TARGET[source])))
        if key in step3.GATED:
            cfg["gate_targets_path"] = str(setting.target("gate"))
            if key == BUDGET:
                cfg["coef_a"] = coef * single_training.gate_mean(cfg["gate_targets_path"])
    if group == "strong":
        if cfg["method"] not in STRONG_METHODS:
            raise ValueError(f"the strong recipe admits only {STRONG_METHODS}, not {cfg['method']}")
        cfg.update(recipe="strong", epochs=STRONG_EPOCHS)
    elif group == WALL:
        cfg["epochs"] = WALL_EPOCHS
    return cfg


def validate(cfg):
    """train.validate_config, then check_calibrations for every calibrated coefficient."""
    cfg = train.validate_config(cfg)
    if cfg["method"] in single_training.METHODS - single_training.AUGMENTATIONS:
        single_training.check_calibrations(cfg)
    return cfg


class Spec:
    def __init__(self, path):
        path = Path(path).resolve()
        base = path.parent
        spec = read(path)
        required = {"settings", "cstar_audit", "step2_audit", "preregistration", "work", "runs"}
        if not isinstance(spec, dict) or not required <= spec.keys() <= required | {"weak_dev_audit"}:
            raise ValueError(f"spec fields must be {sorted(required)} and optionally weak_dev_audit")
        self.settings = {}
        for entry in spec["settings"]:
            setting = Setting(entry, base)
            if setting.key in self.settings:
                raise ValueError(f"setting {setting.key} is listed twice")
            self.settings[setting.key] = setting
        if set(self.settings) != set(SETTINGS):
            raise ValueError(f"settings must be exactly {sorted(SETTINGS)}")
        self.cstar_path, self.step2_path = base / spec["cstar_audit"], base / spec["step2_audit"]
        self.weak_path = base / spec["weak_dev_audit"] if "weak_dev_audit" in spec else None
        self.work, self.runs = base / spec["work"], base / spec["runs"]
        self.preregistration = base / spec["preregistration"]
        self.configs = self.work / "configs"

    def plan(self, *, weak=True):
        weak_audit = None
        if weak:
            if self.weak_path is None or not self.weak_path.is_file():
                raise ValueError("the matrix needs the weak_dev audit (run weak_dev_audit first)")
            weak_audit = read(self.weak_path)
        return Plan(read(self.cstar_path), read(self.step2_path), weak_audit)

    def out(self, group):
        return self.runs / f"step3_{group}"


def requirements(spec, plan, groups):
    """{setting: {"targets": {kind: path}, "scales": {key: (path, target path)}}} for the given groups."""
    result = {}
    for group in groups:
        keys, _ = GROUP_LAYOUT[group] if group != "weak_dev" else ([DEV_SETTING], DEV_SEEDS)
        if group == "weak_dev":
            rows = weak_dev_candidates()
        elif group == "weak_teacher" and plan.weak is None:
            # The files a weak-teacher row reads do not depend on the multiplier still to be selected.
            rows = [plan.rows["G"], plan.rows["region_uniform"], plan.rows["ferkd_replay"],
                    *weak_dev_candidates(), tag(BUDGET, 0.25), plan.main]
        else:
            rows = plan.rows_of(group)
        for key in keys:
            setting = spec.settings[key]
            entry = result.setdefault(setting.tag, {"setting": setting, "targets": {}, "scales": {}})
            for row in rows:
                targets, scales = needs(row, plan.main_method)
                for scale in scales:
                    targets.add(SCALE_TARGET[scale])
                    entry["scales"][scale] = setting.scale(scale)
                for kind in targets:
                    entry["targets"][kind] = setting.target(kind)
    return result


def _commands(setting, kind=None, scale=None):
    g = setting.g
    manifest, teacher = g["manifest_path"], str(Path(g["formal_head_path"]).parent)
    module = ["python", "-m"]
    if scale is not None:
        target = SCALE_TARGET[scale]
        method = "ferkd_replay" if scale in FERKD_RULES else scale
        command = [*module, "experiments.ravd.single_training", "--base", str(setting.g_path), "--method", method,
                   "--targets", str(setting.target(target)), "--out", str(setting.scale(scale))]
        if scale in FERKD_RULES:
            command += ["--score-type", FERKD_RULES[scale]]
        return shlex.join(command)
    if kind == "view_cache":
        return "teacher view cache of the G configuration (teacher_view_cache); produced with the teacher cache"
    out = str(setting.target(kind))
    common = ["--manifest", manifest, "--teacher-dir", teacher, "--out", out]
    sub = {"crop": ["crop"], "edges": ["edges"], "edges_formal": ["edges", "--confusers", "formal"],
           "edges_oof_frequency": ["edges", "--confusers", "oof_frequency"], "edges_donor": ["donor"],
           "gate": ["gate"], "gradcam": ["gradcam"]}[kind]
    command = [*module, "experiments.ravd.single_targets", sub[0], *common, *sub[1:]]
    if kind == "gradcam":
        command += ["--image-root", g["image_root"], "--hub-dir", "$HUB_DIR", "--weights", "$TEACHER_WEIGHTS"]
    return shlex.join(command).replace("'$HUB_DIR'", "$HUB_DIR").replace("'$TEACHER_WEIGHTS'", "$TEACHER_WEIGHTS")


def missing(spec, plan, groups):
    """Missing targets first, then missing calibrations, each with its command, per setting."""
    report = {}
    for name, entry in requirements(spec, plan, groups).items():
        setting = entry["setting"]
        lacking = [{"file": str(path), "command": _commands(setting, kind=kind)}
                   for kind, path in sorted(entry["targets"].items()) if not path.is_file()]
        lacking += [{"file": str(path), "command": _commands(setting, scale=key)}
                    for key, path in sorted(entry["scales"].items()) if not path.is_file()]
        if lacking:
            report[name] = lacking
    return report


def require_files(spec, plan, groups):
    report = missing(spec, plan, groups)
    if report:
        lines = [f"{name}: {item['file']}" for name, items in report.items() for item in items]
        raise ValueError("missing targets or calibrations (run prepare):\n" + "\n".join(lines))
    for name, entry in requirements(spec, plan, groups).items():
        reports = {key: read(path) for key, path in entry["scales"].items()}
        pairs = {(json.dumps(r["image_ids"]), r["initial_state_sha256"], r["seed"]) for r in reports.values()}
        if len(pairs) > 1:
            raise ValueError(f"{name}: calibrations use different minibatches, initializations or seeds")


def _cross_check(spec, plan, configs):
    """The CUB development setting must reproduce the audited coefficients and parameters."""
    groups = plan.cstar_audit["groups"]
    dev = spec.settings[DEV_SETTING].tag
    for cfg in configs:
        prefix = f"{dev}_"
        if not cfg["run_name"].startswith(prefix) or cfg.get("recipe") or cfg["epochs"] != STANDARD_EPOCHS:
            continue
        candidate = cfg["run_name"][len(prefix):].rsplit("_s", 1)[0]
        if candidate not in groups:
            continue
        for row in groups[candidate]:
            expected = (row["coef_a"], row.get("coef_b", 0), row["method_params"])
            if (cfg["coef_a"], cfg["coef_b"], cfg["method_params"]) != expected:
                raise ValueError(f"{candidate} on {dev} differs from the C* audit coefficients or parameters")
        if candidate == plan.main:
            main = plan.step2_main
            if (cfg["coef_a"], cfg["coef_b"], cfg["method_params"]) != (
                    main["coef_a"], main["coef_b"], main["method_params"]):
                raise ValueError("the main method on the development setting differs from the step-2 audit")


def build_group(spec, plan, group):
    keys, seeds = GROUP_LAYOUT[group]
    out = spec.out(group)
    return [candidate_config(spec.settings[key], plan, row, seed, group, out)
            for key, row, seed in itertools.product(keys, plan.rows_of(group), seeds)]


def build_matrix(spec, plan, groups=(*MATRIX_GROUPS, WALL)):
    require_files(spec, plan, groups)
    configs = {group: [validate(cfg) for cfg in build_group(spec, plan, group)] for group in groups}
    for group, members in configs.items():
        if len(members) != EXPECTED_FITS[group]:
            raise ValueError(f"{group} has {len(members)} fits; the matrix table lists {EXPECTED_FITS[group]}")
    names = [cfg["run_name"] for members in configs.values() for cfg in members]
    if len(set(names)) != len(names):
        raise ValueError("run names are not unique across the matrix")
    _cross_check(spec, plan, [cfg for members in configs.values() for cfg in members])
    return configs


def _uses_replay(cfg):
    method = cfg["method_params"].get("main", cfg["method"])
    return method in ("crop_replay", "ferkd_replay", *REPLAY_COMBOS)


def queues(group, configs):
    """One queue per GPU occupancy; every queue shares one output directory."""
    result = {}
    for kind in ("replay", "single"):
        members = [c for c in configs if _uses_replay(c) == (kind == "replay")]
        if members:
            name = f"step3_{group}_{kind}"
            result[name] = {"schema": "ravd_job_queue_v1", "queue_name": name, "gpus": [0, 1, 2, 3],
                            "per_gpu": PER_GPU[kind], "num_workers": 4, "gpu_hour_budget": sys.float_info.max,
                            "jobs": [{"config": c["run_name"] + ".json"} for c in members]}
    return result


def _publish(artifacts):
    # Check existing artifacts before publishing any missing ones.
    for path in sorted(artifacts, key=lambda p: not p.exists()):
        path.parent.mkdir(parents=True, exist_ok=True)
        dump(path, artifacts[path])


def summary(spec, plan, configs):
    groups = {}
    for group, members in configs.items():
        keys, seeds = GROUP_LAYOUT[group]
        groups[group] = {"fits": len(members), "settings": ["_".join(k) for k in keys],
                         "rows": plan.rows_of(group), "seeds": list(seeds)}
    return {"main_method": plan.main, "cstar": plan.cstar, "groups": groups, "strong_rows": plan.strong_note(),
            "weak_teacher_multipliers": plan.weak,
            "wall_clock_rule": {"epochs": WALL_EPOCHS, "limit": "train.training_wall_seconds of the main-method run "
                                "with the same dataset, student and seed"},
            "excluded": {"weak_dev": EXPECTED_FITS["weak_dev"]}}


def write_configs(spec):
    plan = spec.plan()
    configs = build_matrix(spec, plan)
    artifacts, listed = {}, []
    for group, members in configs.items():
        folder = spec.configs / "wall_templates" if group == WALL else spec.configs
        for cfg in members:
            path = folder / f"{cfg['run_name']}.json"
            artifacts[path] = cfg
            listed.append(str(path))
    artifacts[spec.work / "step3_job_configs.json"] = listed
    artifacts[spec.work / "step3_matrix.json"] = summary(spec, plan, configs)
    _publish(artifacts)
    return configs


def preregistered(spec, plan, configs):
    """The verified preregistration record, which must freeze exactly these jobs.

    Wall-clock jobs are frozen without wall_clock_limit_seconds; the record holds their rule.
    """
    from experiments.ravd import freeze
    try:
        report = freeze.verify_preregistration(spec.preregistration)
    except (OSError, ValueError) as exc:
        raise ValueError(f"no valid preregistration at {spec.preregistration}: {exc}") from exc
    if not report.get("ok") or report.get("code_mismatch") or not report.get("stats_match", True):
        raise ValueError("preregistration does not verify against the current code: "
                         f"{report.get('code_mismatch')}")
    record = read(spec.preregistration)
    frozen = {job["train_config"]["run_name"]: job["config_sha256"] for job in record["jobs"]}
    expected = {cfg["run_name"]: train.config_sha256({k: v for k, v in cfg.items() if k != train.WALL_CLOCK_LIMIT})
                for cfg in configs}
    if frozen != expected:
        differing = sorted(n for n in frozen.keys() | expected.keys() if frozen.get(n) != expected.get(n))
        raise ValueError(f"preregistered jobs differ from the generated matrix: {differing[:10]}")
    methods = record["methods"]
    roles = {"main": plan.main, "comparator": plan.cstar}
    if any(methods[role]["name"] != name for role, name in roles.items()):
        raise ValueError("preregistered main method or C* differs from the audited selections")
    return record


def _matrix_configs(spec):
    plan = spec.plan()
    configs = build_matrix(spec, plan)
    record = preregistered(spec, plan, [c for members in configs.values() for c in members])
    return plan, configs, record


def write_matrix(spec):
    _, configs, _ = _matrix_configs(spec)
    artifacts = {}
    for group in MATRIX_GROUPS:
        for cfg in configs[group]:
            artifacts[spec.configs / f"{cfg['run_name']}.json"] = cfg
        artifacts.update({spec.configs / f"{name}.queue.json": queue for name, queue in queues(group, configs[group]).items()})
    _publish(artifacts)
    return {group: len(configs[group]) for group in MATRIX_GROUPS}


def _wall_rule(record):
    rule = record["wall_clock"]
    if (rule.get("epochs") != WALL_EPOCHS or rule.get("seeds") != list(SHORT_SEEDS)
            or rule.get("limit") != "train.training_wall_seconds" or rule.get("reference", {}).get("role") != "main"):
        raise ValueError(f"preregistered wall-clock rule differs from the generated wall-clock group: {rule}")
    return rule["reference"]["match"]


def write_wall_clock(spec):
    """Fill each wall-clock job's limit from its completed main-method run, then write its queue."""
    plan, configs, record = _matrix_configs(spec)
    match = _wall_rule(record)
    filled = []
    for cfg in configs[WALL]:
        mains = [c for c in configs["main"] if c["method"] == plan.main_method and c.get("recipe") is None
                 and c["epochs"] == STANDARD_EPOCHS and all(c[k] == cfg[k] for k in match)]
        if len(mains) != 1:
            raise ValueError(f"{cfg['run_name']} needs exactly one main-method job matching {match}")
        main = mains[0]
        directory = Path(main["output_dir"]) / main["run_name"]
        if not (directory / "run_record.json").is_file() or not (directory / "history.json").is_file():
            raise ValueError(f"main-method run {main['run_name']} has not finished")
        run_record, history = read(directory / "run_record.json"), read(directory / "history.json")
        if run_record.get("config_sha256") != train.config_sha256(main):
            raise ValueError(f"main-method run {main['run_name']} used a different configuration")
        limit = train.training_wall_seconds(run_record, history)
        filled.append(validate({**cfg, train.WALL_CLOCK_LIMIT: limit}))
    artifacts = {spec.configs / f"{c['run_name']}.json": c for c in filled}
    artifacts.update({spec.configs / f"{name}.queue.json": q for name, q in queues(WALL, filled).items()})
    _publish(artifacts)
    return {c["run_name"]: c[train.WALL_CLOCK_LIMIT] for c in filled}


def weak_dev_candidates():
    return [tag(m, x) for m in WEAK_DEV_METHODS for x in MULTIPLIERS]


def weak_dev_configs(spec, plan):
    require_files(spec, plan, ("weak_dev",))
    setting, out = spec.settings[DEV_SETTING], spec.out("weak_dev")
    configs = [validate(candidate_config(setting, plan, row, seed, "weak_dev", out))
               for row, seed in itertools.product(weak_dev_candidates(), DEV_SEEDS)]
    if len(configs) != EXPECTED_FITS["weak_dev"]:
        raise ValueError("weak_dev must contain eight fits")
    return configs


def write_weak_dev(spec):
    configs = weak_dev_configs(spec, spec.plan(weak=False))
    artifacts = {spec.configs / f"{c['run_name']}.json": c for c in configs}
    artifacts.update({spec.configs / f"{n}.queue.json": q for n, q in queues("weak_dev", configs).items()})
    _publish(artifacts)
    return configs


def weak_dev_audit(spec):
    """Select each weak-teacher baseline's multiplier on CUB development, exact ties to 0.25."""
    configs = weak_dev_configs(spec, spec.plan(weak=False))
    candidates, means = {}, {}
    for cfg in configs:
        directory = Path(cfg["output_dir"]) / cfg["run_name"]
        if read(directory / "config.json") != cfg:
            raise ValueError(f"unexpected configuration: {directory}")
        score, record, *_ , exact = macro_recall(directory, with_fraction=True)
        if record["config_sha256"] != train.config_sha256(cfg):
            raise ValueError(f"run record and configuration differ: {directory}")
        candidate = cfg["run_name"][len(spec.settings[DEV_SETTING].tag) + 1:].rsplit("_s", 1)[0]
        entry = candidates.setdefault(candidate, {"macro_recall_by_seed": [], "mean_macro_recall": None})
        entry["macro_recall_by_seed"].append(score)
        means[candidate] = means.get(candidate, Fraction(0)) + exact / len(DEV_SEEDS)
    for candidate, entry in candidates.items():
        entry["mean_macro_recall"] = float(means[candidate])
    methods = {}
    for method in WEAK_DEV_METHODS:
        options = [tag(method, x) for x in MULTIPLIERS]
        best = max(options, key=lambda c: means[c])
        methods[method] = {"selected_candidate": best, "multiplier": parse_candidate(best)[1]}
    x = methods[step3.ENTROPY_GATE]["multiplier"]
    methods[BUDGET] = {"selected_candidate": tag(BUDGET, x), "multiplier": x,
                       "source": "multiplier selected for region_entropy_gate"}
    return {"seeds": list(DEV_SEEDS), "setting": spec.settings[DEV_SETTING].tag,
            "rule": "highest mean validation macro recall over both seeds; exact ties to the first listed multiplier",
            "multipliers": list(MULTIPLIERS), "candidates": candidates, "methods": methods}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    parsers = {name: commands.add_parser(name) for name in
               ("prepare", "weak_dev", "weak_dev_audit", "configs", "matrix", "wallclock")}
    for sub in parsers.values():
        sub.add_argument("spec", type=Path)
    parsers["weak_dev_audit"].add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        spec = Spec(args.spec)
        if args.command == "prepare":
            plan = spec.plan(weak=spec.weak_path is not None and spec.weak_path.is_file())
            groups = ("weak_dev", *MATRIX_GROUPS, WALL)
            report = missing(spec, plan, groups)
            print(json.dumps({"groups": list(groups), "missing": report}, indent=2, ensure_ascii=False))
            return 1 if report else 0
        if args.command == "weak_dev":
            print("weak_dev", len(write_weak_dev(spec)), "fits", flush=True)
        elif args.command == "weak_dev_audit":
            result = weak_dev_audit(spec)
            dump(args.out, result)
            print(json.dumps(result["methods"], ensure_ascii=False), flush=True)
        elif args.command == "configs":
            configs = write_configs(spec)
            print(json.dumps({g: len(c) for g, c in configs.items()}), flush=True)
        elif args.command == "matrix":
            print(json.dumps(write_matrix(spec)), flush=True)
        else:
            print(json.dumps(write_wall_clock(spec)), flush=True)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
