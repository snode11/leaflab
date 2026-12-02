import hashlib

import torch


def authority():
    rows = []
    for source in ('plantvillage', 'plantseg'):
        for label in ('early_blight', 'late_blight', 'leaf_mold'):
            for fold in range(3):
                for member in range(2):
                    uid = f'{source}:{label}:{fold}:{member}'
                    rows.append(dict(image_id=uid, dataset_id=source, label_id=label,
                        group_id=uid, image_sha256=hashlib.sha256(uid.encode()).hexdigest(),
                        split='train', fold=fold))
    return rows


class GeneratedCache:
    def __init__(self):
        from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
        self.identity = dict(schema_version=1, encoder_identity={'weights_sha256':'a'*64},
                             preprocess_identity=PREPROCESS_IDENTITY)
        self.seen = []

    def get(self, record):
        self.seen.append(record['image_id'])
        cls = torch.arange(384, dtype=torch.float32) + int(record['image_sha256'][:3],16)/100
        return cls, cls.expand(400,-1).clone()
