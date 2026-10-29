"""A bounded visual catalogue over existing, pinned local photographs.

No image decoder, model, download, similarity index or filesystem path from HTTP.
Catalogue references are training examples, not an explanation of a prediction.
"""
import copy
import json
from pathlib import Path
import re
import threading

from leaflab.demo import assets
from leaflab.storage import StorageError
from .context_demo import RESULT_PATH, PINS as CONTEXT_PINS
from .tomato_review import TomatoReviewService, PUBLIC, SOURCE_PINS as PUBLIC_PINS
from leaflab.studies.teaching_cases import TeachingCasesService, SOURCES as FLOWER_OUTCOME_SOURCES

SCHEMA = "leaflab_field_guide_catalog_v1"
PREFIX = "/api/demo/field-guide"
FLOWER_BASE = "outputs/datasets/flowers102_official_20261015"
FLOWER_PINS = {
    FLOWER_BASE + "/train-val.json": "ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de",
    FLOWER_BASE + "/held-test.json": "0c66ca1742b37eb5dab7fd1ec98c5b073abcde6a2a640277b8841b9a4dafcb61",
}
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
MAX_IMAGE_BYTES = 2 * 1024**2


class FieldGuideAssetError(ValueError):
    def __init__(self, message="The exact guide asset is unavailable. No replacement image was used.", status=503):
        super().__init__(message)
        self.status = status


def require(value):
    if not value:
        raise FieldGuideAssetError("The guide catalogue failed its identity or class-membership check.")


def _source(root, path, pin):
    file, _ = assets.regular_path(root, path)
    raw = assets.read_file(file, 4 * 1024**2)
    import hashlib
    require(hashlib.sha256(raw).hexdigest() == pin)
    return assets.parse_json(raw)


def selected_flower_outcomes(rows):
    """Only join the three declared examples to their actual seed/photo rows."""
    selected = {}
    for image_id, label in ((74,76),(254,72),(4,76)):
        matches = [r for r in rows if r.get("image_id") == image_id and r.get("seed") == 17]
        require(len(matches) == 1 and matches[0]["reference_class"] == label)
        matched = matches[0]["reference_match"]
        require(set(matched) == {"baseline","candidate"} and all(type(v) is bool for v in matched.values()))
        selected[image_id] = dict(contrast="B-A",seed=17,baseline_correct=matched["baseline"],candidate_correct=matched["candidate"])
    return selected


