"""Generated smoke-boundary regressions; never invoke the native run."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('upload_smoke', Path('scripts/acceptance/upload_description_acceptance.py'))
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def receipt():
    return dict(status='passed', error=None, total_bound_seconds=420)


def test_late_cleanup_cannot_publish_a_pass():
    value, raw = smoke.final_receipt(receipt(), retained_bytes=100, elapsed=420.01,
                                    cleanup_verified=True)
    assert value['status'] == 'failed' and value['error'] == 'acceptance_deadline'


def test_unclosed_owned_threads_or_worker_cannot_publish_a_pass():
    value, raw = smoke.final_receipt(receipt(), retained_bytes=100, elapsed=2,
                                    cleanup_verified=False)
    assert value['status'] == 'failed' and value['error'] == 'cleanup_unconfirmed'


def test_cap_includes_the_exact_final_encoded_receipt():
    value, raw = smoke.final_receipt(receipt(), retained_bytes=8*1024**2-10, elapsed=2,
                                    cleanup_verified=True)
    assert value['status'] == 'failed' and value['error'] == 'evidence_bound'
    value, raw = smoke.final_receipt(receipt(), retained_bytes=100, elapsed=2,
                                    cleanup_verified=True)
    assert value['status'] == 'passed'
    assert value['aggregate_retained_bytes'] == 100+len(raw)
