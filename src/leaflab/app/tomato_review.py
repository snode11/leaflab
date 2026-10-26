"""Pinned saved Tomato photographs and outcomes, without image/model execution."""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import tarfile

from leaflab.storage import StorageError
from leaflab.storage.files import identity, read_bytes, regular

SCHEMA = "leaflab_tomato_review_v1"
PUBLIC = "outputs/tomato_unseen/20261024"
HISTORY = "outputs/leaf_recognition/compact_case_assessment_20261015/selection.json"
COVERAGE = "outputs/leaf_recognition/shared_error_audit_20261014/coverage.csv"
HIST_ARCHIVE = "outputs/leaf_recognition/crop_consistency_20261014/korea-minimal-inputs-55930472.tar"
HIST_IMAGES = "outputs/team_demo/historical"
LABELS = ("early_blight", "late_blight", "leaf_mold")
SOURCE_PINS = {
    HISTORY: "fc3e01f974cad469e32acb65665fdb4e2d58b8fe4b8eb55093eeb337ff98c34d",
    COVERAGE: "63240fed6bec368d80a6a69453a91a86e82cd6f527b16418e6ecee6369fa3f9e",
    PUBLIC + "/cohort.json": "2cf3c85f7f364832ae383def5176cc49a00789f38a950372616a8dbce1699233",
    PUBLIC + "/run-direct/predictions.jsonl": "cc673af5405d908321305aa55e55e9ba075fcdd378fa87ab2a7fbf439d7f3849",
    PUBLIC + "/run-direct/summary.json": "01d75daa7d84ea44248188bd15bfa595a02af4b681a9ca9ba1f66b960456bf99",
    PUBLIC + "/run-direct/scores.csv": "ff31c019ffbaa9e2060d61d5449d8f8a98881f15c3330351d97cb0a86169ccda",
    PUBLIC + "/verification.json": "7acac2be314ae249ccb2aea0071eac0dc5b1f5878b92bea88690d1d05e4497f2",
}


class TomatoReviewError(ValueError):
    def __init__(self, message="Saved Tomato evidence is unavailable. No replacement was used.", status=503):
        super().__init__(message)
        self.status = status


def require(condition):
    if not condition:
        raise TomatoReviewError("The saved Tomato evidence failed its source check.")


def strict(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value)
            value[key] = item
        return value
    def constant(_):
        raise TomatoReviewError("A saved value is not finite.")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def scores_valid(scores):
    return (isinstance(scores, list) and len(scores) == 3
            and all(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1 for x in scores)
            and abs(sum(scores) - 1) < 1e-5)


