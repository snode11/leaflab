"""Bounded manifest-only CONTACT assets; no arbitrary paths or native imports."""
import json
from pathlib import Path
import re

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes

TYPES={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8',
       '.css':'text/css; charset=utf-8','.woff2':'font/woff2','.ttf':'font/ttf',
       '.txt':'text/plain; charset=utf-8','.png':'image/png'}
ENTRY_PATHS={'/','/index.html','/contact/','/contact/index.html'}
MAX_FILE=5*1024**2
MAX_TOTAL=10*1024**2


class ContactAssetError(RuntimeError):
    """A build exists but cannot safely be served."""


def require(condition):
    if not condition:raise ContactAssetError('CONTACT assets need a verified rebuild.')


def pairs(rows):
    result={}
    for key,value in rows:
        require(key not in result);result[key]=value
    return result


def read_asset(root,path):
    """Return (bytes, MIME), or None for an absent build/unregistered route.

    A corrupt existing build fails closed, never silently displays the old app.
    The generated manifest is a file allowlist, not an externally supplied URL.
    """
    if path not in ENTRY_PATHS and not path.startswith('/contact/'):return None
    key='index.html' if path in ENTRY_PATHS else path[len('/contact/'):]
    root=Path(root)
    manifest_path=root/'static-manifest.json'
    if not manifest_path.exists() and not manifest_path.is_symlink():return None
    try:
        value=json.loads(read_bytes(manifest_path,256*1024),object_pairs_hook=pairs,
                         parse_constant=lambda _:require(False))
        require(type(value) is dict and set(value)=={'schema','total_bytes','assets'})
        require(value['schema']=='leaflab_contact_static_v1')
        require(type(value['assets']) is list and 1<=len(value['assets'])<=128)
        require(type(value['total_bytes']) is int and 0<value['total_bytes']<=MAX_TOTAL)
        entries={};total=0
        for row in value['assets']:
            require(type(row) is dict and set(row)=={'path','bytes','sha256','mime'})
            name=row['path'];size=row['bytes'];digest=row['sha256']
            require(type(name) is str and bool(re.fullmatch(r'[A-Za-z0-9_-]+(?:[./][A-Za-z0-9_-]+)*',name)))
            require(name not in entries and '..' not in name and name!='static-manifest.json')
            require(type(size) is int and 0<=size<=MAX_FILE)
            require(type(digest) is str and bool(re.fullmatch(r'[0-9a-f]{64}',digest)))
            require(Path(name).suffix in TYPES and row['mime']==TYPES[Path(name).suffix])
            total+=size;entries[name]=row
        require('index.html' in entries and total==value['total_bytes'])
        if key not in entries:return None
        row=entries[key]
        data=read_bytes(root/key,MAX_FILE,expected=row['sha256'])
        require(len(data)==row['bytes'])
        return data,row['mime']
    except (OSError,StorageError,ValueError,TypeError,KeyError,UnicodeError) as exc:
        raise ContactAssetError('CONTACT assets need a verified rebuild.') from exc
