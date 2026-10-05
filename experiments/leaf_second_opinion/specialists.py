"""Lazy faithful held-fold adapters, not final deployment model wrappers."""
import io
import json
import math
from pathlib import Path

from .admission import read_small
from .contracts import CollectionError, LABELS, require, sha
from .specialist_assets import admit_specialist_assets, file_identity


def _binding(metadata, state, *, checkpoint=True):
    require(type(metadata) is dict and metadata.get("fold") == state.fold
            and type(metadata.get("fold")) is int and metadata.get("labels") == list(LABELS)
            and metadata.get("synthetic" if state.model == "compact" else "engineering") is False
            and metadata.get("fit_image_ids") == list(state.fit_ids)
            and metadata.get("held_image_ids") == list(state.held_ids), "specialist fold/labels/partition mismatch")
    if state.model == "compact":
        require(metadata.get("arm") == "cross_source" and metadata.get("model_seed") == state.seed
                and metadata.get("code_sha256s") == dict(state.producer_sha256s), "Compact arm/seed/producer mismatch")
        if checkpoint:
            require(metadata.get("checkpoint_sha256") == state.checkpoint_sha256, "Compact checkpoint mismatch")
    else:
        require(metadata.get("arm") == "B" and metadata.get("actual_seed") == state.seed
                and metadata.get("base_seed") == 20260926
                and metadata.get("producer_sha256") == dict(state.producer_sha256s), "DINO arm/seed/producer mismatch")


def _load_dino(path, receipt, state, pin, assets):
    """Original load_adapted front-end, followed by its accepted relocation tail."""
    import torch
    from experiments.leaf_adaptation import protocol
    from experiments.leaf_adaptation_rental.relocation import restore_relocated

    require(receipt.get("complete") is True and type(receipt.get("outputs")) is dict
            and set(receipt["outputs"]) == {"adapted.pt", "held_predictions.jsonl"}, "complete DINO receipt required")
    raw = read_small(path, pin["size"])
    predictions = read_small(path.with_name("held_predictions.jsonl"))
    require(len(raw) == pin["size"] == receipt.get("adapted_bytes")
            and sha(raw) == state.checkpoint_sha256 == receipt["outputs"]["adapted.pt"]
            and sha(predictions) == receipt["outputs"]["held_predictions.jsonl"], "DINO checkpoint/held digest mismatch")
    # The identical authenticated byte buffer is deserialized once, never reopened.
    payload = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    require(type(payload) is dict and payload.get("metadata") ==
            {k:v for k,v in receipt.items() if k not in ("complete", "outputs", "adapted_bytes")}, "DINO receipt/payload mismatch")
    protocol.validate_prediction_rows([json.loads(line) for line in predictions.splitlines()],
                                      payload["authority"], fold=state.fold)
    root = Path(assets["asset_root"])
    original = read_small(root/"dino/original_admission.json")
    original_sha = assets["plan"]["original_admission_sha256"]
    require(sha(original) == original_sha, "original DINO admission mismatch")
    return restore_relocated(original, root/"dino/local_admission.json", payload,
                             original_admission_sha256=original_sha)


def load_specialist(model, fold, admitted_assets, *, device="cpu"):
    """One original load; re-admit supplied locators before touching model bytes."""
    require(device == "cpu" and model in ("compact", "dino") and type(fold) is int
            and fold in range(3), "exact held-fold pair and CPU required")
    context = None
    try:
        assets = admit_specialist_assets(admitted_assets["repository_root"], admitted_assets["asset_root"],
                                          admitted_assets["metadata_admission"])
        state = next(s for s in assets["metadata_admission"].fold_states if (s.model,s.fold) == (model,fold))
        name = "selected.pt" if model == "compact" else "adapted.pt"
        relative = f"{model}/fold-{fold}/{name}"
        path = Path(assets["asset_root"])/relative
        pin = next(p for a in assets["plan"]["archives"] for p in a["members"] if p["output"] == relative)
        require(pin["sha256"] == state.checkpoint_sha256, "independent checkpoint binding")
        before = file_identity(path, pin["size"])
        receipt_raw = read_small(path.with_name("receipt.json"))
        require(sha(receipt_raw) == state.receipt_sha256, "independent receipt binding")
        receipt = json.loads(receipt_raw)
        _binding(receipt, state, checkpoint=False)
        import torch
        from experiments.leaf_reference.cross_source_runtime import _state
        context = _state(torch.device("cpu"))
        context.__enter__()
        if model == "compact":
            from experiments.leaf_reference.cross_source_train import load_cross_source
            network, metadata = load_cross_source(path, device="cpu")
            _binding(metadata, state)
        else:
            network = _load_dino(path, receipt, state, pin, assets)
        require(file_identity(path, pin["size"]) == before
                and read_small(path.with_name("receipt.json")) == receipt_raw, "specialist changed during load")
        return _Adapter(model, network.to(device="cpu", dtype=torch.float32).eval(), context)
    except Exception as exc:
        if context is not None:
            context.__exit__(type(exc), exc, exc.__traceback__)
        if isinstance(exc, CollectionError):
            raise
        raise CollectionError("specialist identity/recipe/load refused") from exc


class _Adapter:
    def __init__(self, kind, network, context):
        self.kind, self.network, self.context = kind, network, context
        self.cleanup_failed = False

    def predict(self, encoded_image):
        require(self.network is not None, "specialist closed")
        require(type(encoded_image) is bytes and 0 < len(encoded_image) <= 8*2**20, "bounded encoded image required")
        import torch
        try:
            self.network.eval()
            with torch.inference_mode():
                if self.kind == "compact":
                    from experiments.leaf_reference.cross_source_data import image_views
                    batch = image_views(io.BytesIO(encoded_image), image_size=224).unsqueeze(0)
                    require(tuple(batch.shape) == (1,10,3,224,224), "original Compact ten views required")
                    output = self.network(batch.to(device="cpu", dtype=torch.float32))["fusion_probs"]
                else:
                    from experiments.leaf_refinement.runtime import decode_image, preprocess
                    batch = preprocess(decode_image(encoded_image)).to(device="cpu", dtype=torch.float32)
                    require(tuple(batch.shape) == (1,3,280,280), "original DINO 280px preprocessing required")
                    logits = self.network(batch)
                    require(tuple(logits.shape) == (1,3) and bool(torch.isfinite(logits).all()), "DINO three finite logits required")
                    output = logits.softmax(-1)
                require(isinstance(output, torch.Tensor) and tuple(output.shape) == (1,3), "three ordered scores required")
                scores = output[0].tolist()
                require(all(math.isfinite(x) and 0 <= x <= 1 for x in scores)
                        and abs(sum(scores)-1) <= 1e-5, "finite normalized specialist scores required")
            return dict(probabilities=scores, predicted_label=LABELS[max(range(3), key=scores.__getitem__)])
        except (ValueError, TypeError, KeyError, AttributeError, RuntimeError, MemoryError) as exc:
            # Bad recipes, malformed tensors and OOM must stop, not become a
            # terminal classifier miss eligible for second-opinion fallback.
            raise CollectionError("specialist recipe/output/resource refusal") from exc

    def close(self):
        require(not self.cleanup_failed, "previous specialist cleanup failed; no retry")
        if self.context is not None:
            context, self.context = self.context, None
            self.network = None
            try:
                context.__exit__(None, None, None)
            except Exception as exc:
                self.cleanup_failed = True
                raise CollectionError("specialist cleanup failed; no retry") from exc
