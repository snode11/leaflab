"""Project only the pinned, already supplied handoff into small static text assets.

No model, dataset or experiment operation. Run from the repository after storage
admission. Text uses the existing authenticated static-serving allowlist.
"""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[3]
PACK = Path('/Users/virayatta/Downloads/LeafLab_Visuals_and_Spec_Package.zip')
PACK_SHA = '041e310709aa20563f7f7ce42adb92c442e7773f8f7fdc193f1e23c766dc239d'
INDEX = ROOT / 'outputs/evidence_walk/20261023/reference/spec/SOURCE_INDEX.json'
DEST = ROOT / 'apps/contact/src/walk/data'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    if sha(PACK.read_bytes()) != PACK_SHA:
        raise ValueError('Supplied handoff package differs from the admitted pin')
    index = json.loads(INDEX.read_text())
    DEST.mkdir(parents=True, exist_ok=True)
    reports = []
    examples = {}
    with zipfile.ZipFile(PACK) as archive:
        prefix = 'LeafLab_Visual_Design_Package/'
        for row in index['sources']:
            member = row['pack_member']
            report = member.startswith('SOURCE_RECORDS/') and Path(row['source_path']).suffix in ('.md', '.json')
            example = member in ('EVIDENCE/retained-qa-tomato-response.json', 'EVIDENCE/retained-qa-flowers-response.json')
            if not (report or example):
                continue
            data = archive.read(prefix + 'evidence/' + member)
            if len(data) != row['bytes'] or sha(data) != row['supplied_copy_sha256']:
                raise ValueError('Supplied copy pin mismatch: ' + member)
            if report:
                reports.append({**row, 'text': data.decode('utf-8')})
            else:
                raw = json.loads(data)
                value = raw.get('result', raw)
                task = value['task_id']
                name = 'retained-' + task + '.txt'
                (DEST / name).write_bytes(data)
                examples[task] = {
                    'id': 'handoff-' + task, 'path': row['source_path'],
                    'sha256': sha(data), 'bytes': len(data), 'task': task,
                    'requestId': value['request_id'], 'modelId': value['model']['id'],
                    'inputSha256': value['input']['sha256'],
                }
    body = json.dumps({'schema': 'leaflab_walk_sources_v1', 'reports': reports}, ensure_ascii=False, separators=(',', ':')).encode()
    (DEST / 'reports.txt').write_bytes(body)
    pins = {'schema': 'leaflab_walk_asset_pins_v1', 'package_sha256': PACK_SHA,
            'reports': {'bytes': len(body), 'sha256': sha(body), 'count': len(reports),
                        'paths': [r['source_path'] for r in reports]}, 'examples': examples}
    (DEST / 'pins.json').write_text(json.dumps(pins, indent=2) + '\n')
    print(json.dumps({'reports': pins['reports'], 'examples': examples, 'total_bytes': len(body) + sum(v['bytes'] for v in examples.values())}, indent=2))


if __name__ == '__main__':
    main()
