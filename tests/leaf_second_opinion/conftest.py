"""Generated-only collector fixtures; no retained image or model inputs."""
import hashlib
import json

import pytest


LABELS = ("early_blight", "late_blight", "leaf_mold")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True) + "\n")
    return path


@pytest.fixture
def metadata(tmp_path):
    items = []
    for fold, (count, groups) in enumerate(((197, 153), (193, 150), (190, 149))):
        for index in range(count):
            items.append(dict(image_id=f"generated-{fold}-{index}", dataset_id="plantvillage"
                if index % groups < groups // 2 else "plantseg",
                group_id=f"group-{fold}-{index % groups}", label_id=LABELS[index % 3],
                image_sha256=digest(f"image-{fold}-{index}"), image_path=f"images/{fold}-{index}.jpg",
                split="train", eligibility="leaf"))
    excluded = [dict(items[0], image_id=f"validation-{i}", group_id=f"validation-group-{i}",
                     split="validation") for i in range(138)]
    source = dict(schema_version=1, synthetic=True, labels=list(LABELS),
                  workflow="automatic_leaf_whole_image_v1", input_kind="whole_image",
                  items=items + excluded)
    paths = {}
    for model in ("compact", "dino"):
        paths[model] = []
        for fold in range(3):
            held = [x["image_id"] for x in items if x["image_id"].startswith(f"generated-{fold}-")]
            receipt = dict(schema_version=1, synthetic=True, model=model, fold=fold,
                seed=20260926 + fold, labels=list(LABELS), complete=True,
                checkpoint_sha256=digest(f"{model}-{fold}"),
                producer_sha256s={"producer.py": digest(model)},
                fit_image_ids=[x["image_id"] for x in items if x["image_id"] not in held],
                held_image_ids=held)
            paths[model].append(write_json(tmp_path / f"{model}-{fold}.json", receipt))
    return dict(source=write_json(tmp_path / "source.json", source),
                compact_receipts=tuple(paths["compact"]), dino_receipts=tuple(paths["dino"]),
                items=items)


@pytest.fixture
def admitted(metadata):
    from experiments.leaf_second_opinion.admission import admit_metadata
    from experiments.leaf_second_opinion.contracts import historical_profile
    return admit_metadata(metadata["source"], metadata["compact_receipts"],
                          metadata["dino_receipts"], historical_profile(), synthetic=True)


@pytest.fixture
def response_row(admitted):
    from experiments.leaf_second_opinion.contracts import PARSER, TIMING_FIELDS, plain
    def make(journal, reservation, status="valid", raw=None):
        key = reservation.key
        item = next(x for x in admitted.source_items if x.image_id == key.image_id)
        checkpoint = None if key.model == "qwen" else next(x.checkpoint_sha256 for x in admitted.fold_states
            if (x.model, x.fold) == (key.model, key.fold))
        return dict(schema_version=1, run_id=journal.run_id, admission_sha256=admitted.admission_sha256,
            synthetic=True, key=plain(key), attempt_id=reservation.attempt_id,
            reservation_sha256=reservation.sha256, load_id=reservation.load_id,
            dataset_id=item.dataset_id, group_id=item.group_id, true_label_id=item.label_id,
            labels=list(LABELS), input_sha256=item.image_sha256,
            view=dict(view_id=key.view, original_sha256=item.image_sha256,
                encoded_sha256=item.image_sha256, rgb_sha256=digest("rgb"), width=448, height=448,
                parameters={}, pillow_version="12.2.0"),
            checkpoint_sha256=checkpoint, profile_sha256=admitted.profile_sha256,
            status=status, error_code=None if status == "valid" else "prediction_failed",
            probabilities=[.7,.2,.1] if key.model != "qwen" and status == "valid" else None,
            predicted_label=LABELS[0] if status == "valid" else None,
            raw_text=(raw or LABELS[0]) if key.model == "qwen" else None,
            parser_version=PARSER if key.model == "qwen" else None,
            timing={k: (0.01 if k == "total" else None) for k in TIMING_FIELDS}, worker_reaped=True)
    return make
