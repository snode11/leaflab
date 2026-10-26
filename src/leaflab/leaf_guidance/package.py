"""Bounded byte-only input packaging; never decodes images or loads checkpoints."""
import hashlib
import io
import json
import os
from pathlib import Path,PurePosixPath
import tarfile
from .contracts import require,canonical
from leaflab.storage.files import regular,identity


def verify_directory(root,manifest_sha256):
    from .inventory import unique
    from leaflab.storage.files import read_bytes,safe_path
    root=safe_path(Path(root).absolute())
    value=json.loads(read_bytes(root/'package-inventory.json',4*2**20,manifest_sha256),object_pairs_hook=unique)
    require(value['schema_version']==1,'package schema differs');total=0
    for name,expected in value['files'].items():
        rel=PurePosixPath(name)
        require(not rel.is_absolute() and '..' not in rel.parts and str(rel)==name,'unsafe package member')
        actual=file_pin(safe_path(root/name));require(actual==expected,'package member bytes differ: '+name)
        total+=actual['bytes']
    return dict(files=len(value['files']),raw_bytes=total,readback='every_file_size_and_sha256_pass')


def file_pin(path):
    before=regular(path);h=hashlib.sha256()
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        require(identity(before)==identity(os.fstat(stream.fileno())),'package source replaced')
        for block in iter(lambda:stream.read(2**20),b''):h.update(block)
        require(identity(before)==identity(os.fstat(stream.fileno()))==identity(regular(path)),'package source changed')
    return dict(bytes=before.st_size,sha256=h.hexdigest())


def archive(entries,output,*,max_bytes):
    output=Path(output);require(not output.exists(),'package output exists')
    inventory={}
    for name,entry in entries.items():
        relative=PurePosixPath(name)
        require(not relative.is_absolute() and '..' not in relative.parts and str(relative)==name and '\\' not in name,'unsafe package name')
        if 'raw' in entry:pin=dict(bytes=len(entry['raw']),sha256=hashlib.sha256(entry['raw']).hexdigest())
        else:
            pin=file_pin(Path(entry['source']));require(pin['sha256']==entry['sha256'],'package source hash differs')
        inventory[name]=pin
    total=sum(x['bytes'] for x in inventory.values());require(total<=max_bytes,'package byte cap exceeded')
    manifest=(canonical(dict(schema_version=1,files=inventory))+'\n').encode()
    require('package-inventory.json' not in entries,'reserved package path')
    with tarfile.open(output,'x') as tar:
        for name,entry in entries.items():
            info=tarfile.TarInfo(name);info.size=inventory[name]['bytes'];info.mode=0o600
            if 'raw' in entry:
                tar.addfile(info,io.BytesIO(entry['raw']))
            else:
                with os.fdopen(os.open(entry['source'],os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:tar.addfile(info,stream)
        info=tarfile.TarInfo('package-inventory.json');info.size=len(manifest);info.mode=0o600
        tar.addfile(info,io.BytesIO(manifest))
    seen=set()
    with tarfile.open(output,'r') as tar:
        for member in tar:
            require(member.isfile() and member.name not in seen,'unexpected archive member');seen.add(member.name)
            expected=dict(bytes=len(manifest),sha256=hashlib.sha256(manifest).hexdigest()) if member.name=='package-inventory.json' else inventory[member.name]
            h=hashlib.sha256();count=0
            with tar.extractfile(member) as stream:
                for block in iter(lambda:stream.read(2**20),b''):h.update(block);count+=len(block)
            require(count==member.size==expected['bytes'] and h.hexdigest()==expected['sha256'],'package readback failed')
    require(seen==set(inventory)|{'package-inventory.json'},'package members differ')
    return dict(files=len(inventory),raw_bytes=total,inventory_sha256=hashlib.sha256(manifest).hexdigest(),
        archive=file_pin(output),readback='every_member_size_and_sha256_pass')