def _catalogue(root):
    """Deterministic selection from source labels; never rank by model scores."""
    images = {}
    public, cohort, raw = TomatoReviewService(root)._public()
    native = {r["id"]: r for r in (json.loads(line) for line in raw["run-direct/predictions.jsonl"].splitlines())}
    public_rows = {r["id"]: r for r in cohort["records"]}
    examples = []
    order = ["eppo-8363", "bugwood-5632433", "commons-61514768"]
    order += sorted(set(public_rows) - set(order))
    for key in order:
        case = public_rows[key]
        image_id = "tomato-" + key
        images[image_id] = dict(path=case["path"], sha256=case["sha256"], bytes=case["bytes"], mime="image/jpeg")
        label = case["label"]
        class_id = assets.TOMATO_LABELS.index(label)
        examples.append(dict(id=key, title=case["title"], image_id=image_id,
            sha256=case["sha256"], bytes=case["bytes"], mime="image/jpeg", width=case["width"], height=case["height"],
            reference=dict(class_id=class_id, label=label, display_name=assets.TOMATO_NAMES[class_id],
                tier=case["reference_tier"], source=case["source_id"]),
            credit=case["artist"], rights=case["rights"], source_url=case["source_url"], saved_result=native[key]["result"]))
    context = _source(root, RESULT_PATH + "/cohort.json", CONTEXT_PINS["cohort.json"])["records"]
    references = []
    for class_id, label in enumerate(assets.TOMATO_LABELS):
        chosen = sorted((r for r in context if r["label_id"] == label and r["split"] == "train"), key=lambda r:r["image_id"])[:2]
        require(len(chosen) == 2)
        for index, row in enumerate(chosen):
            key = f"tomato-reference-{class_id}-{index}"
            original = row["original"]
            images[key] = dict(path=original["path"], sha256=original["sha256"], bytes=original["bytes"], mime="image/jpeg")
            references.append(dict(id=key, image_id=key, class_id=class_id,
                display_name=assets.TOMATO_NAMES[class_id], split="train", credit="PlantVillage training catalogue",
                rights="Private educational use; preserve the original dataset attribution and licence. Not a diagnostic reference standard."))
    tomato = dict(task_id="tomato", display_name="Tomato", class_names=list(assets.TOMATO_NAMES),
        examples=examples, references=references, study_path="/tomato/public-check",
        scope="Three known leaf-condition categories; public-source labels are not confirmed diagnoses. All ten public examples remain available.")

    train = _source(root, FLOWER_BASE + "/train-val.json", FLOWER_PINS[FLOWER_BASE + "/train-val.json"])["rows"]
    test = _source(root, FLOWER_BASE + "/held-test.json", FLOWER_PINS[FLOWER_BASE + "/held-test.json"])["rows"]
    require(len(train) == 2040 and len(test) == 6149)
    test_rows = {r["image_id"]:r for r in test}
    historical = selected_flower_outcomes(TeachingCasesService(root)._read()["b-a"]["records"])
    flower_examples = []
    for key, label in ((74,76),(254,72),(4,76)):
        row = test_rows[key]
        require(row["label"] == label and row["split"] == "test")
        image_id = f"flowers-{key}"
        images[image_id] = dict(path=FLOWER_BASE + "/images/" + row["path"], sha256=row["sha256"], bytes=row["bytes"], mime="image/jpeg")
        flower_examples.append(dict(id=image_id, title=assets.FLOWER_NAMES[label].title(), image_id=image_id,
            sha256=row["sha256"], bytes=row["bytes"], mime="image/jpeg", width=row["width"], height=row["height"],
            reference=dict(class_id=label, label=f"class_{label}", display_name=assets.FLOWER_NAMES[label],
                tier="dataset_reference", source="Oxford Flowers 102 official test"),
            credit="Oxford Flowers 102 / original photographer", rights="Private educational use; original photograph rights retained.",
            source_url="https://www.robots.ox.ac.uk/~vgg/data/flowers/102/",
            saved_outcome=historical[key]))
    flower_refs = []
    for label, name in enumerate(assets.FLOWER_NAMES):
        chosen = sorted((r for r in train if r["label"] == label and r["split"] == "train"), key=lambda r:r["image_id"])[:2]
        require(len(chosen) == 2)
        for row in chosen:
            key = f"flower-reference-{row['image_id']}"
            images[key] = dict(path=FLOWER_BASE + "/images/" + row["path"], sha256=row["sha256"], bytes=row["bytes"], mime="image/jpeg")
            flower_refs.append(dict(id=key, image_id=key, class_id=label, display_name=name, split="train",
                credit=f"Oxford Flowers 102 · training photograph {row['image_id']}",
                rights="Private educational use; original photograph rights retained."))
    flowers = dict(task_id="flowers", display_name="Flowers", class_names=list(assets.FLOWER_NAMES), examples=flower_examples,
        references=flower_refs, study_path="/flowers/phases/fixed",
        scope="A and B are separately trained Compact models. New CPU answers are not new benchmark findings; reference images are a class catalogue, not similarity search.")
    return dict(schema=SCHEMA, default_task_id="tomato", tasks=[tomato,flowers],
        source_pins={**FLOWER_PINS,RESULT_PATH+"/cohort.json":CONTEXT_PINS["cohort.json"],
            **{p["path"]:p["sha256"] for p in FLOWER_OUTCOME_SOURCES},
            **{k:v for k,v in PUBLIC_PINS.items() if k.startswith(PUBLIC+"/")}},
        limitations=["Closed-set class scores are uncalibrated, not diagnostic certainty or unknown-input rejection.",
                     "Reference photographs are training-split catalogue examples, not nearest neighbours, attention or explanations.",
                     "Examples are previously examined research photographs; arbitrary uploads have no supplied ground truth.",
                     "Source photographs retain their original rights; no public publication is authorized."], _images=images)


