# Isolated adaptation of the accepted qwen_runtime.py; original producer remains unchanged.
"""Offline Qwen8B boundary for one ordinary leaf-only LoRA comparison.

Adapted from qwen_paired/model.py's local receipt, language-LoRA and joint
answer-span patterns. No paired/region loss, quantization or 4B fallback.
Snapshot receipt authenticates retained config provenance, not all shard bytes.
"""
import hashlib
import json
import math
from pathlib import Path
import re

from .data import LABELS

MODEL_ID = "Qwen/Qwen3-VL-8B-Instruct"
MODEL_REVISION = "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b"
METHOD_ID = "qwen8b_leaf_lora_v1"
CONDITIONS = ("qwen8b_pretrained", "qwen8b_lora")
PARSER_VERSION = "qwen_leaf_exact_v1"
SYSTEM = "Classify the tomato leaf disease. Return exactly one listed label and no explanation."
USER = "Choose exactly one label for this leaf image:\n" + "\n".join(LABELS)
PROMPT_SHA256 = hashlib.sha256(json.dumps([SYSTEM, USER], separators=(",", ":")).encode()).hexdigest()


def parse_label(text):
    """Exact labels only. Raw whitespace/text is retained, never repaired."""
    return text if type(text) is str and text in LABELS else None


def messages(answer=None):
    rows = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": [
        {"type": "image"}, {"type": "text", "text": USER}]}]
    if answer is not None:
        if parse_label(answer) is None:
            raise ValueError("unsupported answer")
        rows.append({"role": "assistant", "content": answer})
    return rows


def validate_snapshot(snapshot):
    snapshot = Path(snapshot)
    if (not snapshot.is_absolute() or snapshot.resolve() != snapshot
            or not snapshot.is_dir() or snapshot.name != MODEL_REVISION):
        raise ValueError("pinned real absolute Qwen8B snapshot required")
    config = snapshot / "config.json"
    receipt = snapshot / ".cache/huggingface/download/config.json.metadata"
    try:
        if any(p.resolve() != p or not p.is_file() for p in (config, receipt)):
            raise ValueError("snapshot provenance file missing or linked")
        raw, metadata = config.read_bytes(), receipt.read_bytes()
        lines = metadata.decode("utf-8").splitlines()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        value = json.loads(raw)
        if (len(lines) != 3 or lines[0] != MODEL_REVISION or lines[1] != blob
                or not math.isfinite(float(lines[2])) or value["model_type"] != "qwen3_vl"
                or value["text_config"]["hidden_size"] != 4096
                or value["text_config"]["num_hidden_layers"] != 36):
            raise ValueError("snapshot identity mismatch")
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("Qwen8B snapshot config/retained receipt inconsistent") from None
    return hashlib.sha256(raw + b"\0" + metadata).hexdigest()


def configure_adapter(model, *, seed):
    import torch
    from peft import LoraConfig, get_peft_model
    targets = [name for name, _ in model.named_modules()
               if re.fullmatch(r"model\.language_model\.layers\.\d+\.self_attn\.[qkvo]_proj", name)]
    expected = {f"model.language_model.layers.{i}.self_attn.{projection}_proj"
                for i in range(36) for projection in "qkvo"}
    if set(targets) != expected:
        raise ValueError("language q/k/v/o targets missing")
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    torch.manual_seed(seed)
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.,
        bias="none", task_type="CAUSAL_LM", target_modules=targets))
    names = [n for n, p in model.named_parameters() if p.requires_grad]
    if not names or any(".lora_" not in n or ".language_model.layers." not in n
                        or ".self_attn." not in n for n in names):
        raise ValueError("unexpected trainable parameter")
    return model


def answer_labels(ids, offsets, start, end, eos_id):
    """Joint-tokenizer offsets avoid prefix-tokenization masking errors."""
    import torch
    labels = torch.full_like(ids, -100)
    positions = []
    for i, (left, right) in enumerate(offsets):
        if right > start and left < end:
            if left < start or right > end:
                raise ValueError("answer token crosses chat boundary")
            positions.append(i)
    if not positions or len(positions) > 32:
        raise ValueError("missing or overlong answer span")
    eos = positions[-1] + 1
    if eos >= ids.shape[1] or ids[0, eos].item() != eos_id:
        raise ValueError("answer must terminate with EOS")
    labels[0, positions + [eos]] = ids[0, positions + [eos]]
    return labels


