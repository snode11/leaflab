"""Pure arithmetic/panel checks; no model, image or browser operations."""
import importlib
import importlib.util

import pytest


def subject():
    assert importlib.util.find_spec('experiments.leaf_demo_benchmark') is not None
    return importlib.import_module('experiments.leaf_demo_benchmark')


def test_nearest_rank_p95_does_not_average_cases():
    summary = subject().summarize_samples([float(x) for x in range(1, 21)])
    assert summary['p95_ms'] == 19.0
    assert summary['mean_ms'] == 10.5
    assert summary['n'] == 20


@pytest.mark.parametrize('values', [[], [float('nan')], [-1.0], [float('inf')]])
def test_timing_summary_refuses_missing_or_invalid_measurements(values):
    with pytest.raises(ValueError):
        subject().summarize_samples(values)


def test_engineering_panel_preserves_fixed_counts():
    m = subject()
    from pathlib import Path
    import json
    panel = json.loads((Path(__file__).resolve().parents[2]/
        'outputs/analysis/leaf_errors_20260925/audit/engineering_panel.json').read_text())
    m.validate_panel(panel)
    assert len(panel['items']) == 12
    panel['measured_transactions_per_image'] = 1
    with pytest.raises(ValueError):
        m.validate_panel(panel)


@pytest.mark.parametrize('fail_at', [None, 6])
def test_transactions_are_fresh_and_failed_measurement_retains_samples(tmp_path, fail_at):
    from types import SimpleNamespace
    import hashlib
    m = subject()
    image = tmp_path / 'source.bin'
    image.write_bytes(b'fake-image')
    row = dict(image_id='one', image_path=image.name, image_sha256=hashlib.sha256(b'fake-image').hexdigest(),
               group_id='query', dataset_id='plantseg', label_id='late_blight')
    panel = dict(items=[row], image_root=str(tmp_path), crop_xyxy_normalized=[.25,.25,.75,.75])
    adapter = SimpleNamespace(reference_features=lambda image: [1.0])
    bank = SimpleNamespace(query=lambda feature: [])
    made = []

    class FakeSession:
        def __init__(self, actual_adapter, actual_bank):
            assert actual_adapter is adapter and actual_bank is bank
            made.append(self)
            self.baselines = 0

        def upload(self, data, *, known_group):
            assert known_group == 'query'
            return dict(upload_id='upload')

        def predict_baseline(self, upload):
            self.baselines += 1
            assert self.baselines == 1
            if len(made) == fail_at:
                raise RuntimeError('generated failure')
            adapter.reference_features(None)
            bank.query(None)
            return dict(status='complete', event_id='baseline', duration_ms=1.0)

        def predict_focus(self, upload, parent, box):
            return dict(status='complete', duration_ms=1.0)

        def export_record(self):
            return dict(reference_status='ready', references=[dict(group_id=str(i)) for i in range(4)])

    original_features, original_query = adapter.reference_features, bank.query
    result = m.measure_transactions(adapter, bank, panel, session_factory=FakeSession, max_seconds=10)
    assert adapter.reference_features == original_features and bank.query == original_query
    if fail_at is None:
        assert result['complete'] is True
        assert len(made) == 23 and result['classifier_calls'] == 46
        assert result['cases'][0]['summary']['automatic_ms']['n'] == 20
    else:
        assert result['complete'] is False
        assert len(made) == 6
        assert result['failure']['phase'] == 'baseline'
        assert result['failure']['trial_index'] == 5
        assert result['cases'][0]['complete'] is False
        assert len(result['cases'][0]['samples_ms']['automatic_ms']) == 2


def test_cli_publishes_incomplete_evidence_and_exits_nonzero(tmp_path, monkeypatch):
    import json
    m = subject()
    monkeypatch.setattr(m, 'benchmark', lambda *args: dict(complete=False, engineering_targets_passed=False,
        worst_case_p95_ms=None, peak_process_rss_bytes=123, wall_seconds=1.0))
    output = tmp_path / 'failed.json'
    with pytest.raises(SystemExit) as result:
        m.main(['--manifest','unused','--manifest-sha256','a'*64,'--panel','unused','--output',str(output)])
    assert result.value.code == 1
    assert json.loads(output.read_text())['complete'] is False
