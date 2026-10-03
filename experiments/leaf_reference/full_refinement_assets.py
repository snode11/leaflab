"""Explicit public, pinned Qwen8B acquisition; offline verification is the default."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import time

from .investigator_rental import digest, exclusive, write_json

MODEL_ID = 'Qwen/Qwen3-VL-8B-Instruct'
REVISION = '0c351dd01ed87e9c1b53cbc748cba10e6187ff3b'
REQUIRED_FILES = (
    'config.json', 'generation_config.json', 'preprocessor_config.json',
    'tokenizer_config.json', 'tokenizer.json', 'vocab.json', 'merges.txt',
    'chat_template.json', 'video_preprocessor_config.json', 'README.md',
    'model.safetensors.index.json',
    *(f'model-{i:05d}-of-00004.safetensors' for i in range(1, 5)),
)
CONFIG_RECEIPT = '.cache/huggingface/download/config.json.metadata'


def load_pins(path):
    value = json.loads(Path(path).read_text())
    if (set(value) != {'schema_version','model_id','revision','files'}
            or value['schema_version'] != 1 or value['model_id'] != MODEL_ID
            or value['revision'] != REVISION or type(value['files']) is not dict
            or set(value['files']) != set(REQUIRED_FILES)):
        raise ValueError('exact Qwen8B model/revision/file pins required')
    for record in value['files'].values():
        if (type(record) is not dict or set(record) != {'bytes','sha256'}
                or type(record['bytes']) is not int or record['bytes'] <= 0
                or type(record['sha256']) is not str
                or re.fullmatch('[0-9a-f]{64}', record['sha256']) is None):
            raise ValueError('invalid Qwen8B file identity')
    return value


def _root(snapshot):
    path = Path(snapshot).absolute()
    if path.resolve() != path or path.name != REVISION:
        raise ValueError('real pinned snapshot directory required, without links')
    return path


def _stats(snapshot, pins):
    stats = {}
    for name in (*pins['files'], CONFIG_RECEIPT):
        path = snapshot/name
        if path.resolve() != path or not path.is_file():
            raise ValueError('missing or linked asset: '+name)
        value = path.stat()
        if name in pins['files'] and value.st_size != pins['files'][name]['bytes']:
            raise ValueError('asset integrity size differs: '+name)
        stats[name] = dict(bytes=value.st_size, mtime_ns=value.st_mtime_ns,
                           ctime_ns=value.st_ctime_ns, inode=value.st_ino)
    return stats


def _config(snapshot):
    raw = (snapshot/'config.json').read_bytes()
    lines = (snapshot/CONFIG_RECEIPT).read_text().splitlines()
    blob = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    try:
        doc = json.loads(raw)
        if (len(lines) != 3 or lines[0] != REVISION or lines[1] != blob
                or not math.isfinite(float(lines[2]))
                or doc['model_type'] != 'qwen3_vl'
                or doc['text_config']['hidden_size'] != 4096
                or doc['text_config']['num_hidden_layers'] != 36):
            raise ValueError('identity')
    except (ValueError, KeyError, TypeError, IndexError):
        raise ValueError('Qwen8B config/retained receipt identity differs') from None


def _verify(snapshot, pins_path):
    pins = load_pins(pins_path)
    stats = _stats(snapshot, pins)
    _config(snapshot)
    identity = dict(snapshot=str(snapshot), pins_sha256=digest(pins_path), stats=stats)
    receipt_path = snapshot.parent/('.'+REVISION+'.verified.json')
    if receipt_path.exists():
        old = json.loads(receipt_path.read_text())
        if (old.get('verified') is True and old.get('identity') == identity
                and old.get('files') == pins['files']):
            return old
    for name, expected in pins['files'].items():
        if digest(snapshot/name) != expected['sha256']:
            raise ValueError('asset integrity hash differs: '+name)
    if _stats(snapshot, pins) != stats:
        raise ValueError('assets changed during verification')
    receipt = dict(schema_version=1, verified=True, identity=identity,
                   model_id=MODEL_ID, revision=REVISION, files=pins['files'],
                   verified_at=time.time(), receipt_path=str(receipt_path))
    write_json(receipt_path, receipt)
    return receipt


def verify_snapshot(snapshot, pins_path):
    """Hash once; reuse only an exact pinned, path-and-stat-bound local receipt."""
    snapshot = _root(snapshot)
    with exclusive(snapshot.parent/('.'+REVISION+'.assets.lock')):
        return _verify(snapshot, pins_path)


def fetch_snapshot(snapshot, pins_path):
    """Network access occurs only in this explicitly requested function/CLI."""
    snapshot = _root(snapshot)
    pins = load_pins(pins_path)
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    required = sum(r['bytes'] for r in pins['files'].values()) + 15*2**30
    if shutil.disk_usage(snapshot.parent).free < required:
        raise ValueError('insufficient free space for snapshot plus 15 GiB headroom')
    with exclusive(snapshot.parent/('.'+REVISION+'.assets.lock')):
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=MODEL_ID, revision=REVISION,
                          local_dir=str(snapshot), allow_patterns=list(pins['files']),
                          token=False)
        return _verify(snapshot, pins_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('verify','fetch'))
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--pins', required=True)
    args = parser.parse_args()
    action = fetch_snapshot if args.operation == 'fetch' else verify_snapshot
    print(json.dumps(action(args.snapshot, args.pins), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
