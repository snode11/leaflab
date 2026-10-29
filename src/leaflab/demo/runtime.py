"""Task-bound CPU Compact inference; imports no ML until an admitted child call."""
import base64
from contextlib import contextmanager
import hashlib
import io
import math
import platform
import re
import struct
import time
from types import ModuleType

from . import assets

DemoError = assets.DemoError
require = assets.require
MAX_INPUT = 8 * 1024**2
MAX_PIXELS = 20_000_000
REQUEST = re.compile(r"[0-9a-f]{32}\Z")
PNG = b"\x89PNG\r\n\x1a\n"


def view_bounds(width, height):
    return [[0, 0, width, height]] + [
        [math.floor(x * width), math.floor(y * height), math.ceil((x + .5) * width), math.ceil((y + .5) * height)]
        for y in (0., .25, .5) for x in (0., .25, .5)]


def demo_readiness(root):
    tasks = []
    for task, name, count in (("tomato", "Tomato Compact", 3), ("flowers", "Flowers Study 1 B17", 102)):
        try:
            assets.admit(root, task, verify_weights=False)
            ready = True
        except DemoError:
            ready = False
        tasks.append(dict(task_id=task, display_name=name, ready=ready,
            status="available_unverified" if ready else "unavailable",
            reason="Pinned presence/source checked; weight admission and inference not run." if ready
                   else "Required pinned local demo assets unavailable.",
            model_id=assets.model_identity(task)["id"], class_count=count))
    return dict(schema="leaflab_demo_readiness_v1", default_task_id="tomato", tasks=tasks)


def _vector(value, count, *, probabilities=True):
    require(type(value) is list and len(value) == count and
            all(type(x) in (int, float) and math.isfinite(x) for x in value), "Invalid score vector.")
    if probabilities:
        require(all(0 <= x <= 1 for x in value) and abs(sum(value) - 1) <= 1e-5,
                "Invalid probability vector.")
    return value


def _close(actual, expected):
    return all(abs(a - e) <= 1e-5 + 1e-5 * abs(e) for a, e in zip(actual, expected))


def _softmax(logits):
    maximum = max(logits)
    values = [math.exp(x - maximum) for x in logits]
    total = sum(values)
    return [x / total for x in values]


