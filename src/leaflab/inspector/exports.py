"""Population reports with explicit view context and optional selected previews."""
import base64
import csv
from html import escape
import io
import json

from leaflab.storage.errors import require, sanitized
from leaflab.storage.images import MAX_PREVIEW
from .records import validate_report

MAX_EXPORT = 64*1024**2
NOTICE = 'Annotation-relative historical comparison; not expert verification or deployment validation.'
STYLE = '''
body{font:15px/1.5 system-ui,sans-serif;color:#18212b;background:#fff;margin:2rem auto;padding:0 1rem;max-width:1200px}
h1,h2,h3{line-height:1.2}section{border:1px solid #ccd5df;border-radius:8px;padding:1rem;margin:1rem 0}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid #ccd5df;padding:.5rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{background:#eef2f6}pre{white-space:pre-wrap;overflow-wrap:anywhere}img{max-width:100%;height:auto}
.scroll{overflow-x:auto}.notice{border-left:4px solid #536b84;padding:.75rem;background:#eef2f6}
@media print{body{margin:0;font-size:11px}.scroll{overflow:visible}thead{display:table-header-group}tr,figure{break-inside:avoid}}
'''
OUTCOMES = {'improved': 'Improved', 'regressed': 'Regressed', 'still_correct': 'Still correct',
            'still_incorrect': 'Still incorrect', 'unresolved': 'Unresolved output'}


def escaped(value):
    return escape(str(value) if value is not None else '', quote=True)


def case_cells(row):
    values = [row[k] for k in ('image_id', 'source_id', 'label_id')]
    values.append(OUTCOMES[row['outcome']])
    for side in ('before', 'after'):
        prediction = row[side]
        values.append('<b>'+escaped(prediction['predicted_label'] or 'No label')+'</b><br>Status: '+
                      escaped(prediction['status'])+'<br>Reason: '+escaped(prediction['reason'])+
                      '<details><summary>Retained raw text</summary><pre>'+escaped(prediction['raw_text'])+'</pre></details>')
    return '<tr>'+''.join('<td>'+escaped(value)+'</td>' for value in values[:4])+''.join('<td>'+value+'</td>' for value in values[4:])+'</tr>'


def case_table(rows):
    return ('<div class="scroll"><table><thead><tr><th>Case</th><th>Source</th><th>Dataset annotation</th>'
            '<th>Outcome</th><th>Before</th><th>After</th></tr></thead><tbody>'+
            ''.join(case_cells(row) for row in rows)+'</tbody></table></div>')


def sheet(value):
    value = '' if value is None else str(value)
    return "'"+value if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')) else value


