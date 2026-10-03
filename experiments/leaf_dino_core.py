"""Pinned plain-DINO CPU interface. No application defaults or training changes."""
import copy

from experiments.leaf_dino_followup.train import load_adapted
from experiments.leaf_refinement.assets import digest
from experiments.leaf_refinement.runtime import decode_image,preprocess,PREPROCESS_IDENTITY

CHECKPOINT_SHA256='316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6'
SOURCE_AUTHORITY_SHA256='0572af11adee592c011a14716f669f02fd5ca0a990197b567bb8b7a484de2976'
FIT_IDS_SHA256='37f087c73bf7370d8e13c05c3e8ac9c25c75478835140d6e2b96d9c0c3e390a5'
LABELS=('early_blight','late_blight','leaf_mold')


class PlainDinoCore:
    def __init__(self,admission_path,fit_dir,*,expected_checkpoint_sha256):
        if expected_checkpoint_sha256!=CHECKPOINT_SHA256:
            raise ValueError('exact primary final-B checkpoint pin required')
        # The original loader authenticates bytes, complete state and relocation.
        model,receipt=load_adapted(admission_path,fit_dir)
        expected=dict(schema_version=1,stage='final',job_id='final-20260926-B',arm='B',
            base_seed=20260926,actual_seed=20260926,fold=None,held_image_ids=[],
            labels=list(LABELS),authority_sha256=SOURCE_AUTHORITY_SHA256,
            preprocess_identity=PREPROCESS_IDENTITY,complete=True,engineering=False)
        if (any(receipt.get(k)!=v for k,v in expected.items())
                or any(type(receipt.get(k)) is not int for k in ('schema_version','base_seed','actual_seed'))
                or receipt.get('outputs',{}).get('adapted.pt')!=CHECKPOINT_SHA256):
            raise ValueError('primary final B/source/label/preprocessing identity mismatch')
        ids=receipt.get('fit_image_ids')
        if (type(ids) is not list or len(ids)!=580 or any(type(k) is not str for k in ids)
                or ids!=sorted(set(ids)) or digest(ids)!=FIT_IDS_SHA256):
            raise ValueError('exact ordered 580 source-fitting identities required')
        import torch
        parameters=list(model.parameters())
        if (not parameters or any(p.device.type!='cpu' or p.dtype!=torch.float32 for p in parameters)
                or not all(torch.isfinite(p).all() for p in parameters)):
            raise ValueError('finite CPU FP32 model required')
        self._model=model.eval()
        self._identity=dict(checkpoint_sha256=CHECKPOINT_SHA256,fit_receipt_sha256=digest(receipt),
            source_authority_sha256=SOURCE_AUTHORITY_SHA256,preprocess_identity=copy.deepcopy(PREPROCESS_IDENTITY),
            job_id='final-20260926-B',device='cpu',dtype='float32',scope='uncalibrated_closed_set')

    def predict_bytes(self,encoded_image):
        image=decode_image(encoded_image)
        import torch
        with torch.inference_mode():
            logits=self._model(preprocess(image))
            if tuple(logits.shape)!=(1,3) or not torch.isfinite(logits).all():
                raise ValueError('finite three-class model output required')
            probabilities=logits.softmax(-1)[0].tolist()
        return dict(schema_version=1,labels=list(LABELS),probabilities=probabilities,
            predicted_label=LABELS[max(range(3),key=probabilities.__getitem__)],
            **copy.deepcopy(self._identity))
