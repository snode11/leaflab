"""Private metadata by default; explicit verified pixels-only image copies."""
import base64
import hashlib
from html import escape
import io
import json
import warnings

from leaflab.storage.errors import StorageError, require, sanitized
from leaflab.storage.images import MAX_IMAGE

MAX_EXPORT = 64*1024**2
NOTICE = ('Observed model behavior, not correctness or diagnosis. Scores are uncalibrated. '
          'Without the retained original, metadata alone cannot replay this test. '
          'Exported PNG pixels are metadata-stripped copies, not original-file bytes.')


def private_free(value):
    """Exclude local display/location fields; preserve numerical/model evidence."""
    if type(value) is dict:
        return {k:private_free(v) for k,v in value.items() if k not in
                ('title','filename','path','root','exif') and not k.endswith(('_path','_root'))}
    if type(value) is list:
        return [private_free(v) for v in value]
    if type(value) is str and (value.startswith(('/Users/','/home/','/private/','/root/'))
                              or ':\\Users\\' in value):
        return '[private location omitted]'
    return value


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',', ':'),ensure_ascii=False,allow_nan=False).encode('utf8')


def export_image(image, view, reconstruct):
    data, observed = reconstruct(image,view)
    require(observed == view, 'Recorded view cannot be reproduced.', 'integrity')
    # An admitted compressed original may expand beyond 8 MiB as lossless PNG.
    # Only that export copy uses the report budget; specialist variants do not.
    limit = MAX_EXPORT if view['view_id'] == 'original' else MAX_IMAGE
    require(type(data) is bytes and 0 < len(data) <= limit,
            'Reconstructed export exceeds its byte bound.', 'size_limit')
    from PIL import Image, ImageOps
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as original:
                require(original.format == 'PNG' and getattr(original,'n_frames',1) == 1
                        and 0 < original.width*original.height <= 20_000_000,
                        'Export requires a single PNG up to 20 megapixels.', 'invalid_image')
                pixels = ImageOps.exif_transpose(original).convert('RGB')
                require(pixels.size == (view['width'],view['height'])
                        and hashlib.sha256(pixels.tobytes()).hexdigest() == view['rgb_sha256'],
                        'Reconstructed pixels differ.', 'integrity')
                clean = Image.frombytes('RGB',pixels.size,pixels.tobytes())
                output = io.BytesIO(); clean.save(output,format='PNG')
    except (Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
        raise StorageError('Export image exceeds safe decoded bounds.','invalid_image') from exc
    png = output.getvalue()
    require(len(png) <= limit, 'Export view exceeds its bound.', 'size_limit')
    # The encoded input may be the original JPEG; never mislabel clean PNG as it.
    return dict(image_id=image['image_id'],view_id=view['view_id'],original_sha256=image['original_sha256'],
                model_input_sha256=view['encoded_sha256'],rgb_sha256=view['rgb_sha256'],
                export_sha256=hashlib.sha256(png).hexdigest(),media_type='image/png',
                data_base64=base64.b64encode(png).decode('ascii'))


@sanitized
def export_run(records, run_id, format='json', include_images=False, reconstruct_view=None):
    require(format in ('json','html') and type(include_images) is bool, 'Invalid test export options.')
    require(not include_images or callable(reconstruct_view), 'Image reconstruction is unavailable.', 'unavailable')
    snapshot = records.snapshot(run_id)
    report = private_free(snapshot)
    report.update(notice=NOTICE,privacy='Display titles, filenames and local paths omitted; request SHA binds the original private request.',
                  export_images=[])
    run = snapshot['run']
    images = {i['image_id']:i for i in run['images']}
    size = len(encoded(report))
    require(size <= MAX_EXPORT, 'Export exceeds 64 MiB.', 'size_limit')
    if include_images:
        seen = set()
        for step in run['steps']:
            key = (step['image_id'],step['view_id'])
            if step['view'] is None or key in seen:
                continue
            seen.add(key)
            item = export_image(images[step['image_id']],step['view'],reconstruct_view)
            size += len(encoded(item))+1
            require(size <= MAX_EXPORT, 'Export exceeds 64 MiB.', 'size_limit')
            report['export_images'].append(item)
    if format == 'json':
        data,mime = encoded(report),'application/json; charset=utf-8'
    else:
        data,mime = render_html(report).encode('utf8'),'text/html; charset=utf-8'
    require(len(data) <= MAX_EXPORT, 'Export exceeds 64 MiB.', 'size_limit')
    return data,mime


def render_html(report):
    from .contracts import summarize
    e = lambda value: escape(str(value),quote=True)
    run = report['run']
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>Saved image test</title><style>body{font:15px/1.5 system-ui;margin:2rem auto;max-width:1000px;padding:1rem}'
             'table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:.5rem;text-align:left}'
             'pre{white-space:pre-wrap;overflow-wrap:anywhere}img{max-width:100%;height:auto}</style></head><body>',
             '<h1>Saved image test</h1><p>'+e(NOTICE)+'</p>',
             '<p>Status: '+e(run['status'])+' · '+e(run['suite_id'])+'</p>',
             '<h2>Exact workload counts</h2><pre>'+e(json.dumps(run['counts'],sort_keys=True))+'</pre>',
             '<h2>Per-view observations</h2><table><tr><th>Image</th><th>Model</th><th>View</th>'
             '<th>Status</th><th>Output</th><th>Seconds</th></tr>']
    for step in run['steps']:
        pred = step['prediction'] or {}
        label = pred.get('predicted_label',pred.get('label')) or 'Unavailable'
        values = [step['image_id'],step['model_id'],step['view_id'],step['status'],label,step['elapsed_seconds']]
        parts.append('<tr>'+''.join('<td>'+e(v)+'</td>' for v in values)+'</tr>')
    parts.append('</table>')
    if run['kind'] == 'specialist':
        summary = summarize(run['steps'],list(i['image_id'] for i in run['images']),run['models'])
        parts.append('<h2>Checks against encoding control</h2><p>Three requested changes per model. '
                     'Unavailable comparisons are not stable; encoding changes are separate.</p><pre>'+
                     e(json.dumps(summary,sort_keys=True,indent=2))+'</pre>')
    for item in report['export_images']:
        parts.append('<figure><img alt="'+e(item['view_id'])+'" src="data:image/png;base64,'+
                     item['data_base64']+'"><figcaption>'+e(item['image_id'])+' · '+e(item['view_id'])+'</figcaption></figure>')
    # Avoid duplicating embedded pixels in the human-readable metadata appendix.
    details = dict(report,export_images=[{k:v for k,v in i.items() if k != 'data_base64'}
                                       for i in report['export_images']])
    parts.append('<h2>Replay identities and raw evidence</h2><pre>'+e(json.dumps(details,sort_keys=True,indent=2))+'</pre></body></html>')
    return ''.join(parts)
