"""Thin original Compact fold boundary. No final app model or recipe copy."""
import json

from leaflab.inference.contracts import LABELS, canonical
from .contracts import probabilities
from .validation_inputs import require


class FoldAdapter:
    def __init__(self, binding, *, loader=None, predictor=None):
        self.binding_json = canonical(binding)
        require((loader is None) == (predictor is None),'paired_injected_boundary')
        self.loader, self.predictor = loader, predictor
        self.model = self.metadata = None
        self.device = 'cpu'
        self.used = False

    def __enter__(self):
        require(not self.used,'fresh_fold_session_required')
        self.used = True
        binding = json.loads(self.binding_json)
        if self.loader is None:
            from .validation_runner import native_release
            native_release()
            from experiments.leaf_reference.cross_source_train import load_cross_source, _predict, _device
            self.loader, self.predictor = load_cross_source, _predict
            self.device = _device('cpu')
        try:
            model, metadata = self.loader(binding['checkpoint_path'],device='cpu')
            require(canonical(metadata)==canonical(binding['metadata']),'fold_identity_changed')
            require(type(metadata['fold']) is int and metadata['fold'] in range(3)
                and metadata['labels']==list(LABELS) and metadata['arm']=='cross_source'
                and metadata['synthetic'] is False and metadata['model_seed']==20260926+metadata['fold']
                and metadata['config']['image_size']==224 and metadata['code_sha256s']
                and not set(metadata['fit_image_ids']) & set(metadata['held_image_ids']),
                'original_fold_required')
            self.model, self.metadata = model, metadata
            return self
        except BaseException:
            self.close()
            raise

    def predict(self, record, *, deadline):
        require(self.model is not None,'active_fold_required')
        require(record['scope'] in ('S','U','unknown'))
        result, elapsed = self.predictor(self.model,[record],self.metadata,self.device,deadline)
        require(type(result) is list and len(result)==1,'one_original_prediction_required')
        value=result[0]; item=record['item']
        for key in ('image_id','dataset_id','group_id','image_sha256','label_id','split'):
            require(value[key]==item[key],'original_record_changed')
        require(value['labels']==list(LABELS) and value['fold']==self.metadata['fold']
                and value['arm']=='cross_source' and value['synthetic'] is False)
        p=probabilities(value['probabilities'])
        require(value['predicted_label']==LABELS[max(range(3),key=p.__getitem__)])
        return dict(probabilities=list(p),predicted_label=value['predicted_label'],
            original_annotation=item['label_id'],reference_label=item['label_id'] if record['scope']=='S' else None,
            elapsed_seconds=elapsed,identity=json.loads(self.binding_json)['metadata'])

    def close(self):
        self.model = self.metadata = None

    def __exit__(self,*args):
        self.close()
