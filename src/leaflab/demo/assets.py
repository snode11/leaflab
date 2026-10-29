"""Operator-frozen, metadata-only demo admission. No ML imports or downloads."""
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat

MANIFEST_PATH = "outputs/final_demo/20261021/demo-assets.json"
MANIFEST_SHA256 = "c0732594e5e3e3b6dfb11def9dbe1b5d3a087f706e3ec461b197feab595b4d2b"
CHECKPOINTS = {
    "tomato": "cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad",
    "flowers": "b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd",
}
SOURCE_SHA = {
    "tomato": "100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f",
    "flowers": "d588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1",
}
FLOWER_FLAGS_SHA = "35206ae74ebad289a66bc5cc40a01736db96d407927b446870d0d008dbc33a77"
FLOWER_A17_SHA256 = "4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e"
FLOWER_A17_BYTES = 4_583_051
FLOWER_NAMES = tuple(["pink primrose","hard-leaved pocket orchid","canterbury bells","sweet pea","english marigold","tiger lily","moon orchid","bird of paradise","monkshood","globe thistle","snapdragon","colt's foot","king protea","spear thistle","yellow iris","globe-flower","purple coneflower","peruvian lily","balloon flower","giant white arum lily","fire lily","pincushion flower","fritillary","red ginger","grape hyacinth","corn poppy","prince of wales feathers","stemless gentian","artichoke","sweet william","carnation","garden phlox","love in the mist","mexican aster","alpine sea holly","ruby-lipped cattleya","cape flower","great masterwort","siam tulip","lenten rose","barbeton daisy","daffodil","sword lily","poinsettia","bolero deep blue","wallflower","marigold","buttercup","oxeye daisy","common dandelion","petunia","wild pansy","primula","sunflower","pelargonium","bishop of llandaff","gaura","geranium","orange dahlia","pink-yellow dahlia?","cautleya spicata","japanese anemone","black-eyed susan","silverbush","californian poppy","osteospermum","spring crocus","bearded iris","windflower","tree poppy","gazania","azalea","water lily","rose","thorn apple","morning glory","passion flower","lotus","toad lily","anthurium","frangipani","clematis","hibiscus","columbine","desert-rose","tree mallow","magnolia","cyclamen","watercress","canna lily","hippeastrum","bee balm","ball moss","foxglove","bougainvillea","camellia","mallow","mexican petunia","bromelia","blanket flower","trumpet creeper","blackberry lily"])
TOMATO_LABELS = ("early_blight", "late_blight", "leaf_mold")
TOMATO_NAMES = ("Early blight", "Late blight", "Leaf mold")
TOMATO_RECIPE = dict(schema_version=1, recipe="leaf_cross_source_ten224_v1", image_size=224,
                    view_count=10, views="original overview plus nine fixed overlapping tiles",
                    normalization="ImageNet mean/std", fusion="equal overview/detail probabilities",
                    source="experiments.leaf_reference.cross_source_data.image_views")
HEX = re.compile(r"[0-9a-f]{64}\Z")
REQUIRED = {
    "tomato": {"checkpoint", "receipt", "selection", "source_manifest", "backend_source", "incumbent_source"},
    "flowers": {"checkpoint", "initializer", "model_source", "binding", "recipe"},
}


class DemoError(ValueError):
    """Safe demo refusal: no stored-result, download or alternate-model fallback."""


def require(value, message):
    if not value:
        raise DemoError(message)


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def parse_json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "Duplicate operator metadata key.")
            result[key] = value
        return result

    def number(text):
        value = float(text)
        require(math.isfinite(value), "Nonfinite operator metadata.")
        return value

    def nonfinite(text):
        raise DemoError("Nonfinite operator metadata.")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_float=number,
                          parse_constant=nonfinite)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise DemoError("Invalid operator metadata.") from error


def regular_path(root, relative):
    require(isinstance(relative, str) and "\\" not in relative, "Invalid pinned asset path.")
    part = PurePosixPath(relative)
    require(not part.is_absolute() and relative == part.as_posix() and
            not any(x in ("", ".", "..") for x in relative.split("/")), "Pinned path escape refused.")
    path = root / relative
    require(path.resolve() == path and path.is_relative_to(root), "Pinned symlink/escape refused.")
    value = path.lstat()
    require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1, "Pinned asset must be a regular file.")
    return path, value


def read_file(path, limit):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            "Pinned file type/size refused.")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        def identity(value):
            return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns
        require(identity(before) == identity(os.fstat(fd)), "Pinned file changed before read.")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            raw = stream.read(limit + 1)
            require(len(raw) == before.st_size and identity(before) == identity(os.fstat(stream.fileno()))
                    and identity(before) == identity(path.lstat()), "Pinned file changed during read.")
        return raw
    finally:
        if fd is not None:
            os.close(fd)


