import hashlib


def items():
    from experiments.leaf_reference.data import LABELS,SOURCES
    return [dict(image_id=f'{s}-{c}-{g}-{j}',dataset_id=s,label_id=c,
                 group_id=f'{s}-{c}-{g}',split='train' if g<3 else 'validation',
                 image_path=f'{s}-{c}-{g}-{j}.png',
                 image_sha256=hashlib.sha256(f'{s}-{c}-{g}-{j}'.encode()).hexdigest(),eligibility='leaf')
            for s in SOURCES for c in LABELS for g in range(4) for j in range(2)]


def cache(tmp_path):
    import torch
    from experiments.leaf_reference.challenger_features import save_feature_cache
    from experiments.leaf_reference.data import LABELS
    from experiments.leaf_reference.relative_train import _items_sha
    rows=items();generator=torch.Generator().manual_seed(9)
    payload=dict(schema_version=1,method_id='leaf_challenger_features_v1',synthetic=True,
                 labels=list(LABELS),image_size=224,feature_dim=576,encoder_sha256=None,
                 source_manifest_sha256='a'*64,source_items_sha256=_items_sha(rows),items=rows,
                 overview=torch.randn(len(rows),576,generator=generator),
                 regions=torch.randn(len(rows),9,576,generator=generator))
    path=tmp_path/'features.pt';save_feature_cache(payload,path)
    return path