def validate_demo_result(result, task_id, request_id, input_sha256, *, flower_arm="B"):
    """Parent-side closed data/identity checks; no model or image decoder import."""
    try:
        require(task_id in assets.CHECKPOINTS and type(request_id) is str and REQUEST.fullmatch(request_id)
                and type(input_sha256) is str and assets.HEX.fullmatch(input_sha256), "Invalid result binding.")
        fields = {"schema", "origin", "request_id", "task_id", "input", "prediction", "branches", "views",
                  "model", "runtime", "timing", "execution", "uncertainty", "limitations"}
        require(type(result) is dict and set(result) == fields, "Closed demo result required.")
        require(result["schema"] == "leaflab_demo_prediction_v1" and result["origin"] == "live_inference"
                and result["task_id"] == task_id and result["request_id"] == request_id, "Result origin/request/task differs.")
        image = result["input"]
        require(set(image) == {"sha256", "width", "height"} and image["sha256"] == input_sha256
                and type(image["width"]) is int and type(image["height"]) is int
                and min(image["width"], image["height"]) > 0
                and image["width"] * image["height"] <= MAX_PIXELS, "Result input identity/geometry differs.")
        model = result["model"]
        expected_model = assets.model_identity(task_id, flower_arm=flower_arm)
        extra_model_fields = {"model_state_sha256"} if task_id == "flowers" else {"checkpoint_receipt_sha256", "selection_sha256"}
        require(type(model) is dict and set(model) <= set(expected_model) | extra_model_fields
                and all(model.get(k) == v for k, v in expected_model.items())
                and all(type(model[k]) is str and assets.HEX.fullmatch(model[k]) for k in set(model) - set(expected_model)),
                "Pinned model/source/class-map/flags differ.")
        count = 102 if task_id == "flowers" else 3
        prediction = result["prediction"]
        require(set(prediction) == {"class_id", "label", "display_name", "probabilities"}, "Closed prediction required.")
        probs = _vector(prediction["probabilities"], count)
        chosen = prediction["class_id"]
        require(type(chosen) is int and 0 <= chosen < count and chosen == max(range(count), key=probs.__getitem__),
                "Predicted class/order differs.")
        label = f"class_{chosen}" if task_id == "flowers" else assets.TOMATO_LABELS[chosen]
        display = assets.FLOWER_NAMES[chosen] if task_id == "flowers" else assets.TOMATO_NAMES[chosen]
        require(prediction["label"] == label and prediction["display_name"] in (None, display), "Label/name differs.")
        runtime = result["runtime"]
        require(runtime["device"] == "cpu" and runtime["dtype"] == "float32" and type(runtime["threads"]) is int
                and runtime["threads"] == 2 and type(runtime["python"]) is str and runtime["python"].startswith("3.11.")
                and runtime["torch"].split("+")[0] == "2.11.0", "CPU runtime contract differs.")
        timing = result["timing"]
        require(type(timing["scope"]) is str and 0 < len(timing["scope"]) <= 300
                and type(timing["total_seconds"]) in (int, float) and math.isfinite(timing["total_seconds"])
                and timing["total_seconds"] >= 0, "Measured timing required.")
        for key, value in timing.items():
            if key.endswith("_seconds"):
                require(type(value) in (int, float) and math.isfinite(value) and value >= 0, "Invalid timing component.")
        require(result["execution"] == dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0)
                and all(type(value) is int for value in result["execution"].values()),
                "Unexpected student/teacher/controller execution.")
        require(result["uncertainty"] == dict(status="not_calibrated", score_semantics="uncalibrated_closed_set")
                and type(result["limitations"]) is list and result["limitations"]
                and all(type(x) is str and 0 < len(x) <= 500 for x in result["limitations"]), "Scope/certainty claim differs.")
        branches = result["branches"]
        base_branches = {"overview_probabilities", "detail_probabilities", "unavailable_reason"}
        all_branches = base_branches | {"overview_logits", "detail_logits"}
        require((set(branches) == all_branches if task_id == "flowers" else base_branches <= set(branches) <= all_branches),
                "Closed branch output required.")
        if task_id == "flowers" or result["views"]:
            require(set(branches) == all_branches, "Complete captured branch outputs required.")
            overview = _vector(branches["overview_probabilities"], count)
            detail = _vector(branches["detail_probabilities"], count)
            over_logits = _vector(branches["overview_logits"], count, probabilities=False)
            detail_logits = _vector(branches["detail_logits"], count, probabilities=False)
            require(branches["unavailable_reason"] is None and _close(overview, _softmax(over_logits))
                    and _close(detail, _softmax(detail_logits))
                    and _close(probs, [(a + b) * .5 for a, b in zip(overview, detail)]), "Original branch/fusion differs.")
            require(type(result["views"]) is list and len(result["views"]) == 10, "Ten actual views required.")
            for index, (view, bounds) in enumerate(zip(result["views"], view_bounds(image["width"], image["height"]))):
                require(set(view) == {"id", "index", "kind", "bounds", "width", "height", "mime", "data_base64", "origin", "rgb_sha256"}
                        and view["id"] == f"{request_id}:{index}" and type(view["index"]) is int and view["index"] == index
                        and view["kind"] == ("overview" if index == 0 else "detail") and view["bounds"] == bounds
                        and all(type(x) is int for x in view["bounds"])
                        and type(view["width"]) is int and type(view["height"]) is int
                        and view["width"] == view["height"] == 224
                        and view["origin"] == "live_preprocessing" and view["mime"] == "image/png"
                        and type(view["rgb_sha256"]) is str and assets.HEX.fullmatch(view["rgb_sha256"]), "Request-bound view geometry differs.")
                raw = base64.b64decode(view["data_base64"], validate=True)
                require(24 <= len(raw) <= 256 * 1024 and base64.b64encode(raw).decode() == view["data_base64"]
                        and raw.startswith(PNG) and raw[12:16] == b"IHDR" and struct.unpack(">II", raw[16:24]) == (224, 224),
                        "Invalid rendered view bytes.")
        else:
            require(result["views"] == [] and all(branches[k] is None for k in branches if k != "unavailable_reason")
                    and type(branches["unavailable_reason"]) is str and branches["unavailable_reason"], "Missing legacy evidence must be explicit.")
    except DemoError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
        raise DemoError("Invalid or mismatched demo result.") from error