class TomatoReviewService:
    def __init__(self, root):
        self.root = Path(root).absolute()

    def _raw(self, path):
        return read_bytes(self.root / path, 512 * 1024, expected=SOURCE_PINS[path])

    def _historical(self):
        cases = strict(self._raw(HISTORY))["cases"]
        rows = sorted(csv.DictReader(io.StringIO(self._raw(COVERAGE).decode())), key=lambda r: r["image_id"])
        require(len(rows) == 138 and len(cases) == 10 and len({r["image_id"] for r in rows}) == 138)
        indexed = {r["image_id"]: (f"T{i + 1:03}", r) for i, r in enumerate(rows)}
        photos = []
        for case in cases:
            alias, row = indexed[case["image_id"]]
            original = case["original"]
            require(original["sha256"] == row["original_sha256"])
            require(case["label"] == row["disease"] and case["compact"]["prediction"] == row["compact_prediction"])
            require(case["qwen_predictions"]["43"] == row["qwen43"])
            require(scores_valid(case["compact"]["probabilities"]))
            member = Path(original["member"])
            require(not member.is_absolute() and ".." not in member.parts and member.suffix == ".jpg")
            require(Path(original["archive"]).name == Path(HIST_ARCHIVE).name)
            require(type(original["bytes"]) is int and 0 < original["bytes"] <= 1024 * 1024)
            photos.append(dict(alias=alias, image_id=case["image_id"], case_id=case["case"],
                image_url=f"/api/tomato-review/historical/{alias}.jpg", sha256=original["sha256"],
                bytes=original["bytes"], reference=case["label"], compact=case["compact"]["prediction"],
                qwen43=case["qwen_predictions"]["43"], probabilities=case["compact"]["probabilities"],
                source="PlantSeg" if case["source"] == "plantseg" else "PlantVillage"))
        require(len({p["alias"] for p in photos}) == 10)
        return photos, cases

    def _public(self):
        raw = {name: self._raw(PUBLIC + "/" + name) for name in
               ("cohort.json", "run-direct/predictions.jsonl", "run-direct/summary.json", "run-direct/scores.csv", "verification.json")}
        cohort = strict(raw["cohort.json"])
        rows = [strict(line) for line in raw["run-direct/predictions.jsonl"].splitlines()]
        summary, verification = strict(raw["run-direct/summary.json"]), strict(raw["verification.json"])
        require(cohort["frozen"] is True and summary["actual"] is True and summary["complete"] is True)
        require(summary["cohort_sha256"] == hashlib.sha256(json.dumps(cohort, sort_keys=True, allow_nan=False).encode()).hexdigest())
        require(summary["photos"] == len(rows) == len(cohort["records"]) == 10)
        require(summary["student_forward_calls"] == summary["model_calls"] == 10
                and summary["teacher_forward_calls"] == summary["controller_calls"] == 0)
        require(summary["training"] is False and summary["gpu_rental"] is False)
        require(verification["complete"] is True and verification["input_bytes_sha256_and_full_native_validator_passed"] == 10)
        require(verification["post_score_membership_changes"] is False)
        require(len({r["id"] for r in rows}) == 10 and [r["id"] for r in rows] == [c["id"] for c in cohort["records"]])
        cases = []
        for case, row in zip(cohort["records"], rows):
            require(all(row[key] == case[key] for key in ("id", "label", "group_id", "source_id")))
            require(row["input_sha256"] == case["sha256"] and scores_valid(row["probabilities"]))
            winner = LABELS[max(range(3), key=row["probabilities"].__getitem__)]
            require(row["predicted_label"] == winner and row["correct"] is (winner == row["label"]))
            native = row["result"]
            require(native["task_id"] == "tomato" and native["model"] == summary["model"]
                    and native["runtime"] == summary["runtime"])
            require(native["prediction"]["probabilities"] == row["probabilities"]
                    and native["prediction"]["label"] == winner and native["input"]["sha256"] == case["sha256"])
            require(native["execution"] == dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0))
            relative = Path(case["path"])
            require(not relative.is_absolute() and ".." not in relative.parts and relative.suffix == ".jpg")
            require(case["reference_tier"] in ("expert_publisher", "community_publisher")
                    and re.fullmatch(r"[a-z0-9-]{1,64}", case["id"]) is not None)
            cases.append(dict(id=case["id"], title=case["title"], reference=case["label"],
                predicted_label=winner, correct=row["correct"], probabilities=row["probabilities"],
                group_id=case["group_id"], source_id=case["source_id"], reference_tier=case["reference_tier"],
                artist=case["artist"], rights=case["rights"], source_url=case["source_url"],
                rendition=case["rendition"], label_evidence=case["label_evidence"],
                image_url=f"/api/tomato-review/public/{case['id']}/image", sha256=case["sha256"],
                bytes=case["bytes"], mime="image/jpeg"))
        by_class = {label: dict(n=sum(c["reference"] == label for c in cases),
                    correct=sum(c["reference"] == label and c["correct"] for c in cases)) for label in LABELS}
        require(all(all(summary["by_class"][label][k] == v for k, v in counts.items()) for label, counts in by_class.items()))
        require(summary["correct"] == sum(c["correct"] for c in cases) == 5)
        return dict(class_order=list(LABELS), default_case_id="eppo-3022", cases=cases,
            summary=dict(photos=10, groups=summary["groups"], publishers=summary["sources"], by_class=by_class),
            reference_tiers=verification["by_reference_tier"], limitations=summary["limitations"],
            model=summary["model"], recorded_utc=cohort["recorded_utc"]), cohort, raw

    def read(self):
        try:
            photos, _ = self._historical()
            public, _, _ = self._public()
            return dict(schema=SCHEMA, status="complete", origin="saved", live_inference=False,
                historical=dict(population=138, default_alias="T007", photos=photos,
                    scope="Exposed development evidence; different pipeline inputs; no second views."),
                public_diagnostic=public, source=dict(pins=dict(SOURCE_PINS)),
                exports=dict(csv="/api/tomato-review/export?format=csv", json="/api/tomato-review/export?format=json"))
        except (OSError, StorageError, ValueError, KeyError, TypeError, tarfile.TarError) as exc:
            if isinstance(exc, TomatoReviewError):
                raise
            raise TomatoReviewError() from exc

    def _historical_image(self, alias):
        photos, cases = self._historical()
        item = next((x for x in photos if x["alias"] == alias), None)
        if not item:
            raise TomatoReviewError("No original photograph is supplied for this exact record.", 404)
        loose = self.root / HIST_IMAGES / f"{alias}.jpg"
        try:
            regular(loose)
        except FileNotFoundError:
            pass  # Only genuine absence may use the original archive.
        else:
            raw = read_bytes(loose, item["bytes"], expected=item["sha256"])
            require(len(raw) == item["bytes"])
            return raw
        case = next(c for c in cases if c["image_id"] == item["image_id"])
        path = self.root / HIST_ARCHIVE
        before = regular(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            require(identity(before) == identity(os.fstat(stream.fileno())))
            with tarfile.open(fileobj=stream, mode="r:") as archive:
                matches = [m for m in archive.getmembers() if m.name == case["original"]["member"]]
                require(len(matches) == 1 and matches[0].isfile() and matches[0].size == item["bytes"])
                member = archive.extractfile(matches[0])
                require(member is not None)
                raw = member.read(1024 * 1024 + 1)
            require(identity(before) == identity(os.fstat(stream.fileno())) == identity(regular(path)))
        require(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"])
        return raw

    def handle(self, method, path, query, body):
        if method != "GET":
            raise TomatoReviewError("Saved evidence is read-only.", 405)
        if body is not None:
            raise TomatoReviewError("Saved evidence GET has no body.", 400)
        if path == "/api/tomato-review/export":
            if set(query) != {"format"} or query["format"] not in ("csv", "json"):
                raise TomatoReviewError("Choose CSV or JSON.", 400)
            value = self.read()
            fmt = query["format"]
            data = self._raw(PUBLIC + "/run-direct/scores.csv") if fmt == "csv" else value
            return 200, data, "text/csv; charset=utf-8" if fmt == "csv" else "application/json", {
                "Content-Disposition": f'attachment; filename="leaflab-tomato-public-check.{fmt}"'}
        if query:
            raise TomatoReviewError("Unexpected saved evidence query.", 400)
        if path == "/api/tomato-review":
            return 200, self.read(), "application/json", {}
        if path == "/api/tomato-review/saved-trials":
            from .saved_trials import read_saved_trials
            return 200, read_saved_trials(self.root), "application/json", {}
        try:
            historical = re.fullmatch(r"/api/tomato-review/historical/(T\d{3})\.jpg", path)
            if historical:
                return 200, self._historical_image(historical[1]), "image/jpeg", {}
            public = re.fullmatch(r"/api/tomato-review/public/([a-z0-9-]{1,64})/image", path)
            if public:
                _, cohort, _ = self._public()
                case = next((c for c in cohort["records"] if c["id"] == public[1]), None)
                if case is None:
                    raise TomatoReviewError("That exact saved photograph is unavailable.", 404)
                raw = read_bytes(self.root / case["path"], 2 * 1024 * 1024, expected=case["sha256"])
                # Some publishers reported text/plain for these previously decoded
                # JPEGs. Bind the response type to the verified file, not that header.
                require(len(raw) == case["bytes"] and raw.startswith(b"\xff\xd8\xff"))
                return 200, raw, "image/jpeg", {}
        except (OSError, StorageError, ValueError, KeyError, TypeError, tarfile.TarError) as exc:
            if isinstance(exc, TomatoReviewError):
                raise
            raise TomatoReviewError() from exc
        raise TomatoReviewError("Saved evidence route not found.", 404)
