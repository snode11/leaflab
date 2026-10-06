"""One captioner invocation in the shared owned child; no implicit retries."""
import hashlib
import sys
from pathlib import Path

from .contracts import current_profile


def execute_description_job(records, legacy_root, job_id, *, captioner=None):
    token = records.claim(job_id)
    safe = None
    try:
        snapshot = records.snapshot(job_id)
        image = snapshot['image']
        data = records.read_original(image['image_id'])
        if (hashlib.sha256(data).hexdigest() != image['input_sha256']
                or current_profile() != snapshot['profile']):
            safe = 'identity_changed'
        else:
            records.set_phase(job_id, token, 'processing')
            if captioner is None:
                from leaflab.assistant.understand import describe_image
                captioner = describe_image
            result = captioner(data, legacy_root=Path(legacy_root))
            records.stage_result(job_id, token, result)
    except Exception as exc:
        code = getattr(exc, 'code', None)
        safe = code if type(code) is str and code in (
            'invalid_image','identity_changed','unavailable') else 'runtime_failure'
    # Discard third-party exception, input and result before the possible late-write refusal.
    data = result = captioner = None
    if safe is not None:
        records.stage_error(job_id, token, safe)


def run_description_worker(workspace, quota, min_free, legacy_root, job_id):
    from leaflab.storage import Store
    from .records import DescriptionRecords
    failed = False
    try:
        records = DescriptionRecords(Store(Path(workspace), quota_bytes=quota, min_free_bytes=min_free))
        execute_description_job(records, legacy_root, job_id)
    except Exception:
        failed = True
    if failed:
        sys.stderr.write('description_worker_failed\n')
        raise SystemExit(1) from None
