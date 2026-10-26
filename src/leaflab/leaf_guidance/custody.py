"""Verify a copied result archive without loading images, models or native code.

Retain the complete archive; expand only small training reports/bundles for the
saved development demo. No transfer, provider action or implicit retry.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

from .contracts import canonical, require
from .inventory import unique
from .package import file_pin
from leaflab.storage.files import safe_path, read_bytes


def preserve(archive, receipt, output, *, max_bytes=1024**3):
    archive=safe_path(Path(archive).absolute());output=safe_path(Path(output).absolute())
    require(not output.exists(),'custody destination already exists')
    require(type(max_bytes) is int and 0<max_bytes<=1024**3,'bounded custody required')
    before=file_pin(archive)
    require(before==receipt['archive'],'copied archive differs')
    require(0<=receipt['raw_bytes']<=max_bytes,'custody byte cap exceeded')
    exports={};seen=set();total=0
    with tarfile.open(archive,'r:') as tar:
        members=tar.getmembers()
        require(len(members)==receipt['files']+1<=10001,'archive count differs')
        for member in members:
            name=member.name;rel=PurePosixPath(name)
            require(member.isfile() and name not in seen and not rel.is_absolute()
                and '..' not in rel.parts and str(rel)==name and '\\' not in name,
                'unsafe, duplicate or nonregular archive member')
            seen.add(name)
        manifests=[m for m in members if m.name=='package-inventory.json']
        require(len(manifests)==1 and manifests[0].size<=4*2**20,'bounded inventory required')
        with tar.extractfile(manifests[0]) as stream:raw=stream.read()
        require(hashlib.sha256(raw).hexdigest()==receipt['inventory_sha256'],'inventory hash differs')
        manifest=json.loads(raw,object_pairs_hook=unique)
        require(manifest['schema_version']==1 and seen==set(manifest['files'])|{'package-inventory.json'},
                'archive inventory members differ')
        for member in members:
            if member.name=='package-inventory.json':continue
            expected=manifest['files'][member.name]
            require(0<=member.size==expected['bytes']<=max_bytes,'member byte count differs')
            total+=member.size;require(total<=max_bytes,'custody byte cap exceeded')
            select=member.name.startswith('training/') and member.name.endswith(('.json','.html'))
            if select:require(member.size<=32*2**20,'demo artifact too large')
            h=hashlib.sha256();count=0;pieces=[]
            with tar.extractfile(member) as stream:
                for block in iter(lambda:stream.read(2**20),b''):
                    h.update(block);count+=len(block)
                    if select:pieces.append(block)
            require(count==member.size and h.hexdigest()==expected['sha256'],'archive member bytes differ')
            if select:exports[member.name]=b''.join(pieces)
        require(total==receipt['raw_bytes'],'archive total differs')
    require(file_pin(archive)==before,'archive changed during verification')
    require(sum(map(len,exports.values()))<=64*2**20,'expanded demo byte cap exceeded')
    output.mkdir(parents=True,exist_ok=False)
    for name,data in exports.items():
        path=safe_path(output/name);path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(data)
        require(file_pin(path)==manifest['files'][name],'expanded artifact readback differs')
    result=dict(files=receipt['files'],raw_bytes=total,archive=before,
        inventory_sha256=receipt['inventory_sha256'],archive_path=str(archive),
        exported_files=len(exports),exported_raw_bytes=sum(map(len,exports.values())),
        readback='every_member_size_and_sha256_pass',
        host_independence_verified_by_cli=False,
        scope='destination byte readback and small report export; operator establishes off-instance location; no model/image execution')
    with (output/'mac-readback.json').open('x') as stream:stream.write(canonical(result)+'\n')
    return result


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('archive','receipt','output'):parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--receipt-sha256',required=True)
    args=parser.parse_args()
    receipt=json.loads(read_bytes(args.receipt.absolute(),2**20,args.receipt_sha256),object_pairs_hook=unique)
    print(json.dumps(preserve(args.archive,receipt,args.output)))
