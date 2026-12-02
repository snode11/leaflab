import hashlib
import json


def source_fixture(root):
    from PIL import Image
    from experiments.leaf_reference.data import LABELS, SOURCES
    root.mkdir()
    rows = []
    for source in SOURCES:
        for label in LABELS:
            for group in range(4):
                identity = f'{source}-{label}-{group}'
                image = root / f'{identity}.png'
                Image.new('RGB', (72, 80), (len(rows)*9, 60, 100)).save(image)
                rows.append(dict(image_id=identity, dataset_id=source, label_id=label,
                    group_id=identity, split='train' if group < 3 else 'validation',
                    eligibility='leaf', image_path=image.name,
                    image_sha256=hashlib.sha256(image.read_bytes()).hexdigest()))
    path = root / 'source.json'
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True,
        workflow='automatic_leaf_whole_image_v1', input_kind='whole_image',
        image_root=str(root), labels=list(LABELS), source_cohort_sha256='a'*64, items=rows)))
    return path
