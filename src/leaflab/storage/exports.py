"""Privacy-first case reports; user text is never executable spreadsheet/HTML content."""
import base64
import csv
import html
import io
import json
import re

from .errors import require

NOTICE = 'Uncalibrated closed-set model suggestions, not a verified diagnosis. Notes are user-authored.'
MAX_EXPORT = 64 * 1024**2


def private_free(value):
    if type(value) is dict:
        return {k: private_free(v) for k, v in value.items()
                if k.lower() not in {'path', 'filename', 'exif', 'root', 'origin'}
                and not k.lower().endswith(('_path', '_filename', '_root', '_origin'))}
    if type(value) is list:
        return [private_free(v) for v in value]
    if type(value) is str and (value.startswith('/') or re.match(r'^[A-Za-z]:[\\/]', value)):
        return '[local path omitted]'
    return value


def cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r')) else value


def export_case(store, case_id, format, include_images):
    require(format in ('json', 'csv', 'html') and type(include_images) is bool, 'Unsupported export choice.')
    case = private_free(store.get_case(case_id))
    document = dict(schema_version=1, notice=NOTICE, case=case)
    if include_images and format != 'html':
        used = 0
        for image in case['images']:
            if image['retained_original']:
                raw = store.read_image(image['id'])
                used += ((len(raw)+2)//3)*4
                require(used <= MAX_EXPORT//2, 'Export is too large; use a workspace backup.', 'size_limit')
                image['original_base64'] = base64.b64encode(raw).decode('ascii')
    if format == 'json':
        output = json.dumps(document, sort_keys=True, ensure_ascii=True, allow_nan=False) + '\n'
    elif format == 'csv':
        stream = io.StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(('section', 'field', 'value'))
        writer.writerow(('notice', 'scope', NOTICE))
        for key in ('id', 'title', 'plant', 'plot', 'observed_on'):
            writer.writerow(('case', key, cell(case[key])))
        for section in ('images', 'observations', 'runs'):
            for row in case[section]:
                for key, value in row.items():
                    writer.writerow((section, key, cell(json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value)))
        output = stream.getvalue()
    else:
        output = html_report(store, case, include_images)
    encoded = output.encode('utf-8')
    require(len(encoded) <= MAX_EXPORT, 'Export is too large; use a workspace backup.', 'size_limit')
    return encoded


def html_report(store, case, include_images):
    def escape(value):
        return html.escape(str(value))
    def details(value):
        if type(value) is dict:
            return '<dl>' + ''.join('<dt>'+escape(key)+'</dt><dd>'+details(item)+'</dd>'
                                    for key,item in value.items()) + '</dl>'
        if type(value) is list:
            return '<ul>' + ''.join('<li>'+details(item)+'</li>' for item in value) + '</ul>'
        return escape(value)
    pieces = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<title>LeafLab saved case</title><style>body{font:16px system-ui;max-width:60rem;margin:2rem auto;padding:1rem;line-height:1.5;color:#172c24}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.5rem;border-bottom:1px solid #bbb}dt{font-weight:600}dd{margin:0 0 .5rem;overflow-wrap:anywhere}article,figure{margin:1rem 0;padding:1rem;border:1px solid #ddd}img{max-width:100%;height:auto}.note{white-space:pre-wrap}@media print{body{margin:0}article{break-inside:avoid}}</style></head><body>',
        '<h1>'+escape(case['title'])+'</h1><p>'+escape(NOTICE)+'</p>',
        '<h2>Case details</h2>'+details({key:case[key] for key in ('id','plant','plot','observed_on','created_at','updated_at')}),
        '<h2>Saved images</h2>']
    preview_total = 0
    for image in case['images']:
        pieces.append('<figure><figcaption>Image '+escape(image['id'])+' · '+escape(image['width'])+' × '
                      +escape(image['height'])+' · '+escape(image['media_type'])+'</figcaption>')
        if include_images and image['retained_original']:
            data = store.preview(image['id'])
            preview_total += len(data)*4//3+4
            require(preview_total <= MAX_EXPORT//2, 'Report is too large; use a workspace backup.', 'size_limit')
            pieces.append('<img alt="Saved leaf preview" src="data:image/jpeg;base64,'+base64.b64encode(data).decode('ascii')+'">')
        pieces.append('<p>Original '+('retained' if image['retained_original'] else 'not retained; reanalysis unavailable')
                      +'. Content SHA-256: '+escape(image['sha256'])+'</p></figure>')
    pieces.append('<h2>Recorded model suggestions</h2>')
    if not case['runs']:
        pieces.append('<p>No model results recorded.</p>')
    for run in case['runs']:
        result = run['result']
        pieces.append('<article><h3>'+escape(result.get('model','Recorded model'))+'</h3><p>Image '
                      +escape(run['image_id'])+' · attempt '+escape(run['attempt'])+' · '+escape(run['created_at'])+'</p>')
        pieces.append('<p>Status: '+escape(result.get('status','unknown'))+'; suggestion: '
                      +escape(result.get('predicted_label') or 'none')+'</p>')
        if type(result.get('labels')) is list and type(result.get('probabilities')) is list:
            pieces.append('<table><caption>Ordered uncalibrated scores</caption><tr><th>Label</th><th>Score</th></tr>')
            for label, score in zip(result['labels'],result['probabilities']):
                pieces.append('<tr><td>'+escape(label)+'</td><td>'+escape(score)+'</td></tr>')
            pieces.append('</table>')
        pieces.append('<details><summary>Recorded model identity</summary>'+details(result.get('identity'))+'</details></article>')
    pieces.append('<h2>Observations</h2><p>These are user-authored notes, not model measurements.</p>')
    for note in case['observations']:
        pieces.append('<article><p>'+escape(note['author'])+' · '+escape(note['created_at'])+'</p><p class="note">'
                      +escape(note['note'])+'</p><p>Suggested label: '+escape(note['suggested_label'] or 'none')
                      +'; uncertain: '+escape(note['uncertain'])+'</p></article>')
    pieces.append('<p>Images are omitted by default. Explicit HTML inclusion uses metadata-free previews, not EXIF-bearing originals.</p></body></html>')
    return ''.join(pieces)
