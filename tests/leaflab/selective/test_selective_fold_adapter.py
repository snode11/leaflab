from copy import deepcopy
import json
import pytest
from tests.leaflab._support.selective_validation_generated import panel_and_scores
from leaflab.inference.contracts import LABELS
from leaflab.selective.fold_adapter import FoldAdapter


def binding_and_record():
    panel,_=panel_and_scores()
    row=panel.rows[-1]
    meta=dict(fold=row.fold,labels=list(LABELS),arm='cross_source',synthetic=False,
        model_seed=20260926+row.fold,config={'image_size':224},code_sha256s={'original':'a'*64},
        checkpoint_sha256='b'*64,fit_image_ids=['fit'],held_image_ids=['held'])
    binding=dict(metadata=meta,checkpoint_path='generated:selected.pt')
    return binding,dict(item=json.loads(row.original_item_json),path='generated:path',scope='U')


def test_exact_original_boundary_and_u_annotation_not_truth():
    binding,record=binding_and_record(); calls=[]
    def loader(path,*,device):
        calls.append((path,device)); return object(),deepcopy(binding['metadata'])
    def predict(model,records,metadata,device,deadline):
        assert records==[record] and metadata==binding['metadata'] and device=='cpu'
        item=records[0]['item']
        return [dict(item,labels=list(LABELS),arm='cross_source',synthetic=False,fold=metadata['fold'],
                     probabilities=[.8,.1,.1],predicted_label='early_blight')],.01
    with FoldAdapter(binding,loader=loader,predictor=predict) as adapter:
        result=adapter.predict(record,deadline=100)
    assert calls==[('generated:selected.pt','cpu')]
    assert result['reference_label'] is None
    assert result['original_annotation']==record['item']['label_id']


@pytest.mark.parametrize('field,value',[('fold',None),('arm','finetune'),('labels',list(reversed(LABELS))),
                                       ('synthetic',True),('checkpoint_sha256','c'*64)])
def test_loaded_identity_mismatch_refuses(field,value):
    binding,record=binding_and_record()
    def loader(path,*,device):
        return object(),dict(binding['metadata'],**{field:value})
    with pytest.raises(ValueError):
        with FoldAdapter(binding,loader=loader,predictor=lambda *a:None):
            pass


def test_default_adapter_cannot_import_model():
    binding,_=binding_and_record()
    with pytest.raises(ValueError,match='native_execution_unavailable'):
        with FoldAdapter(binding):
            pass