def predict_demo(root, task_id, raw, request_id, *, capture_tomato=False, flower_arm="B"):
    require(task_id in assets.CHECKPOINTS and type(raw) is bytes and 0 < len(raw) <= MAX_INPUT
            and type(request_id) is str and REQUEST.fullmatch(request_id)
            and type(capture_tomato) is bool and (not capture_tomato or task_id == "tomato"),
            "Invalid demo input/task/request.")
    assets.model_identity(task_id, flower_arm=flower_arm)
    started = time.perf_counter()
    image = None
    try:
        document, files = assets.admit(root, task_id, verify_weights=True, flower_arm=flower_arm)
        admitted = time.perf_counter()
        image = _decode(raw, task_id)
        decoded = time.perf_counter()
        torch = _torch()
        previous_threads = torch.get_num_threads()
        previous_determinism = torch.are_deterministic_algorithms_enabled()
        try:
            torch.set_num_threads(2)
            torch.use_deterministic_algorithms(True)
            require(torch.get_default_dtype() == torch.float32, "Original float32 default required.")
            if task_id == "flowers":
                detail = _flowers(torch, document, files, raw, image, request_id, flower_arm=flower_arm)
            else:
                detail = _tomato(torch, root, files, raw, capture=capture_tomato,
                                 image=image, request_id=request_id)
            metadata = dict(python=platform.python_version(), torch=str(torch.__version__),
                            device="cpu", dtype="float32", threads=torch.get_num_threads())
        finally:
            torch.use_deterministic_algorithms(previous_determinism)
            torch.set_num_threads(previous_threads)
        result = dict(schema="leaflab_demo_prediction_v1", origin="live_inference", request_id=request_id,
            task_id=task_id, input=dict(sha256=hashlib.sha256(raw).hexdigest(), width=image.width, height=image.height),
            runtime=metadata, uncertainty=dict(status="not_calibrated", score_semantics="uncalibrated_closed_set"),
            limitations=["Closed-set scores are not calibrated confidence or validated unknown-input rejection.",
                         "Current CPU demo inference is distinct from the frozen CUDA scientific evaluation."], **detail)
        result["timing"].update(total_seconds=time.perf_counter() - started,
            admission_seconds=admitted - started, decode_seconds=decoded - admitted,
            scope="Asset admission, decode, dependency/model load, preprocessing, forward and view rendering; excludes result validation, child startup and HTTP/UI.")
        validate_demo_result(result, task_id, request_id, hashlib.sha256(raw).hexdigest(), flower_arm=flower_arm)
        return result
    except DemoError:
        raise
    except Exception as error:
        raise DemoError("CPU Compact inference failed; no saved result or alternate backend substituted.") from error
    finally:
        if image is not None:
            image.close()


def _image_modules():
    from PIL import Image, ImageOps
    return Image, ImageOps


