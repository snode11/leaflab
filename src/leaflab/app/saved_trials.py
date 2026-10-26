"""One pinned saved readback. No predictor, decoder, request or writable cache."""
import base64
import hashlib
from pathlib import Path

from leaflab.demo.runtime import validate_tomato_experiment
from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes

from .tomato_review import LABELS, TomatoReviewError, require, strict

SOURCE_PATH = "outputs/experiment_studio/20261024/native-session.raw.json"
SOURCE_SHA256 = "74ca295c9b66714158f8980154912c7056666e286bfca349bb593f83e3a393eb"
SOURCE_BYTES = 5971429
MAX_SOURCE_BYTES = 8 * 1024**2
MODEL_ID = "tomato_compact:cross_source:20260926"

# Compact identity inventory, not a second copy of probabilities or image bytes.
CASES = (
    dict(id="E01", alias="T007", reference="late_blight",
         image_id="plantseg-tomato_late_blight_google_0150",
         sha256="ee57a55de47ca50811e28480e756002bbdc046c8b31d182c6e6fa61ecbcba52e",
         width=574, height=481, baseline="7ee9072107784fe488c5edbbef54e59e",
         comparisons=(("crop", "680cf3dc565c4e819902272b49f8e8d5", [86, 72, 488, 409]),)),
    dict(id="E02", alias="T013", reference="leaf_mold",
         image_id="plantseg-tomato_leaf_mold_46",
         sha256="2a72e37ad5ec482c294cee7c29e3d92a6a3a2a92c42a468de3443ac794345fa6",
         width=828, height=500, baseline="06e525c774234262be06f360d4ca3fbb",
         comparisons=(("earlier-crop", "a1449207f4794734a4b9be0a9c47f329", [0, 120, 520, 480]),
                      ("crop", "f97ee48bd89d43b99207f4c224ce5fa8", [180, 180, 440, 400]),
                      ("identity-control", "e604c28ce689419985dcc792f23c2e0b", [0, 0, 828, 500]))),
)


def _project(session):
    """Bind saved display roles to exact complete native envelopes; never admit a job."""
    try:
        require(type(session) is dict and session["schema"] == "leaflab_tomato_experiment_session_v1")
        sources, attempts = session["sources"], session["attempts"]
        require(type(sources) is list and len(sources) == 2
                and type(attempts) is list and len(attempts) == 6)
        require({s["caseId"] for s in sources} == {"E01", "E02"})
        commands = [a["command"] for a in attempts]
        expected = {c["baseline"] for c in CASES} | {a[1] for c in CASES for a in c["comparisons"]}
        require(len(set(commands)) == 6 and set(commands) == expected)
        by_command = {a["command"]: a for a in attempts}
        cases = []
        environment = None
        for spec in CASES:
            source = next(s for s in sources if s["caseId"] == spec["id"])
            for key, expected_value in (("alias", spec["alias"]), ("reference", spec["reference"]),
                    ("imageId", spec["image_id"]), ("sha256", spec["sha256"]),
                    ("width", spec["width"]), ("height", spec["height"]), ("mime", "image/jpeg")):
                require(source[key] == expected_value)
            source_key = f"{source['imageId']}:{source['sha256']}:{source['width']}:{source['height']}"
            require(source["key"] == source_key)
            original_bytes = base64.b64decode(source["dataBase64"], validate=True)
            require(base64.b64encode(original_bytes).decode() == source["dataBase64"]
                    and type(source["bytes"]) is int and source["bytes"] == len(original_bytes)
                    and hashlib.sha256(original_bytes).hexdigest() == spec["sha256"])
            display_attempts = []
            inventory = (("original", spec["baseline"], None),) + spec["comparisons"]
            for role, command, region in inventory:
                attempt = by_command[command]
                require(attempt["kind"] == ("baseline" if region is None else "region")
                        and attempt["sourceKey"] == source_key and attempt["region"] == region
                        and attempt["modelId"] == MODEL_ID and attempt["phase"] == "completed"
                        and attempt["sent"] is True and attempt["compatible"] is True)
                require(attempt.get("baselineCommand") == (None if region is None else spec["baseline"]))
                result = attempt["result"]
                validate_tomato_experiment(result, command, spec["sha256"], region)
                require(result["original"] == dict(sha256=spec["sha256"], width=spec["width"], height=spec["height"]))
                if region is None:
                    require(result["input"]["data_base64"] == source["dataBase64"])
                native_environment = (result["demo_result"]["model"], result["demo_result"]["runtime"])
                if environment is None:
                    environment = native_environment
                require(native_environment == environment)
                display = dict(command=command, kind=attempt["kind"], region=region, role=role, result=result)
                if region is not None:
                    display["baselineCommand"] = spec["baseline"]
                display_attempts.append(display)
            if spec["id"] == "E02":
                baseline, control = display_attempts[0]["result"]["demo_result"], display_attempts[-1]["result"]["demo_result"]
                require(baseline["prediction"] == control["prediction"] and baseline["branches"] == control["branches"]
                        and [v["rgb_sha256"] for v in baseline["views"]] == [v["rgb_sha256"] for v in control["views"]])
            cases.append(dict(id=spec["id"], alias=spec["alias"], reference=spec["reference"],
                original=dict(sha256=spec["sha256"], width=spec["width"], height=spec["height"],
                    image_url=f"/api/tomato-review/historical/{spec['alias']}.jpg"),
                baselineCommand=spec["baseline"], defaultComparison="crop",
                comparisons=[dict(id=role, command=command) for role, command, _ in spec["comparisons"]],
                attempts=display_attempts))
        return dict(schema="leaflab_saved_tomato_trials_v1", status="complete", origin="saved",
            live_inference=False, projection=False, class_order=list(LABELS),
            source=dict(path=SOURCE_PATH, bytes=SOURCE_BYTES, sha256=SOURCE_SHA256), cases=cases)
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration, OverflowError) as error:
        if isinstance(error, TomatoReviewError):
            raise
        raise TomatoReviewError("Saved trial evidence failed its binding check. No replacement was used.") from error


def read_saved_trials(root):
    """Fixed path and SHA only. Storage helper refuses links and changing files."""
    try:
        raw = read_bytes(Path(root).absolute() / SOURCE_PATH, MAX_SOURCE_BYTES, expected=SOURCE_SHA256)
        require(len(raw) == SOURCE_BYTES)
        return _project(strict(raw))
    except (OSError, StorageError, ValueError, TypeError) as error:
        if isinstance(error, TomatoReviewError):
            raise
        raise TomatoReviewError("Saved trials are unavailable. No live request or replacement was used.") from error
