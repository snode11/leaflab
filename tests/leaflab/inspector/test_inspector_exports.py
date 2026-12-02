import json

import pytest

from leaflab.inspector.exports import export_report
from leaflab.storage import StorageError
from test_inspector_records import records, snapshot, view


def test_exports_preserve_population_escape_text_and_do_not_read_source(records):
    report = records.save('export', snapshot(), title='<script>report</script>', view=view())
    assert json.loads(export_report(report, format='json')) == report
    html = export_report(report, format='html').decode()
    assert '<script>' not in html and '&lt;script&gt;' in html
    assert 'Annotation-relative' in html and '30' in html
    csv = export_report(report, format='csv').decode()
    import csv as csv_module
    parsed = list(csv_module.reader(csv.splitlines()))
    assert sum(bool(r) and len(r[0]) == 32 for r in parsed) == 30
    assert 'raw_text' in csv and '<script>=leaf' in csv


def test_csv_contains_full_population_summary_and_view_context(records):
    context = view(); context.update(outcome='regressed', query='leaf')
    report = records.save('summary', snapshot(), view=context)
    csv = export_report(report, format='csv').decode()
    assert 'Annotation-relative' in csv and 'source_summary' in csv
    assert 'macro_f1' in csv and 'plantcity' in csv and 'view_context' in csv
    assert 'regressed' in csv and '30' in csv


def test_export_total_size_refuses_without_truncation(records, monkeypatch):
    report = records.save('bounded-export', snapshot(), view=view())
    monkeypatch.setattr('leaflab.inspector.exports.MAX_EXPORT', 100)
    with pytest.raises(StorageError): export_report(report, format='html')


def test_standalone_html_is_readable_with_pair_metrics_and_selected_cases(records):
    context = view(); context['selected_ids'] = [snapshot()['rows'][0]['image_id']]
    report = records.save('readable', snapshot(), title='<script>report</script>', view=context)
    html = export_report(report, format='html').decode()
    assert '<style>' in html and 'Before accuracy' in html and 'After macro-F1' in html
    assert '100.00%' in html and '0.3333' in html and 'Still correct' in html
    assert 'Qwen/Qwen3-VL-4B-Instruct' in html and 'qwen_pretrained' in html and 'qwen_lora' in html
    assert 'e'*40 in html and 'a'*64 in html and 'Selected examples' in html
    assert '<script>' not in html and '&lt;script&gt;' in html


def test_csv_names_schema_and_both_exact_model_identities(records):
    report = records.save('identity-csv', snapshot(), view=view())
    data = export_report(report, format='csv').decode()
    assert 'schema_version,1' in data and 'pair_before' in data and 'pair_after' in data
    assert 'Qwen/Qwen3-VL-4B-Instruct' in data and 'qwen_pretrained' in data
    assert 'qwen_lora' in data and 'e'*40 in data and 'a'*64 in data


def test_csv_formula_and_selected_only_preview_bounds(records):
    data = snapshot(); data['rows'][0]['before']['raw_text'] = '=SUM(1,2)'
    context = view(); context['selected_ids'] = [data['rows'][0]['image_id']]
    report = records.save('csv', data, view=context)
    assert "'=SUM" in export_report(report, format='csv').decode()
    with pytest.raises(StorageError):
        export_report(report, format='csv', previews={context['selected_ids'][0]: b'jpeg'})
    with pytest.raises(StorageError):
        export_report(report, format='html', previews={data['rows'][1]['image_id']: b'jpeg'})
    with pytest.raises(StorageError):
        export_report(report, format='html', previews={context['selected_ids'][0]: b'x'*(256*1024+1)})
