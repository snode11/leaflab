"""Generated-only collection orchestration; no automatic resume or native loading."""
from dataclasses import replace
import time

from .admission import expected_keys
from .contracts import (CollectionError, Limits, SessionSpec, canonical_bytes, decode_json,
                        require, sha)
from .journal import CollectionJournal, inspect_collection
from .lifecycle import run_session


def sessions(admission):
    result = []
    for purpose in ("production", "cold"):
        keys = expected_keys(admission, purpose=purpose)
        for model in ("compact", "dino"):
            for fold in range(3):
                selected = tuple(k for k in keys if (k.model, k.fold) == (model, fold))
                result.append(SessionSpec(purpose, model, fold, selected))
        qwen = tuple(k for k in keys if k.model == "qwen")
        if purpose == "production":
            result.append(SessionSpec(purpose, "qwen", None, qwen))
        else:
            result.extend(SessionSpec(purpose, "qwen", None, (key,)) for key in qwen)
    return tuple(result)


class SourceDispatch:
    """One-image transient cache per worker; no probe files are written."""
    def __init__(self, admission, source_bytes):
        self.items = {item.image_id:item for item in admission.source_items}
        self.source_bytes = source_bytes
        self.last_key = None
        self.views = None

    def __call__(self, key):
        from .views import prepare_source_views
        item = self.items[key.image_id]
        original_only = key.model == "qwen" or key.purpose == "cold"
        cache_key = (item.image_id, original_only)
        if self.last_key != cache_key:
            raw = self.source_bytes(item)
            self.views = prepare_source_views(raw, item, original_only=original_only)
            self.last_key = cache_key
        for prepared in self.views:
            metadata = decode_json(prepared.metadata_json)
            if metadata["view_id"] == key.view:
                return dict(data=prepared.data, view=metadata)
        raise CollectionError("missing fixed view")


def collect_generated(admission, output, *, source_bytes, worker_factory,
                      limits=Limits(), clock=time.monotonic, cancel=lambda:False):
    require(admission.synthetic is True, "native collection blocked")
    require(sha(canonical_bytes(replace(admission, admission_sha256=""))) == admission.admission_sha256,
            "admission digest conflict")
    with CollectionJournal.create(output, admission, limits, clock=clock) as journal:
        dispatch = SourceDispatch(admission, source_bytes)
        for spec in sessions(admission):
            try:
                if cancel():
                    break
                run_session(spec, dispatch=dispatch, process_factory=worker_factory,
                            journal=journal, clock=clock, cancel=cancel)
                if any(r["status"] != "loaded" for r in journal.load_results.values()):
                    break
                if any(r.status != "valid" and r.key.model != "qwen" for r in journal.responses.values()):
                    break
            except CollectionError:
                if journal.unreaped:
                    raise
                break
        return journal.publish()


def load_collection(output, admission, *, require_complete=True):
    result = inspect_collection(output, admission)
    require(not require_complete or result.status == "complete", "partial collection is not complete")
    return result
