"""Fresh selected-only streamed archive: eighteen states, never old/base/data copies."""
import hashlib
import os
import tarfile

from experiments.leaf_refinement.assets import local_path,read_json
from .campaign import code_names,selected_names,read_artifacts,validate_completed,file_info


def export_campaign(root,destination):
    root=local_path(root);destination=local_path(destination)
    complete=read_json(root/'complete.json');names=selected_names(code_names())
    data,hashes,sizes=read_artifacts(root,names)
    validate_completed(data,hashes,sizes,complete)
    complete_sha,complete_size=file_info(root/'complete.json')
    hashes['complete.json']=complete_sha;sizes['complete.json']=complete_size
    names=sorted(names|{'complete.json'})
    # Tar reads the held regular fd; compare its streamed content and inode after use.
    with open(destination,'xb+') as output:
        with tarfile.open(fileobj=output,mode='w:gz',format=tarfile.USTAR_FORMAT) as archive:
            for name in names:
                path=local_path(root/name)
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
                with os.fdopen(fd,'rb') as source:
                    before=os.fstat(source.fileno())
                    if before.st_size!=sizes[name]:raise ValueError('archive member changed')
                    info=tarfile.TarInfo(name);info.size=sizes[name];info.mode=0o600
                    archive.addfile(info,source)
                    source.seek(0)
                    actual=hashlib.file_digest(source,'sha256').hexdigest()
                    after=os.fstat(source.fileno());named=path.stat(follow_symlinks=False)
                    identity=lambda x:(x.st_dev,x.st_ino,x.st_mode,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
                    if actual!=hashes[name] or identity(before)!=identity(after) or identity(before)!=identity(named):
                        raise ValueError('archive member changed during streaming')
        output.flush();os.fsync(output.fileno());output.seek(0)
        sha=hashlib.file_digest(output,'sha256').hexdigest()
    return dict(path=str(destination),sha256=sha,members=names)


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    from .campaign import publish
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','output','receipt'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args(argv)
    if local_path(args.receipt).exists():raise ValueError('fresh export receipt required')
    result=export_campaign(args.root,args.output);publish(args.receipt,result)
    print(json.dumps(result,sort_keys=True));return 0


if __name__=='__main__':raise SystemExit(main())