class FieldGuideAssetsService:
    def __init__(self, root, *, operator_catalogue=None):
        self.root = Path(root).resolve()
        # Operator injection is a Python-only generated-test seam, not HTTP configuration.
        self._catalogue = copy.deepcopy(operator_catalogue)
        self._lock = threading.RLock()

    def _admitted(self):
        with self._lock:
            if self._catalogue is None:
                self._catalogue = _catalogue(self.root)
            value = self._catalogue
            require(type(value) is dict and value.get("schema") == SCHEMA and value.get("default_task_id") == "tomato")
            require(type(value.get("tasks")) is list and [t.get("task_id") for t in value["tasks"]] == ["tomato","flowers"])
            require(type(value.get("_images")) is dict and len(value["_images"]) <= 512)
            for key, image in value["_images"].items():
                require(type(key) is str and ID.fullmatch(key) and type(image) is dict
                    and set(image) == {"path","sha256","bytes","mime"} and type(image["bytes"]) is int
                    and 0 < image["bytes"] <= MAX_IMAGE_BYTES and type(image["sha256"]) is str
                    and assets.HEX.fullmatch(image["sha256"]) and image["mime"] == "image/jpeg")
                assets.regular_path(self.root,image["path"])
            for task, names in zip(value["tasks"],(assets.TOMATO_NAMES,assets.FLOWER_NAMES)):
                require(task["class_names"] == list(names) and len(task["examples"]) <= 32 and len(task["references"]) <= 306)
                for row in task["examples"] + task["references"]:
                    require(type(row) is dict and type(row.get("id")) is str and ID.fullmatch(row["id"])
                        and row.get("image_id") in value["_images"])
                for row in task["examples"]:
                    image = value["_images"][row["image_id"]]
                    require(all(row[k] == image[k] for k in ("sha256","bytes","mime")))
                for row in task["references"]:
                    require(row["split"] == "train" and type(row["class_id"]) is int and 0 <= row["class_id"] < len(names)
                        and row["display_name"] == names[row["class_id"]])
            return value

    def read(self):
        value = self._admitted()
        public = copy.deepcopy({k:v for k,v in value.items() if k != "_images"})
        for task in public["tasks"]:
            for row in task["examples"] + task["references"]:
                row["image_url"] = PREFIX + "/images/" + row["image_id"]
        return public

    def handle(self, method, path, query, body):
        if method != "GET":
            raise FieldGuideAssetError("The visual catalogue is read-only.",405)
        if query or body is not None:
            raise FieldGuideAssetError("Catalogue GET accepts no body or query fields.",400)
        try:
            if path == PREFIX + "/catalog":
                return 200,self.read(),"application/json",{}
            key = path.removeprefix(PREFIX + "/images/")
            if not path.startswith(PREFIX + "/images/") or not ID.fullmatch(key):
                raise FieldGuideAssetError("Guide image not found.",404)
            image = self._admitted()["_images"].get(key)
            if image is None:
                raise FieldGuideAssetError("Guide image not found.",404)
            file,_ = assets.regular_path(self.root,image["path"])
            raw = assets.read_file(file,MAX_IMAGE_BYTES)
            import hashlib
            require(len(raw) == image["bytes"] and hashlib.sha256(raw).hexdigest() == image["sha256"]
                and raw.startswith(b"\xff\xd8\xff"))
            return 200,raw,"image/jpeg",{}
        except FieldGuideAssetError:
            raise
        except (OSError,StorageError,assets.DemoError,ValueError,TypeError,KeyError) as error:
            raise FieldGuideAssetError() from error
