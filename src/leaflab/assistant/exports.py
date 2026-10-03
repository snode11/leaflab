"""Offline saved evidence reports; optional previews are sanitized again."""
import base64
import html
import json
import re

from leaflab.storage.errors import require, sanitized
from leaflab.storage.images import inspect_image
from leaflab.storage.exports import private_free

NOTICE='Similarity is a retrieval score. Generated descriptions are model outputs, not verified facts. Source links require the local application.'
MAX_EXPORT=8*1024**2


def _private(value):
    value=private_free(value)
    if type(value) is dict:
        return {k:_private(v) for k,v in value.items() if not any(word in k.lower() for word in ('password','secret','api_key','credential'))}
    if type(value) is list:return [_private(v) for v in value]
    if type(value) is str:
        value=re.sub(r'(?:/(?:Users|home|root|tmp|private)/[^\s<>"\']+|[A-Za-z]:[\\/][^\s<>"\']+)',
            '[local path omitted]',value)
        value=re.sub(r'sk-[A-Za-z0-9_-]{8,}','[private value omitted]',value)
    return value


@sanitized
def export_saved(saved,*,format='html',thumbnails=None):
    require(type(saved) is dict and format in ('html','json'),'Unsupported saved export.')
    document=dict(schema_version=1,notice=NOTICE,saved=_private(saved))
    snapshot=saved['snapshot']
    allowed={i['id'] for i in snapshot['items']}
    if snapshot['item'] is not None:allowed.add(snapshot['item']['id'])
    if thumbnails is not None:
        require(type(thumbnails) is dict and set(thumbnails)<=allowed and len(thumbnails)<=100,
                'Thumbnail inclusion must use saved image identities.')
        sanitized_previews={}
        total=0
        for key,data in sorted(thumbnails.items()):
            preview=inspect_image(data)[3]
            total+=len(preview)*4//3+4
            require(total<=MAX_EXPORT//2,'Too many thumbnails.','size_limit')
            sanitized_previews[key]=base64.b64encode(preview).decode('ascii')
        document['thumbnails']=sanitized_previews
    if format=='json':
        result=(json.dumps(document,sort_keys=True,allow_nan=False,ensure_ascii=True)+'\n').encode()
    else:
        escape=lambda value:html.escape(str(value),quote=True)
        result=document['saved'];evidence=result['snapshot']['result']
        output=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>Saved visual evidence</title><style>body{font:16px system-ui;max-width:64rem;margin:2rem auto;padding:1rem;line-height:1.5}img{max-width:20rem;height:auto}td,th{text-align:left;padding:.5rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body>',
            '<h1>'+escape(result['title'] or 'Saved visual evidence')+'</h1><p>'+escape(NOTICE)+'</p>',
            '<p>Saved '+escape(result['created_at'])+' · evidence '+escape(result['id'])+'</p>']
        if evidence['kind']=='describe':output.append('<h2>Generated description</h2><p>'+escape(evidence['text'])+'</p>')
        else:
            query=evidence['query'];output.append('<h2>Search</h2><p>'+escape(query.get('query_text') or 'Image similarity search')+'</p>')
            output.append('<table><tr><th>Rank</th><th>Local image</th><th>Similarity</th></tr>')
            for match in evidence['matches']:
                output.append('<tr><td>'+escape(match['rank'])+'</td><td>'+escape(match['item_id'])+'</td><td>'+escape(match['similarity'])+'</td></tr>')
            output.append('</table>')
        for key,data in document.get('thumbnails',{}).items():
            output.append('<figure><img alt="Saved image preview" src="data:image/jpeg;base64,'+data+'"><figcaption>'+escape(key)+'</figcaption></figure>')
        output.append('<details><summary>Retained execution and input identity</summary><pre>'+escape(json.dumps(result['snapshot'],sort_keys=True,ensure_ascii=True,indent=2))+'</pre></details>')
        output.append('<p>Thumbnails are omitted unless explicitly included. Original images, filenames and metadata are not embedded.</p></body></html>')
        result='\n'.join(output).encode()
    require(len(result)<=MAX_EXPORT,'Export exceeds its size limit.','size_limit')
    return result
