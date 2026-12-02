import hashlib
import json

from PIL import Image

LABELS = ('early_blight', 'late_blight', 'leaf_mold')


def fixture(root):
    rows = []
    for split in ('train', 'validation'):
        for source in ('plantvillage', 'plantseg'):
            for label in LABELS:
                key = f'{source}-{split}-{label}'
                path = root / f'{key}.png'
                Image.new('RGB', (72, 80), (20 + len(rows)*12, 60, 100)).save(path)
                rows.append(dict(image_id=key, group_id=key, dataset_id=source, split=split,
                    label_id=label, eligibility='leaf', image_path=path.name,
                    image_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    path = root / 'source.json'
    path.write_text(json.dumps(dict(schema_version=1, synthetic=True, workflow='automatic_leaf_whole_image_v1',
        input_kind='whole_image', image_root=str(root), labels=list(LABELS), source_cohort_sha256='a'*64, items=rows)))
    return path


def config():
    return dict(encoder_weights=None, epochs=1, policy_epochs=1, batch_size=6, image_size=64,
                threads=1, synthetic=True)
