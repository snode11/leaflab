"""Read-only final-test case IDs already present in the retained paired analysis.

No prediction re-evaluation, images, model imports or new evidence copies. A row
is one fitted-seed/photograph decision, not an independent photograph.
"""
import copy
import math
from pathlib import Path
import re
import threading

from leaflab.demo.assets import FLOWER_NAMES
from leaflab.storage import StorageError
from leaflab.storage.files import identity, read_bytes, regular
from .completed import strict_json

PREFIX = "outputs/preservation/flowers102_final_test_56274021_20261017/retained/"
SOURCES = (
    dict(path=PREFIX+"test/run/canonical.json", bytes=3089688,
         sha256="2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2"),
    dict(path=PREFIX+"admission/run/scoring-labels.json", bytes=337019,
         sha256="1e3dd8d409899866dcb04343388325e56c0b93030068226725b6e197482c6595"),
)
SCHEMA = "leaflab_teaching_cases_v1"
SEEDS = [17, 29, 43]
CONTRASTS = ("b-a", "c-a", "c-b", "c-d")
PAGE_SIZE = 25


class TeachingCasesError(ValueError):
    def __init__(self, message="Saved final-test case evidence is unavailable. No other population was substituted.", status=503):
        super().__init__(message)
        self.status = status


def require(value):
    if not value:
        raise ValueError("Incompatible final-test case evidence.")


def integer(value):
    return type(value) is int


def project_pairs(document, label_document):
    """Project authenticated case-ID lists; never guess an unretained wrong class."""
    protocol = "leaflab_flowers102_final_eval_v1"
    require(document["protocol_id"] == label_document["protocol_id"] == protocol
            and document["population"] == "canonical")
    metrics = document["metrics"]
    require(metrics["images"] == 6149 and metrics["classes"] == 102)
    labels = {}
    for row in label_document["rows"]:
        image_id, label = row["image_id"], row["label"]
        require(integer(image_id) and 1 <= image_id <= 8189 and image_id not in labels
                and integer(label) and 0 <= label < 102)
        labels[image_id] = label
    require(len(labels) == 6149 and len(set(labels.values())) == 102)
    result = {}
    for contrast in CONTRASTS:
        source = metrics["contrasts"][contrast.upper()]
        require([row["seed"] for row in source["seeds"]] == SEEDS)
        rows, corrections, regressions = [], 0, 0
        for seed in source["seeds"]:
            sets = {}
            for name, count_key in (("correction", "corrections"), ("regression", "regressions")):
                ids = seed[name+"_ids"]
                require(type(ids) is list and all(integer(i) and i in labels for i in ids)
                        and ids == sorted(set(ids)) and integer(seed[count_key])
                        and len(ids) == seed[count_key])
                sets[name] = set(ids)
                for image_id in ids:
                    label = labels[image_id]
                    # Final-test images and prediction vectors are absent from this projection.
                    # Source locations and attachment constraints: docs/FLOWERS_CASE_ASSETS.md.
                    rows.append(dict(id=f"{contrast}:{seed['seed']}:{image_id}", image_id=image_id,
                        seed=seed["seed"], outcome=name, reference_class=label,
                        reference_name=FLOWER_NAMES[label],
                        reference_match=dict(baseline=name == "regression", candidate=name == "correction"),
                        image_status="not_attached"))
            require(not sets["correction"] & sets["regression"])
            changed = seed["changed_prediction_ids"]
            require(type(changed) is list and all(integer(i) and i in labels for i in changed)
                    and changed == sorted(set(changed))
                    and sets["correction"] | sets["regression"] <= set(changed))
            delta = seed["corrections"] - seed["regressions"]
            require(integer(seed["net_correct"]) and seed["net_correct"] == delta
                    and type(seed["accuracy_difference"]) in (int, float)
                    and math.isclose(seed["accuracy_difference"], delta / 6149, abs_tol=1e-12))
            corrections += seed["corrections"]
            regressions += seed["regressions"]
        totals = source["seed_photo_totals"]
        require(totals == dict(corrections=corrections, regressions=regressions, net_correct=corrections-regressions))
        result[contrast] = dict(counts=dict(corrections=corrections, regressions=regressions,
                                          net=corrections-regressions),
                                records=sorted(rows, key=lambda row: (row["seed"], row["image_id"])))
    return result