def _decode(raw, task_id):
    try:
        Image, ImageOps = _image_modules()
        with Image.open(io.BytesIO(raw)) as source:
            require(source.format in ("JPEG", "PNG", "WEBP") and getattr(source, "n_frames", 1) == 1,
                    "Use a single-frame JPEG, PNG or WebP.")
            require(min(source.width, source.height) > 0 and source.width * source.height <= MAX_PIXELS,
                    "Image exceeds the decoded size bound.")
            if task_id == "tomato":
                require(min(source.width, source.height) >= 32, "Original Tomato minimum image size is 32 pixels.")
            source.load()
            return ImageOps.exif_transpose(source).convert("RGB")
    except DemoError:
        raise
    except Exception as error:
        raise DemoError("Unsupported or corrupt image.") from error


def _experiment_region(region, width=None, height=None):
    if region is None:
        return
    require(type(region) is list and len(region) == 4 and all(type(x) is int for x in region)
            and min(region) >= 0 and max(region) <= MAX_PIXELS
            and region[2] - region[0] >= 32 and region[3] - region[1] >= 32,
            "Use integer oriented bounds with both dimensions at least32 pixels.")
    if width is not None:
        require(region[2] <= width and region[3] <= height, "Region exceeds the oriented original.")


def _input_mime(raw):
    if raw.startswith(PNG):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return "image/webp"
    raise DemoError("Unsupported selected input encoding.")


def predict_tomato_experiment(root, raw, request_id, region, *, predictor=None):
    """Child-only exact oriented crop, then the unchanged single-forward recipe.

    The optional Python predictor is an operator test seam, never an HTTP field.
    No image or crop is persisted and a null region preserves the uploaded bytes.
    """
    require(type(raw) is bytes and 0 < len(raw) <= MAX_INPUT and type(request_id) is str
            and REQUEST.fullmatch(request_id), "Invalid experiment image/request.")
    _experiment_region(region)
    image = _decode(raw, "tomato")
    try:
        _experiment_region(region, image.width, image.height)
        original = dict(sha256=hashlib.sha256(raw).hexdigest(), width=image.width, height=image.height)
        if region is None:
            selected, width, height = raw, image.width, image.height
        else:
            cropped = image.crop(tuple(region))
            try:
                cropped.info.clear()  # Never carry original EXIF orientation into the new PNG.
                stream = io.BytesIO(); cropped.save(stream, format="PNG")
                selected, width, height = stream.getvalue(), cropped.width, cropped.height
            finally:
                cropped.close()
        require(0 < len(selected) <= MAX_INPUT, "Selected input exceeds the encoded byte bound.")
        actual = dict(sha256=hashlib.sha256(selected).hexdigest(), width=width, height=height,
                      mime=_input_mime(selected), data_base64=base64.b64encode(selected).decode())
    finally:
        image.close()
    if predictor is None:
        detail = predict_demo(root, "tomato", selected, request_id, capture_tomato=True)
    else:
        detail = predictor(root, "tomato", selected, request_id)
    result = dict(schema="leaflab_tomato_experiment_v1", origin="live_inference", request_id=request_id,
                  original=original, region=list(region) if region is not None else None,
                  input=actual, demo_result=detail)
    validate_tomato_experiment(result, request_id, original["sha256"], region)
    return result


