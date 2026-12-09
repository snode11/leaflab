"""RAVD method names, required parameters and unscaled loss components."""
from __future__ import annotations

import math

import torch

from . import baselines, losses, perms, single_diag, single_rrc


_PARAMS = {
    "L": (), "A": (), "B": (), "Vmean": (), "Vfixed": (), "Vepoch": (), "weighted": (),
    "dravd": ("beta_nc",),
    "dkd": ("alpha", "beta", "target_mode", "warmup_epochs"),
    "ls": ("kd_weight",),
    "sdd": ("weight_mode",),
    "ferkd": ("score_type", "score_T", "lower", "calib_upper", "upper", "apply_to",
              "epsilon", "denominator"),
    "C": (), "D": ("salt",), "M": (), "C_w": (),
}
_OPTIONAL_PARAMS = {"A": ("kd_weight", "global_target", "online_rrc", "label_smoothing"),
                    "ferkd": ("calib_T",), "ls": ("T",)}
FERKD_COUNTS = ("dropped", "calibrated", "kept")


def validate_method(method: str, method_params: dict) -> None:
    if method not in _PARAMS:
        raise ValueError(f"unknown method {method!r}")
    if not isinstance(method_params, dict):
        raise ValueError("method_params must be a dict")
    required = set(_PARAMS[method])
    missing = required - method_params.keys()
    unknown = method_params.keys() - required.union(_OPTIONAL_PARAMS.get(method, ()))
    if missing or unknown:
        raise ValueError(f"{method} method_params: missing {sorted(missing)}, unknown {sorted(unknown)}")
    if "online_rrc" in method_params:
        single_rrc.validate(method_params)
    if "global_target" in method_params:
        single_diag.validate_options(method, method_params)
    if method == "A" and "kd_weight" in method_params:
        weight = method_params["kd_weight"]
        if type(weight) not in (int, float) or not 0 <= weight <= 1:
            raise ValueError("A kd_weight must be a number in [0, 1]")
    if method == "A" and "label_smoothing" in method_params:
        smoothing = method_params["label_smoothing"]
        if type(smoothing) not in (int, float) or not 0 <= smoothing < 1 or not math.isfinite(smoothing):
            raise ValueError("A label_smoothing must be a finite number in [0, 1)")
    if method == "dkd" and not method_params["warmup_epochs"] > 0:
        raise ValueError("warmup_epochs must be positive")
    if method == "ferkd" and "calib_T" in method_params:
        baselines._validate_calib_T(method_params["calib_T"])
    if method == "ls" and "T" in method_params:
        temperature = method_params["T"]
        if type(temperature) not in (float, int) or not math.isfinite(temperature) or temperature <= 0:
            raise ValueError("ls T must be a finite positive number")
    if method == "dravd":
        beta_nc = method_params["beta_nc"]
        if type(beta_nc) not in (float, int) or not math.isfinite(beta_nc) or beta_nc <= 0:
            raise ValueError("beta_nc must be a finite positive number")


def _mapping(t_views, batch, salt, epoch=None):
    table = perms.cycle_table(batch["image_ids"], salt, epoch)
    return torch.as_tensor(table, device=t_views.device)


def _view_term(method, params, out, batch, epoch, components):
    teacher = batch["t_views"]
    args = (teacher, out["s_over"], out["s_det"])
    if method == "dravd":
        return "V", losses.decoupled_view_kd(*args, batch["y"], batch["weights"], batch["weights_nc"],
                                             params["beta_nc"])
    if method == "dkd":
        targets = baselines.dkd_targets(batch["y"], teacher, params["target_mode"])
        warmup = min(epoch / params["warmup_epochs"], 1.0)
        return method, baselines.dkd_view(*args, targets, params["alpha"], params["beta"], warmup=warmup)
    if method == "ls":
        return method, baselines.ls_view(*args, **params)
    if method == "sdd":
        weights = baselines.sdd_weights(teacher, batch["y"], params["weight_mode"])
        return method, baselines.sdd_view(*args, weights)
    if method == "ferkd":
        scores = baselines.ferkd_scores(teacher, batch["y"], params["score_type"], params["score_T"])
        plan = baselines.ferkd_plan(scores, params["lower"], params["calib_upper"], params["upper"],
                                    params["apply_to"])
        components.update({name: float(count) for name, count in baselines.ferkd_stats(plan).items()})
        return method, baselines.ferkd_view(*args, batch["y"], plan, params["epsilon"],
                                            denominator=params["denominator"], calib_T=params.get("calib_T"))

    options = {}
    if method == "Vmean":
        options["local_targets"] = losses.mean_local_targets(teacher)
    elif method in ("Vfixed", "Vepoch"):
        mapping = (_mapping(teacher, batch, perms.SALT_VFIXED) if method == "Vfixed"
                   else _mapping(teacher, batch, perms.SALT_VEPOCH, epoch))
        options["local_targets"] = losses.permuted_local_targets(teacher, mapping)
    elif method in ("weighted", "C_w"):
        options["local_weights"] = batch["weights"]
    return "V", losses.view_kd(*args, **options)


def build_objective(method: str, method_params: dict, coef_a: float, coef_b: float):
    """Return objective(out, batch, epoch), reporting each term used by this method."""
    validate_method(method, method_params)
    params = method_params.copy()

    def objective(out, batch, epoch) -> tuple[torch.Tensor, dict[str, float]]:
        if epoch < 1:
            raise ValueError("epoch numbering starts at 1")
        over, pooled, y = out["s_over"], out["pooled"], batch["y"]
        if method == "L":
            hard = losses.hard_loss(over, pooled, y)
            return hard, {"H": hard.detach().item()}

        if method == "A":
            weight = params.get("kd_weight", losses.GLOBAL_COEF)
            hard = losses.hard_loss(over, pooled, y, label_smoothing=params.get("label_smoothing", 0.0))
            kd = losses.global_kd(batch["t_glob"], over, pooled)
            return (1 - weight) * hard + weight * kd, {"H": hard.item(), "K": kd.item()}

        total = losses.base_objective(batch["t_glob"], over, pooled, y)
        with torch.no_grad():
            components = {"H": losses.hard_loss(over, pooled, y).item(),
                          "K": losses.global_kd(batch["t_glob"], over, pooled).item()}
        name, view = _view_term(method, params, out, batch, epoch, components)
        components[name] = view.detach().item()
        total = total + coef_a * view
        if method in ("C", "D", "M", "C_w"):
            teacher = batch["t_views"]
            options = {}
            if method == "D":
                options["mapping"] = _mapping(teacher, batch, params["salt"], epoch)
            elif method == "M":
                options["mean"] = True
            elif method == "C_w":
                options["local_weights"] = batch["weights"]
            relative = losses.relative_kd(teacher, over, out["s_det"], **options)
            components["R"] = relative.detach().item()
            total = total + coef_b * relative
        return total, components

    return objective