class Qwen8Runtime:
    def __init__(self, model, processor, *, device="cpu", trainable_names=()):
        self.model, self.processor, self.device = model, processor, device
        self.trainable_names = tuple(trainable_names)

    @classmethod
    def from_local(cls, snapshot, *, trainable=False, seed=20260921):
        validate_snapshot(snapshot)  # Before optional imports or model access.
        if type(trainable) is not bool or type(seed) is not int or seed < 0:
            raise ValueError("invalid runtime settings")
        import torch
        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise ValueError("Qwen BF16 requires compatible CUDA; no precision fallback")
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
        processor = AutoProcessor.from_pretrained(str(snapshot), local_files_only=True, use_fast=True)
        if not processor.tokenizer.is_fast:
            raise ValueError("fast tokenizer offsets required")
        torch.manual_seed(seed)
        model = Qwen3VLForConditionalGeneration.from_pretrained(str(snapshot), local_files_only=True,
            dtype=torch.bfloat16, device_map={"": "cuda:0"}, attn_implementation="sdpa")
        resolved = getattr(model.config, "_commit_hash", None)
        if resolved is not None and resolved != MODEL_REVISION:
            raise ValueError("loaded model revision mismatch")
        for p in model.parameters():
            p.requires_grad_(False)
        if trainable:
            model = configure_adapter(model, seed=seed)
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
            model.config.use_cache = False
        model.eval()
        return cls(model, processor, device="cuda:0",
                   trainable_names=[n for n, p in model.named_parameters() if p.requires_grad])

    def adapter_state(self):
        import torch
        names = dict(self.model.named_parameters())
        if not self.trainable_names or {n for n, p in names.items() if p.requires_grad} != set(self.trainable_names):
            raise ValueError("trainable state changed")
        if any(not torch.isfinite(names[n]).all() for n in self.trainable_names):
            raise ValueError("nonfinite adapter tensor")
        return {n: names[n].detach().cpu().clone() for n in self.trainable_names}

    def load_adapter_state(self, weights):
        import torch
        names = dict(self.model.named_parameters())
        if not self.trainable_names or set(weights) != set(self.trainable_names):
            raise ValueError("adapter keys mismatch")
        if any(weights[n].shape != names[n].shape or not torch.isfinite(weights[n]).all() for n in weights):
            raise ValueError("invalid adapter tensor")
        with torch.no_grad():
            for n, value in weights.items():
                names[n].copy_(value)

    def encode(self, image, answer=None):
        from PIL import Image, ImageOps
        image = ImageOps.pad(ImageOps.exif_transpose(image).convert("RGB"), (384, 384),
                             method=Image.Resampling.BICUBIC, color=(0, 0, 0))
        text = self.processor.apply_chat_template(messages(answer), tokenize=False,
                                                 add_generation_prompt=answer is None)
        inputs = self.processor(text=[text], images=[image], return_tensors="pt", padding=False,
            truncation=False, do_resize=False, return_offsets_mapping=answer is not None)
        ids, grid = inputs["input_ids"], inputs["image_grid_thw"]
        if ids.shape[0] != 1 or ids.shape[1] + (32 if answer is None else 0) > 2048:
            raise ValueError("context exceeds frozen bound; no truncation")
        if grid.shape != (1, 3) or grid[0].tolist() != [1, 24, 24]:
            raise ValueError("expected one 384 square image at patch16")
        if (ids == self.processor.image_token_id).sum().item() != 144:
            raise ValueError("expected exactly 144 image tokens")
        if answer is not None:
            prompt = self.processor.apply_chat_template(messages(), tokenize=False, add_generation_prompt=True)
            if not text.startswith(prompt + answer) or prompt.count(self.processor.image_token) != 1:
                raise ValueError("ambiguous answer template")
            expanded = prompt.replace(self.processor.image_token, self.processor.image_token * 144)
            offsets = inputs.pop("offset_mapping")[0].tolist()
            inputs["labels"] = answer_labels(ids, offsets, len(expanded), len(expanded) + len(answer),
                                             self.processor.tokenizer.eos_token_id)
        return {k: v.to(self.device) for k, v in inputs.items()}

    def loss(self, image, answer):
        return self.model(**self.encode(image, answer), use_cache=False).loss

    def generate(self, image):
        import torch
        self.model.eval()
        with torch.inference_mode():
            inputs = self.encode(image)
            output = self.model.generate(**inputs, max_new_tokens=32, do_sample=False,
                                         num_beams=1, use_cache=True)
            text = self.processor.batch_decode(output[:, inputs["input_ids"].shape[1]:],
                        skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
        if type(text) is not str:
            raise ValueError("decoded response must be text")
        return text