class TeachingCasesService:
    def __init__(self, root):
        self.root = Path(root)
        self._cache = None
        self._identities = None
        self._lock = threading.Lock()

    def _read(self):
        with self._lock:
            current = tuple(identity(regular(self.root / pin["path"])) for pin in SOURCES)
            if self._cache is None or current != self._identities:
                blobs = [read_bytes(self.root / pin["path"], pin["bytes"], expected=pin["sha256"]) for pin in SOURCES]
                require(all(len(blob) == pin["bytes"] for blob, pin in zip(blobs, SOURCES)))
                self._cache = project_pairs(*(strict_json(blob) for blob in blobs))
                self._identities = current
            return self._cache

    def handle(self, method, path, query, body):
        if method != "GET":
            raise TeachingCasesError("Saved teaching cases are read-only.", 405)
        if path not in ("/api/teaching-cases", "/api/teaching-cases/export"):
            raise TeachingCasesError("Saved teaching case route not found.", 404)
        exporting = path.endswith("/export")
        if body is not None or type(query) is not dict or not set(query) <= {"contrast", "outcome", "seed", "page"}:
            raise TeachingCasesError("Use only the declared case selectors; GET has no body.", 400)
        contrast, outcome, seed, page = (query.get(key, default) for key, default in
            (("contrast", "b-a"), ("outcome", "correction"), ("seed", "all"), ("page", "0")))
        if (contrast not in CONTRASTS or outcome not in ("correction", "regression")
                or seed not in ("all", "17", "29", "43") or type(page) is not str
                or re.fullmatch(r"0|[1-9][0-9]{0,3}", page) is None or exporting and "page" in query):
            raise TeachingCasesError("Unknown or incompatible saved case selection.", 400)
        page = int(page)
        try:
            projection = self._read()[contrast]
            matching = [row for row in projection["records"] if row["outcome"] == outcome
                        and (seed == "all" or str(row["seed"]) == seed)]
            pages = max(1, math.ceil(len(matching) / PAGE_SIZE))
            if not exporting and page >= pages:
                raise TeachingCasesError("This saved case page is not available.", 400)
            value = dict(schema=SCHEMA, status="complete", origin="saved", live_inference=False,
                population=dict(id="canonical", photographs=6149, seeds=SEEDS, classes=102, paired_records=18447),
                selection=dict(contrast=contrast, outcome=outcome, seed=seed, page=page),
                counts=projection["counts"], total_selected=len(matching), pages=pages, page_size=PAGE_SIZE,
                records=matching if exporting else matching[page*PAGE_SIZE:(page+1)*PAGE_SIZE],
                sources=list(SOURCES),
                limitations=["Rows are repeated fitted-seed/photograph decisions, not independent photographs.",
                    "These are the actual retained canonical final-test correction/regression IDs.",
                    "Original test photographs and wrong-class vectors are not attached to this projection; no validation image is substituted.",
                    "Counts explain accuracy differences, not the class-balanced macro-recall difference."])
            extra = {}
            if exporting:
                value["export_scope"] = "all_matching_seed_photograph_records"
                extra["Content-Disposition"] = f'attachment; filename="flowers-{contrast}-{outcome}-{seed}.json"'
            return 200, copy.deepcopy(value), "application/json", extra
        except TeachingCasesError:
            raise
        except (OSError, ValueError, TypeError, KeyError, StorageError, OverflowError, RecursionError):
            raise TeachingCasesError() from None
