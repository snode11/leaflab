"""Fixed Qwen pre-run checks. A sample is not peak enforcement or run authority."""
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
import shutil

from .admission import read_small
from .contracts import (CollectionError, Limits, REVISION, canonical_bytes,
                        historical_profile, require, sha)

RUNTIME_SHA256 = "27db229dcbd5b7e4426575e9a2e93d4839c50938d6a7def8538dd11d1cee06f9"
CONFIG_SHA256 = "edac7703329133edfc53e46ac0081835144c99d7eebf28b71c732694d435224d"


@dataclass(frozen=True)
class NativePreflight:
    profile_sha256: str
    snapshot_receipt_sha256: str
    runtime_source_sha256: str
    software: tuple
    device: tuple
    limits: Limits
    native_execution: str = "blocked"


def snapshot_path(root):
    return root/"outputs/ubuntu_assets/fyp_model_store/qwen3_vl_4b"/REVISION


def _verify_assets(root):
    # This reads full shards. Call only AFTER device/RAM/disk refusal gates.
    from leaflab.assistant.understand import _verify_snapshot
    return _verify_snapshot(root)


def _probe_device():
    import torch
    import psutil
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(),
            "fixed CUDA BF16 device unavailable")
    properties = torch.cuda.get_device_properties(0)
    free, total = torch.cuda.mem_get_info(0)
    return dict(device="cuda:0", cuda_available=True, bf16_supported=True,
        name=properties.name, capability=tuple(torch.cuda.get_device_capability(0)),
        total_vram_bytes=total, free_vram_bytes=free,
        allocated_vram_bytes=torch.cuda.memory_allocated(0),
        reserved_vram_bytes=torch.cuda.memory_reserved(0), cuda_runtime=torch.version.cuda,
        torch_version=str(torch.__version__), rss_bytes=psutil.Process().memory_info().rss,
        physical_ram_bytes=psutil.virtual_memory().total)


def validate_device(value):
    fields = {"device", "cuda_available", "bf16_supported", "name", "capability",
        "total_vram_bytes", "free_vram_bytes", "allocated_vram_bytes", "reserved_vram_bytes",
        "cuda_runtime", "torch_version", "rss_bytes", "physical_ram_bytes"}
    require(type(value) is dict and set(value) == fields, "closed device report required")
    require(value["device"] == "cuda:0" and value["cuda_available"] is True
            and value["bf16_supported"] is True, "fixed CUDA BF16 device unavailable")
    for key in ("device", "name", "cuda_runtime", "torch_version"):
        require(type(value[key]) is str and 0 < len(value[key]) <= 256, "device text required")
    capability = value["capability"]
    require(type(capability) is tuple and len(capability) == 2
            and all(type(v) is int and v >= 0 for v in capability), "device capability required")
    for key in fields - {"device", "cuda_available", "bf16_supported", "name", "capability",
                         "cuda_runtime", "torch_version"}:
        require(type(value[key]) is int and value[key] >= 0, "device memory measurement required")
    require(0 < value["total_vram_bytes"] and 0 < value["physical_ram_bytes"]
            and value["free_vram_bytes"] <= value["total_vram_bytes"]
            and value["allocated_vram_bytes"] <= value["reserved_vram_bytes"] <= value["total_vram_bytes"]
            and value["rss_bytes"] <= value["physical_ram_bytes"], "inconsistent device memory")
    require(value["reserved_vram_bytes"] <= 24*2**30 and value["rss_bytes"] <= 32*2**30,
            "native memory ceiling exceeded")


def check_native_preflight(legacy_root, *, profile, limits, incoming_bytes,
                          verify_assets=None, probe_device=None, on_stage=None):
    """Metadata → device/RAM/disk → full assets. Never opens an output or enables collection.

    Injected callables are fake-test seams, not evidence of native authorization.
    Real use needs separate permission to read/hash shards and query CUDA.
    """
    # Observation only: stage labels do not grant access or alter any gate.
    stage = on_stage if on_stage is not None else lambda name: None
    stage('metadata')
    require(type(profile) is dict and canonical_bytes(profile) == canonical_bytes(historical_profile()),
            "fixed historical profile required")
    require(type(limits) is Limits, "fixed limits required")
    Limits(**vars(limits))
    require(type(incoming_bytes) is int and 0 <= incoming_bytes <= limits.output_bytes,
            "invalid incoming byte reservation")
    root = Path(legacy_root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), "real absolute root required")
    snapshot = snapshot_path(root)
    from experiments.leaf_reference import qwen_runtime
    source_sha = sha(read_small(Path(qwen_runtime.__file__).absolute()))
    require(source_sha == RUNTIME_SHA256, "original runtime source changed")
    stage('snapshot')
    config = read_small(snapshot/"config.json", 65536)
    require(sha(config) == CONFIG_SHA256, "original snapshot config changed")
    read_small(snapshot/".cache/huggingface/download/config.json.metadata", 4096)
    try:
        receipt_sha = qwen_runtime.validate_snapshot(snapshot)
        stage('device')
        device = (probe_device or _probe_device)()
        stage('device')
        validate_device(device)
        stage('disk')
        require(shutil.disk_usage(root).free >= limits.headroom_bytes + limits.output_bytes + incoming_bytes,
                "native disk headroom insufficient")
        stage('assets')
        verified = (verify_assets or _verify_assets)(root)
        require(type(verified) is type(snapshot) and verified == snapshot, "verified snapshot path mismatch")
        # Recheck small identity after the verifier and before handing off to a loader.
        stage('snapshot')
        require(sha(read_small(snapshot/"config.json", 65536)) == CONFIG_SHA256
                and qwen_runtime.validate_snapshot(snapshot) == receipt_sha, "snapshot changed during preflight")
        stage('metadata')
        software = tuple((name, version(name)) for name in
                         ("torch", "transformers", "tokenizers", "Pillow", "huggingface-hub"))
    except Exception:
        raise CollectionError("native preflight refused") from None
    return NativePreflight(sha(canonical_bytes(profile)), receipt_sha, source_sha,
                           software, tuple(sorted(device.items())), limits)
