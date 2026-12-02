import hashlib
import json


def fixture(tmp_path):
    from PIL import Image
    from experiments.leaf_reference.data import LABELS,SOURCES
    rows=[]
    for s,source in enumerate(SOURCES):
        for c,label in enumerate(LABELS):
            for group in range(4):
                identity=f'{source}-{label}-{group}';path=tmp_path/f'{identity}.png'
                Image.new('RGB',(72,80),(30+c*60,30+group*30,60+s)).save(path)
                rows.append(dict(image_id=identity,dataset_id=source,label_id=label,group_id=identity,
                                 image_path=path.name,image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                 split='train' if group<3 else 'validation',eligibility='leaf'))
    path=tmp_path/'source.json'
    path.write_text(json.dumps(dict(schema_version=1,workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',
                                   source_cohort_sha256='a'*64,synthetic=True,labels=list(LABELS),
                                   image_root=str(tmp_path),items=rows)))
    return path,rows
