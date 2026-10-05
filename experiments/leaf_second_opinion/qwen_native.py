"""Thin original CUDA Qwen adapter; no public native campaign route."""
import gc
import io

from .contracts import CollectionError, Limits, REVISION, SessionSpec, require
from .native_preflight import check_native_preflight, snapshot_path


def _check_memory(torch):
    import psutil
    require(torch.cuda.memory_allocated(0) <= 24*2**30
            and torch.cuda.memory_reserved(0) <= 24*2**30
            and psutil.Process().memory_info().rss <= 32*2**30, "native memory ceiling exceeded")


class QwenCudaAdapter:
    def __init__(self, legacy_root, *, profile, runtime_factory=None,
                 verify_assets=None, probe_device=None, on_stage=None):
        self.runtime = None
        self.torch = None
        self.closed = False
        self.cleanup_failed = False
        self.preflight = check_native_preflight(legacy_root, profile=profile, limits=Limits(),
            incoming_bytes=0, verify_assets=verify_assets, probe_device=probe_device,on_stage=on_stage)
        if on_stage is not None:on_stage('model_load')
        failure = False
        try:
            import torch
            from experiments.leaf_reference.qwen_runtime import QwenRuntime
            self.torch = torch
            self.runtime = (runtime_factory or QwenRuntime.from_local)(
                snapshot_path(legacy_root), trainable=False, seed=20260921)
            require(self.runtime.device == "cuda:0" and self.runtime.trainable_names == (),
                    "runtime profile mismatch")
            _check_memory(torch)
        except Exception:
            failure = True
        if failure:
            self.close()
            raise CollectionError("fixed Qwen initialization refused")

    def predict(self, data):
        require(not self.closed and self.runtime is not None, "Qwen adapter closed")
        require(type(data) is bytes and 0 < len(data) <= 8*2**20, "bounded source JPEG required")
        image = None
        try:
            from PIL import Image
            with Image.open(io.BytesIO(data)) as source:
                require(source.format == "JPEG" and source.mode == "RGB" and source.size == (448, 448)
                        and getattr(source, "n_frames", 1) == 1 and source.getexif().get(274, 1) == 1,
                        "canonical source JPEG required")
                source.load()
                image = source.copy()
            _check_memory(self.torch)
            self.torch.cuda.synchronize(0)
        except Exception:
            if image is not None:
                image.close()
            raise CollectionError("Qwen preparation or resource check refused") from None
        failure = None
        raw = None
        try:
            raw = self.runtime.generate(image)
        except (ValueError, self.torch.cuda.OutOfMemoryError):
            failure = "integrity"
        except Exception:
            failure = "prediction"
        finally:
            image.close()
        try:
            self.torch.cuda.synchronize(0)
            _check_memory(self.torch)
        except Exception:
            failure = "integrity"
        if failure == "integrity":
            raise CollectionError("Qwen recipe or resource refusal")
        if failure == "prediction":
            raise RuntimeError("Qwen prediction failed")
        try:
            require(type(raw) is str and len(raw.encode("utf-8")) <= 32768, "Qwen decoded text contract")
        except (ValueError, UnicodeError):
            raise CollectionError("Qwen decoded text refused") from None
        return {"raw_text": raw}

    def close(self):
        if self.closed:
            require(not self.cleanup_failed, "Qwen cleanup incomplete")
            return
        self.closed = True
        runtime, self.runtime = self.runtime, None
        if runtime is not None:
            runtime.model = None
            runtime.processor = None
        runtime = None
        gc.collect()
        failed = False
        try:
            if self.torch is not None:
                self.torch.cuda.synchronize(0)
                self.torch.cuda.empty_cache()
        except Exception:
            failed = True
        self.torch = None
        self.cleanup_failed = failed
        if failed:
            raise CollectionError("Qwen cleanup incomplete")


def qwen_factory(spec, *, legacy_root, profile):
    require(type(spec) is SessionSpec and spec.model == "qwen" and spec.fold is None
            and spec.purpose in ("production", "cold") and 0 < len(spec.keys) <= 580
            and (spec.purpose != "cold" or len(spec.keys) == 1)
            and len(set(spec.keys)) == len(spec.keys)
            and all(key.model == "qwen" and key.view == "original" and key.purpose == spec.purpose
                    for key in spec.keys), "fixed Qwen session required")
    return QwenCudaAdapter(legacy_root, profile=profile)