@sanitized
def export_report(report, *, format='html', previews=None):
    validate_report(report)
    require(format in ('html', 'csv', 'json'), 'Unsupported export format.')
    require(previews is None or (format == 'html' and type(previews) is dict
            and len(previews) <= 24 and set(previews) <= set(report['view']['selected_ids'])),
            'Only selected HTML previews may be included.')
    for data in (previews or {}).values():
        require(type(data) is bytes and 0 < len(data) <= MAX_PREVIEW and data.startswith(b'\xff\xd8'),
                'Invalid or oversized preview.', 'size_limit')
    snapshot = report['snapshot']
    if format == 'json':
        result = json.dumps(report, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    elif format == 'csv':
        stream = io.StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(['schema_version', snapshot['schema_version']])
        writer.writerow(['interpretation', NOTICE])
        writer.writerow(['report', sheet(report['title']), report['snapshot']['pair_id'], report['created_at']])
        for side in ('before', 'after'):
            pair = snapshot['pair'][side]
            writer.writerow(['pair_'+side, *[sheet(pair[key]) for key in
                             ('condition', 'title', 'model', 'revision', 'adapter_sha256')]])
        writer.writerow(['view_context', sheet(json.dumps(report['view'], sort_keys=True, ensure_ascii=False))])
        for source in snapshot['sources']:
            writer.writerow(['source_summary', source['source_id'], source['count'],
                             sheet(json.dumps(source, sort_keys=True, ensure_ascii=False))])
        writer.writerow(['provenance', sheet(json.dumps(snapshot['provenance'], sort_keys=True, ensure_ascii=False))])
        writer.writerow(['image_id', 'source_id', 'dataset_annotation', 'outcome', 'before_status', 'before_prediction',
                         'before_raw_text', 'before_reason', 'after_status', 'after_prediction', 'after_raw_text', 'after_reason'])
        for row in snapshot['rows']:
            values = [row[k] for k in ('image_id', 'source_id', 'label_id', 'outcome')]
            values += [row[side][key] for side in ('before', 'after') for key in ('status', 'predicted_label', 'raw_text', 'reason')]
            writer.writerow([sheet(value) for value in values])
        result = stream.getvalue().encode('utf-8')
    else:
        e = escaped
        parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
                 '<meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(report['title'])+'</title>',
                 '<style>'+STYLE+'</style></head><body><h1>'+e(report['title'])+'</h1>',
                 '<p class="notice">'+NOTICE+' Correctness is relative to retained dataset annotations; '
                 'this is not a new experiment, expert diagnosis or general deployment assessment.</p>',
                 '<p>Pair: '+e(snapshot['pair_id'])+' · schema '+str(snapshot['schema_version'])+
                 ' · saved '+e(report['created_at'])+'</p><h2>Before / after model identities</h2>',
                 '<div class="scroll"><table><tr><th>Condition</th><th>Model</th><th>Revision</th><th>Adapter SHA-256</th></tr>']
        for side in ('before', 'after'):
            pair = snapshot['pair'][side]
            parts.append('<tr><td>'+side.title()+': '+e(pair['title'])+'<br>'+e(pair['condition'])+'</td><td>'+
                         e(pair['model'])+'</td><td>'+e(pair['revision'])+'</td><td>'+e(pair['adapter_sha256'] or 'None (pretrained)')+'</td></tr>')
        parts.append('</table></div><h2>Full admitted population summaries</h2>')
        for source in snapshot['sources']:
            parts.append('<section><h3>'+e(source['name'])+' · '+str(source['count'])+' cases</h3><table>')
            for side in ('before', 'after'):
                metric = source[side]
                parts.append('<tr><th>'+side.title()+' accuracy</th><td>'+f"{metric['accuracy']:.2%}"+
                             '</td><th>'+side.title()+' macro-F1</th><td>'+f"{metric['macro_f1']:.4f}"+
                             '</td><th>Correct / invalid</th><td>'+str(metric['correct'])+' / '+str(metric['invalid'])+'</td></tr>')
            parts.append('</table><p>'+ ' · '.join(e(OUTCOMES[key])+': '+str(source['outcomes'][key]) for key in OUTCOMES)+'</p></section>')
        parts.append('<p>All three labels remain in macro-F1. Produced invalid/error outputs remain in the metric denominator. '
                     'If either side is invalid, its case is unresolved, not a confirmed improvement or regression; '
                     'therefore valid-to-valid transition counts alone need not equal the accuracy change.</p>')
        parts.append('<h2>View context (not a metric denominator)</h2><pre>'+e(json.dumps(report['view'], sort_keys=True))+'</pre>')
        parts.append('<h2>Selected examples</h2><p>'+str(len(report['view']['selected_ids']))+
                     ' user-selected cases, not a new benchmark or a claim of representativeness.</p>')
        selected = set(report['view']['selected_ids'])
        parts.append(case_table([row for row in snapshot['rows'] if row['image_id'] in selected]))
        for image_id in report['view']['selected_ids']:
            if image_id in (previews or {}):
                parts.append('<figure><img alt="Selected case '+e(image_id)+'" src="data:image/jpeg;base64,'+
                             base64.b64encode(previews[image_id]).decode('ascii')+'"><figcaption>'+e(image_id)+'</figcaption></figure>')
            elif previews is not None:
                parts.append('<p>'+e(image_id)+': preview unavailable; metadata retained.</p>')
        parts.append('<h2>All paired outcomes · '+str(len(snapshot['rows']))+'</h2>'+case_table(snapshot['rows']))
        parts.append('<details><summary>Retained provenance and exact summary data</summary><pre>'+
                     e(json.dumps(dict(provenance=snapshot['provenance'], sources=snapshot['sources']),
                                  sort_keys=True, indent=2))+'</pre></details></body></html>')
        result = ''.join(parts).encode('utf-8')
    require(len(result) <= MAX_EXPORT, 'Report exceeds the export bound.', 'size_limit')
    return result
