"""Verify an extracted LeafLab packet or its ZIP without loading scientific models."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

NAME='LeafLab_Final_Demo_Expert_Pack_2026-10-28'


def strict(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    def refuse(value):raise ValueError('Nonfinite JSON')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=refuse)


def verify(archive=None,decode_images=False):
    root=Path(__file__).resolve().parent;z=zipfile.ZipFile(archive) if archive else None
    def read(name):
        p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and '\\' not in name
        if z:return z.read(NAME+'/'+name)
        target=root/name;assert not target.is_symlink() and target.resolve().is_relative_to(root.resolve())
        return target.read_bytes()
    manifest=strict(read('MANIFEST.json'));names={r['path'] for r in manifest['files']}
    assert len(names)==len(manifest['files'])
    if z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==len(names)+1
        for info in z.infolist():
            assert not stat.S_ISLNK(info.external_attr>>16) and not info.flag_bits&1
            assert info.filename.startswith(NAME+'/')
        assert set(z.namelist())=={NAME+'/'+n for n in names|{'MANIFEST.json'}}
    total=json_count=image_count=0
    for row in manifest['files']:
        body=read(row['path']);total+=len(body)
        assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256'],row['path']
        if row['path'].endswith('.json'):strict(body);json_count+=1
        if decode_images and row['path'].lower().endswith(('.png','.jpg','.jpeg','.webp')):
            from PIL import Image
            import io
            with Image.open(io.BytesIO(body)) as image:image.load()
            image_count+=1
    assert total==manifest['payload_bytes']
    mapping=strict(read('preview/MAP.json'))
    for version in mapping['builds'].values():
        assert 'index.html' in version
        for row in version.values():assert row['file'] in names
    for row in mapping['api'].values():assert row['file'] in names
    for row in strict(read('assets/photo-index.json')):
        body=read(row['file']);assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256']
    plan=strict(read('presentation/SLIDE_PLAN.json'))
    assert plan['target_seconds']==1380 and plan['demo_seconds']==300 and plan['handover_seconds']==60
    assert sum(s['narrative_seconds'] for s in plan['slides'] if s['kind']=='main')==1020
    assert sum(s['narrative_word_cap'] for s in plan['slides'] if s['kind']=='main')==1870
    report=dict(passed=True,payload_files=len(names),payload_bytes=total,strict_json_files=json_count,
        decoded_images=image_count if decode_images else 'not requested',timing_checked=True)
    if z:z.close()
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--archive',type=Path)
    parser.add_argument('--decode-images',action='store_true',help='Optional Pillow image decoding check')
    args=parser.parse_args();print(json.dumps(verify(args.archive,args.decode_images),indent=2))
