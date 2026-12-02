import hashlib
import json

from PIL import Image

LABELS = ("early_blight", "late_blight", "leaf_mold")


def fixture(root):
    items = []
    for split in ("train", "validation"):
        for n, label in enumerate(LABELS):
            key = f"{split}-{n}"; path = root / (key + ".png")
            Image.new("RGB", (8, 8), (20 + n * 20, 30, 40 + (split == "validation"))).save(path)
            items.append(dict(image_id=key, dataset_id="plantvillage", group_id=key,
                image_path=path.name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                label_id=label, split=split, eligibility="leaf"))
    path = root / "manifest.json"
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True,
        workflow="automatic_leaf_whole_image_v1", input_kind="whole_image", image_root=str(root), items=items)))
    return path


def factory(calls):
    import torch
    from experiments.leaf_reference.qwen_runtime import QwenRuntime
    def create(snapshot, *, trainable, seed):
        calls.append(trainable)
        model = torch.nn.Module()
        model.register_parameter("base", torch.nn.Parameter(torch.ones(2), requires_grad=False))
        model.register_parameter("adapter", torch.nn.Parameter(torch.zeros(3), requires_grad=trainable))
        runtime = QwenRuntime(model, None, trainable_names=("adapter",) if trainable else ())
        runtime.loss = lambda image, answer: torch.nn.functional.cross_entropy(model.adapter[None],
                                                             torch.tensor([LABELS.index(answer)]))
        runtime.generate = lambda image: LABELS[max(0, min(2, image.getpixel((0, 0))[0] // 20 - 1))]
        return runtime
    return create
