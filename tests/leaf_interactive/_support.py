import base64
import io


class FakePredictor:
    """Generated boundary only; not a trained model or performance evidence."""
    def __init__(self, engineering_only=False):
        self.calls = []
        self.engineering_only = engineering_only

    def describe(self):
        return dict(schema_version=1, model_identity=dict(schema_version=1,
                    encoder={'sha256': 'a' * 64}, head={'status': 'trained', 'arm': 'P'},
                    labels=['early_blight', 'late_blight', 'leaf_mold']),
                    preprocess_identity={'schema_version': 1, 'recipe': 'leaf_dino280_v1', 'image_size': 280},
                    labels=['early_blight', 'late_blight', 'leaf_mold'],
                    device='cpu', dtype='float32', engineering_only=self.engineering_only)

    def predict(self, image, *, mode='automatic', focus_box=None):
        self.calls.append((image.size, mode, focus_box))
        scores = [0.7, 0.2, 0.1] if mode == 'automatic' else [0.1, 0.8, 0.1]
        return dict(self.describe(), scores=scores, predicted_label=('early_blight' if mode == 'automatic' else 'late_blight'),
                    mode=mode, timing_ms=1.0)

    def reference_features(self, image):
        return [1.0] + [0.0] * 767


def encoded(image, format='PNG'):
    output = io.BytesIO()
    image.save(output, format=format)
    return base64.b64encode(output.getvalue()).decode('ascii')


def metadata():
    return dict(method_id='leaf_cross_source_fit_v1', synthetic=False, arm='cross_source', fold=None,
                labels=['early_blight', 'late_blight', 'leaf_mold'],
                config={'seed': 20260926, 'image_size': 224},
                checkpoint_sha256='cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad',
                source_manifest_sha256='100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f')


def model():
    import torch
    class Generated(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.weight = torch.nn.Parameter(torch.zeros(1))
        def forward(self, views):
            preview = views[:, 0].mean((2, 3))
            detail = views[:, 1:].mean((1, 3, 4))
            return {'preview_logits': preview, 'detail_logits': detail,
                    'fusion_probs': (preview.softmax(-1) + detail.softmax(-1)) * .5}
    return Generated()


class Retrieval:
    identity = {'encoder': 'separate-generated-dino', 'recipe': 'normalized-cls-and-mean-patch-v1'}
    def reference_features(self, image):
        return [1.] + [0.] * 767


def fixtures():
    rows = []
    for label in ('early_blight', 'late_blight', 'leaf_mold'):
        for index in range(4):
            rows.append(dict(image_id=f'{label}-{index}', group_id=f'{label}-{index}',
                             label=label, source='plantvillage', split='train',
                             content_sha256=f'{len(rows):064x}'))
    vectors = {row['image_id']: [1.0] + [0.0] * 767 for row in rows}
    return rows, vectors