def validate_tomato_experiment(result, request_id, original_sha256, region):
    """Parent checks bytes/identity/geometry; never import an image decoder/model."""
    try:
        require(type(request_id) is str and REQUEST.fullmatch(request_id)
                and type(original_sha256) is str and assets.HEX.fullmatch(original_sha256),
                "Invalid experiment binding.")
        require(type(result) is dict and set(result) == {"schema", "origin", "request_id", "original",
                "region", "input", "demo_result"} and result["schema"] == "leaflab_tomato_experiment_v1"
                and result["origin"] == "live_inference" and result["request_id"] == request_id,
                "Closed live experiment required.")
        original = result["original"]
        require(type(original) is dict and set(original) == {"sha256", "width", "height"}
                and original["sha256"] == original_sha256
                and all(type(original[k]) is int and original[k] >= 32 for k in ("width", "height"))
                and original["width"] * original["height"] <= MAX_PIXELS, "Original identity/geometry differs.")
        _experiment_region(region, original["width"], original["height"])
        _experiment_region(result["region"], original["width"], original["height"])
        require(result["region"] == region, "Requested region differs.")
        actual = result["input"]
        require(type(actual) is dict and set(actual) == {"sha256", "width", "height", "mime", "data_base64"}
                and type(actual["data_base64"]) is str
                and 0 < len(actual["data_base64"]) <= 4 * ((MAX_INPUT + 2) // 3), "Closed bounded input required.")
        raw = base64.b64decode(actual["data_base64"], validate=True)
        require(0 < len(raw) <= MAX_INPUT and base64.b64encode(raw).decode() == actual["data_base64"]
                and actual["sha256"] == hashlib.sha256(raw).hexdigest() and actual["mime"] == _input_mime(raw),
                "Actual input bytes/hash/encoding differs.")
        width, height = ((original["width"], original["height"]) if region is None
                         else (region[2] - region[0], region[3] - region[1]))
        require(type(actual["width"]) is int and type(actual["height"]) is int
                and (actual["width"], actual["height"]) == (width, height), "Selected input geometry differs.")
        if region is None:
            require(actual["sha256"] == original_sha256, "Baseline must preserve original bytes.")
        else:
            require(actual["mime"] == "image/png" and len(raw) >= 24 and raw[12:16] == b"IHDR"
                    and struct.unpack(">II", raw[16:24]) == (width, height), "Selected PNG geometry differs.")
        validate_demo_result(result["demo_result"], "tomato", request_id, actual["sha256"])
        require(len(result["demo_result"]["views"]) == 10, "Actual experiment inputs/branches required.")
        require(result["demo_result"]["input"] == {k: actual[k] for k in ("sha256", "width", "height")},
                "Prediction does not belong to the selected input.")
    except DemoError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
        raise DemoError("Invalid or mismatched experiment result.") from error


def _torch():
    import importlib.metadata
    import torch
    require(platform.python_version().startswith("3.11.") and str(torch.__version__).split("+")[0] == "2.11.0",
            "Pinned Python3.11/Torch2.11 CPU runtime required.")
    for name, expected in (("torchvision", "0.26.0"), ("numpy", "1.26.4"), ("Pillow", "12.2.0")):
        require(importlib.metadata.version(name).split("+")[0] == expected, "Pinned local dependency version required.")
    return torch


def _load_flower_source(raw, path):
    module = ModuleType("_leaflab_demo_original_flower_model")
    module.__file__ = str(path)
    # Compile exactly the authenticated original source, never an unverified pyc.
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def _flags(model):
    return {name: parameter.requires_grad for name, parameter in model.named_parameters()}


def _state_sha(model):
    digest = hashlib.sha256()
    for name, value in sorted(model.state_dict().items()):
        digest.update(name.encode())
        digest.update(str(value.dtype).encode())
        digest.update(str(tuple(value.shape)).encode())
        digest.update(value.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def _render_views(torch, normalized, width, height, request_id):
    Image, _ = _image_modules()
    # The inverse is for display only. The forward receives this same normalized
    # tensor; no second crop/resize or prediction path generates the evidence.
    mean = normalized.new_tensor([.485, .456, .406])[None, :, None, None]
    std = normalized.new_tensor([.229, .224, .225])[None, :, None, None]
    pixels = ((normalized.detach().cpu() * std + mean).clamp(0, 1) * 255).round().to(torch.uint8)
    views = []
    for index, bounds in enumerate(view_bounds(width, height)):
        image = Image.fromarray(pixels[index].permute(1, 2, 0).numpy())
        try:
            stream = io.BytesIO()
            image.save(stream, format="PNG")
            views.append(dict(id=f"{request_id}:{index}", index=index, kind="overview" if index == 0 else "detail",
                bounds=bounds, width=224, height=224, mime="image/png", origin="live_preprocessing",
                data_base64=base64.b64encode(stream.getvalue()).decode(),
                rgb_sha256=hashlib.sha256(image.tobytes()).hexdigest()))
        finally:
            image.close()
    return views


def _flowers(torch, document, files, raw, image, request_id, *, flower_arm="B"):
    started = time.perf_counter()
    identity = assets.model_identity("flowers", flower_arm=flower_arm)
    source = _load_flower_source(files["model_source"]["raw"], files["model_source"]["path"])
    model = source.build_model(files["initializer"]["path"], condition="compact", seed=17)
    flags = document["flower_parameter_flags"]
    require(_flags(model) == flags, "Original constructor parameter flags differ.")
    state = torch.load(io.BytesIO(files["checkpoint"]["raw"]), map_location="cpu", weights_only=True)
    require(type(state) is dict and state.get("task_id") == "leaflab_flowers102_view_transfer_v1"
            and state.get("condition") == identity["training_condition"] and state.get("seed") == 17
            and state.get("epoch") == identity["selected_epoch"]
            and state.get("binding") == assets.parse_json(files["binding"]["raw"])
            and state.get("recipe") == assets.parse_json(files["recipe"]["raw"])
            and "model_state" in state and "optimizer_state" not in state, "Selected Flowers arm metadata differs.")
    model.load_state_dict(state["model_state"], strict=True)
    del state
    model.eval()
    require(_flags(model) == flags, "Flags changed on strict restore/eval.")
    model = model.to(device="cpu", dtype=torch.float32)
    require(_flags(model) == flags and sum(p.numel() for p in model.parameters()) == 1114194
            and all(p.device.type == "cpu" and p.dtype == torch.float32 for p in model.parameters())
            and all(torch.isfinite(value).all() for value in model.state_dict().values()), "Finite original CPU model required.")
    before = _state_sha(model)
    loaded = time.perf_counter()
    normalized = source.normalized_views(raw, condition="compact")
    require(tuple(normalized.shape) == (10, 3, 224, 224) and normalized.dtype == torch.float32
            and normalized.device.type == "cpu", "Original ten-view float32 preprocessing required.")
    prepared = time.perf_counter()
    with torch.inference_mode():
        output = model(normalized.unsqueeze(0))
        for key in ("overview_logits", "detail_logits", "probabilities"):
            require(tuple(output[key].shape) == (1, 102) and output[key].dtype == torch.float32
                    and output[key].device.type == "cpu", "Original finite 102-class outputs required.")
        probabilities = output["probabilities"][0].tolist()
        overview = output["overview_logits"].softmax(-1)[0].tolist()
        detail = output["detail_logits"].softmax(-1)[0].tolist()
        overview_logits = output["overview_logits"][0].tolist()
        detail_logits = output["detail_logits"][0].tolist()
    forwarded = time.perf_counter()
    require(_flags(model) == flags and _state_sha(model) == before, "Model flags/state changed during inference.")
    views = _render_views(torch, normalized, image.width, image.height, request_id)
    rendered = time.perf_counter()
    chosen = max(range(102), key=probabilities.__getitem__)
    identity["model_state_sha256"] = before
    return dict(prediction=dict(class_id=chosen, label=f"class_{chosen}", display_name=assets.FLOWER_NAMES[chosen],
                                probabilities=probabilities),
        branches=dict(overview_probabilities=overview, detail_probabilities=detail,
                      overview_logits=overview_logits, detail_logits=detail_logits, unavailable_reason=None),
        views=views, model=identity,
        timing=dict(model_load_seconds=loaded - started, preprocessing_seconds=prepared - loaded,
                    forward_seconds=forwarded - prepared, view_render_seconds=rendered - forwarded),
        execution=dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0))


@contextmanager
def _tomato_backend(root):
    from leaflab.models.legacy import LegacyScope
    with LegacyScope(root) as scope:
        yield scope.backends().create_backend("compact", root)


def _tomato(torch, root, files, raw, *, capture=False, image=None, request_id=None):
    started = time.perf_counter()
    with _tomato_backend(root) as backend:
        expected = dict(checkpoint_sha256=assets.CHECKPOINTS["tomato"],
            checkpoint_receipt_sha256=files["receipt"]["sha256"], selection_sha256=files["selection"]["sha256"],
            source_manifest_sha256=assets.SOURCE_SHA["tomato"], arm="cross_source", primary_seed=20260926,
            preprocess_identity=assets.TOMATO_RECIPE, device="cpu", dtype="float32")
        require(backend.identity == expected, "Accepted Tomato Compact identity differs.")
        loaded = time.perf_counter()
        calls = [0]
        observed = {}
        def counted(module, inputs, output):
            calls[0] += 1
            if capture:
                require(calls[0] == 1 and len(inputs) == 1 and tuple(inputs[0].shape) == (1, 10, 3, 224, 224)
                        and inputs[0].dtype == torch.float32 and inputs[0].device.type == "cpu",
                        "Actual single-forward ten-input tensor required.")
                require(type(output) is dict, "Original Tomato tensor output required.")
                for key in ("preview_logits", "detail_logits", "fusion_probs"):
                    value = output[key]
                    require(tuple(value.shape) == (1, 3) and value.dtype == torch.float32
                            and value.device.type == "cpu" and torch.isfinite(value).all(),
                            "Original finite three-class branch output required.")
                # Observe this forward's inputs/outputs; never prepare or forward a second time.
                observed.update(normalized=inputs[0][0].detach(),
                    overview_logits=output["preview_logits"][0].tolist(),
                    detail_logits=output["detail_logits"][0].tolist(),
                    overview_probabilities=output["preview_logits"].softmax(-1)[0].tolist(),
                    detail_probabilities=output["detail_logits"].softmax(-1)[0].tolist(),
                    fusion=output["fusion_probs"][0].tolist())
        handle = backend.model.register_forward_hook(counted)
        try:
            output = backend.predict_bytes(raw)
        finally:
            handle.remove()
        forwarded = time.perf_counter()
        require(calls[0] == 1 and output["labels"] == list(assets.TOMATO_LABELS), "Original Tomato forward/class order differs.")
        probabilities = output["probabilities"]
        chosen = max(range(3), key=probabilities.__getitem__)
        require(output["predicted_label"] == assets.TOMATO_LABELS[chosen], "Original Tomato prediction differs.")
        identity = assets.model_identity("tomato")
        identity.update(checkpoint_receipt_sha256=expected["checkpoint_receipt_sha256"],
                        selection_sha256=expected["selection_sha256"])
        branches = dict(overview_probabilities=None, detail_probabilities=None, overview_logits=None,
                        detail_logits=None, unavailable_reason="Accepted CompactBackend returns final scores only; original branch/view artifacts are not exposed.")
        views = []
        timing = dict(model_load_seconds=loaded - started, legacy_predict_seconds=forwarded - loaded)
        if capture:
            require(observed and _close(probabilities, observed["fusion"]),
                    "Observed forward differs from the original backend prediction.")
            branches = {key: observed[key] for key in ("overview_probabilities", "detail_probabilities",
                                                       "overview_logits", "detail_logits")}
            branches["unavailable_reason"] = None
            views = _render_views(torch, observed["normalized"], image.width, image.height, request_id)
            timing["view_render_seconds"] = time.perf_counter() - forwarded
        return dict(prediction=dict(class_id=chosen, label=assets.TOMATO_LABELS[chosen],
                                    display_name=assets.TOMATO_NAMES[chosen], probabilities=probabilities),
            branches=branches, views=views, model=identity, timing=timing,
            execution=dict(student_forward_calls=calls[0], teacher_forward_calls=0, controller_calls=0))
