"""Bounded, path-free contact sheets/lists from immutable saved collections."""
import base64
import csv
import html
import io
import json

from leaflab.assistant.exports import _private
from leaflab.storage.errors import require, sanitized
from leaflab.storage.exports import cell
from leaflab.storage.images import inspect_image

MAX_EXPORT = 8 * 1024**2
NOTICE = ('A selected visual reference collection, not a verified diagnosis or a human-rated quality result. '
          'Manual edits are separate from automatic method evaluation. Original images are not redistributed.')


def _document(saved):
    require(type(saved) is dict and type(saved.get('result')) is dict, 'Saved collection required.')
    result = saved['result']; selection = result['selection']; items = result['items']
    require(type(items) is list and len(items) <= 100 and type(selection['selected_ids']) is list
            and [x['item_id'] for x in items] == selection['selected_ids'], 'Bounded selected identities required.', 'size_limit')
    # A closed projection avoids exporting any model vectors, source paths or future private fields.
    selection_keys = ('schema_version', 'method_id', 'query_id', 'pool_ids', 'selected_ids', 'automatic_selected_ids',
                      'items', 'requested_count', 'returned_count', 'shortage', 'user_modified',
                      'eligible_for_automatic_metrics', 'manual_edits', 'config', 'source_identity', 'index_identity')
    public_items = [{k: row[k] for k in ('item_id', 'image_sha256', 'group_id', 'collection_id')} for row in items]
    public = {k: saved[k] for k in ('id', 'command_id', 'job_id', 'parent_revision_id', 'title', 'created_at')}
    public['result'] = dict(schema_version=1, kind='curation', query=result['query'],
                            selection={k: selection[k] for k in selection_keys}, items=public_items,
                            experimental=result['experimental'], limitations=result['limitations'])
    return dict(schema_version=1, notice=NOTICE, saved=_private(public))


@sanitized
def export_collection(snapshot, *, format='html', thumbnails=None):
    require(type(format) is str and format in ('html', 'csv', 'json'), 'Unsupported collection export.')
    document = _document(snapshot)
    previews = {}
    if thumbnails is not None:
        allowed = set(snapshot['result']['selection']['selected_ids'])
        require(type(thumbnails) is dict and len(thumbnails) <= 100 and set(thumbnails) <= allowed,
                'Previews must belong to selected saved images.')
        require(all(type(data) is bytes for data in thumbnails.values()), 'Preview bytes required.')
        require(sum(len(data) for data in thumbnails.values()) <= MAX_EXPORT, 'Preview byte budget exceeded.', 'size_limit')
        # Explicit preview inclusion only: existing pixels-only sanitizer strips all inherited metadata.
        for item_id, data in sorted(thumbnails.items()):
            preview = inspect_image(data)[3]
            previews[item_id] = base64.b64encode(preview).decode('ascii')
        require(sum(len(data) for data in previews.values()) <= MAX_EXPORT, 'Encoded preview budget exceeded.', 'size_limit')
    saved = document['saved']; result = saved['result']; selection = result['selection']
    if format == 'json':
        if previews: document['thumbnails'] = previews
        raw = (json.dumps(document, sort_keys=True, ensure_ascii=True, allow_nan=False) + '\n').encode()
    elif format == 'csv':
        stream = io.StringIO(newline=''); writer = csv.writer(stream)
        writer.writerow(('title', 'method_id', 'position', 'item_id', 'image_sha256', 'group_id', 'original_rank', 'reason'))
        for position, (item, reason) in enumerate(zip(result['items'], selection['items']), 1):
            writer.writerow([cell(value) for value in (saved['title'], selection['method_id'], position,
                             item['item_id'], item['image_sha256'], item['group_id'] or '', reason['original_rank'], reason['reason'])])
        raw = stream.getvalue().encode()
    else:
        escape = lambda value: html.escape(str(value), quote=True)
        parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
                 '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Reference collection</title>',
                 '<style>body{font:16px system-ui;max-width:64rem;margin:2rem auto;padding:1rem}figure{display:inline-block;max-width:16rem;vertical-align:top;padding:1rem}img{max-width:100%}pre{white-space:pre-wrap;overflow-wrap:anywhere}@media print{figure{break-inside:avoid}}</style></head><body>',
                 '<h1>' + escape(saved['title'] or 'Reference collection') + '</h1><p>' + escape(NOTICE) + '</p>',
                 '<p>Method: ' + escape(selection['method_id']) + '; selected ' + escape(selection['returned_count']) +
                 ' of requested ' + escape(selection['requested_count']) + '; shortage ' + escape(selection['shortage']) + '</p>',
                 '<p>Query: ' + escape(result['query'].get('query_text', 'Existing image query')) + '</p>']
        for position, item in enumerate(result['items'], 1):
            key = item['item_id']; parts.append('<figure><figcaption>' + escape(position) + '. ' + escape(key) + '</figcaption>')
            if key in previews: parts.append('<img alt="Selected reference preview" src="data:image/jpeg;base64,' + previews[key] + '">')
            parts.append('</figure>')
        parts.append('<details><summary>Portable identity manifest</summary><pre>' +
                     escape(json.dumps(document, sort_keys=True, ensure_ascii=True, indent=2)) + '</pre></details></body></html>')
        raw = '\n'.join(parts).encode()
    require(len(raw) <= MAX_EXPORT, 'Export exceeds 8 MiB.', 'size_limit')
    return raw