def model_identity(task_id, *, flower_arm="B"):
    require(task_id in CHECKPOINTS, "Unknown demo task.")
    require(flower_arm in ("A", "B") and (task_id == "flowers" or flower_arm == "B"),
            "Unknown Flowers demo arm.")
    common = dict(id="flowers_fixed:view_matched:17" if task_id == "flowers" else "tomato_compact:cross_source:20260926",
                  checkpoint_sha256=CHECKPOINTS[task_id], source_sha256=SOURCE_SHA[task_id],
                  preprocessing_id="flowers102_original_ten224_v1" if task_id == "flowers" else "leaf_cross_source_ten224_v1",
                  class_map_sha256=canonical_sha(FLOWER_NAMES if task_id == "flowers" else TOMATO_LABELS))
    if task_id == "flowers":
        ordinary = flower_arm == "A"
        common.update(id="flowers_fixed:ordinary:17" if ordinary else common["id"],
                      checkpoint_sha256=FLOWER_A17_SHA256 if ordinary else common["checkpoint_sha256"],
                      training_condition="ordinary" if ordinary else "view_matched", seed=17,
                      selected_epoch=15 if ordinary else 20,
                      parameter_flags_sha256=FLOWER_FLAGS_SHA, architecture="Compact102")
    else:
        common.update(arm="cross_source", primary_seed=20260926)
    return common


def admit(root, task_id, *, verify_weights, flower_arm="B"):
    require(task_id in REQUIRED, "Unknown demo task.")
    identity = model_identity(task_id, flower_arm=flower_arm)
    try:
        root = Path(root)
        require(root.is_absolute() and root.resolve() == root and root.is_dir(), "Trusted absolute demo root required.")
        manifest, _ = regular_path(root, MANIFEST_PATH)
        raw = read_file(manifest, 128 * 1024)
        require(hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256, "Operator manifest identity changed.")
        document = parse_json(raw)
        require(document.get("schema") == "leaflab_demo_assets_v1" and set(document["tasks"]) == set(REQUIRED),
                "Closed demo task metadata required.")
        require(document["flower_names"] == list(FLOWER_NAMES) and len(FLOWER_NAMES) == 102,
                "Flower display-name order changed.")
        require(canonical_sha(document["flower_parameter_flags"]) == FLOWER_FLAGS_SHA,
                "Flower parameter flag authority changed.")
        files = document["tasks"][task_id]["files"]
        require(REQUIRED[task_id] <= set(files), "Required pinned assets absent.")
        require(files["checkpoint"]["sha256"] == CHECKPOINTS[task_id], "Checkpoint/task mismatch.")
        if task_id == "flowers" and flower_arm == "A":
            reference = document["reference_A17"]
            require(type(reference) is dict and set(reference) == {
                    "arm", "condition", "seed", "selected_epoch", "path", "bytes", "sha256"}
                    and reference["arm"] == "A" and reference["condition"] == "ordinary"
                    and reference["seed"] == 17 and reference["selected_epoch"] == 15
                    and reference["bytes"] == FLOWER_A17_BYTES
                    and reference["sha256"] == identity["checkpoint_sha256"], "Selected A17 metadata differs.")
            # Same authenticated source/initializer/recipe; only the selected
            # checkpoint changes. The old B endpoint need not have A available.
            files = dict(files, checkpoint={key: reference[key] for key in ("path", "bytes", "sha256")})
            files["checkpoint"]["weight"] = True
        source_role = "model_source" if task_id == "flowers" else "source_manifest"
        require(files[source_role]["sha256"] == SOURCE_SHA[task_id], "Source/task mismatch.")
        admitted = {}
        for role, pin in files.items():
            require(set(pin) == {"path", "bytes", "sha256", "weight"} and type(pin["bytes"]) is int
                    and 0 < pin["bytes"] <= 16 * 1024**2 and isinstance(pin["sha256"], str)
                    and HEX.fullmatch(pin["sha256"]) and type(pin["weight"]) is bool, "Invalid pinned asset entry.")
            require(pin["weight"] == (role in ("checkpoint", "initializer")), "Invalid asset read policy.")
            path, value = regular_path(root, pin["path"])
            require(value.st_size == pin["bytes"], "Pinned asset size changed.")
            data = None
            if verify_weights or not pin["weight"]:
                data = read_file(path, 16 * 1024**2 if pin["weight"] else 1024**2)
                require(hashlib.sha256(data).hexdigest() == pin["sha256"], "Pinned asset SHA-256 changed.")
            admitted[role] = dict(path=path, raw=data, sha256=pin["sha256"])
        return document, admitted
    except DemoError:
        raise
    except (OSError, KeyError, TypeError, AttributeError) as error:
        raise DemoError("Required pinned demo assets unavailable.") from error
