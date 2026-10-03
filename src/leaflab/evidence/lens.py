"""One explicitly requested view; independent illustrative source references.

No models load on import. B owns isolated serial workers and C owns collection
resolution and immutable attempt limits. Never pass browser filesystem paths.
"""
import hashlib
import importlib
import io
import json
import math
from pathlib import Path

from leaflab.inference import PredictionSession
from leaflab.inference.contracts import (LABELS, PredictionResult, bounded_bytes,
    canonical, validate_model)
from leaflab.models.legacy import LegacyScope

MANIFEST_SHA256 = '75e7e1dd7fd22aa0dcd4eaf0b82cc4c78691d6b11b173eeb4f7b5f5a945763ac'
SOURCE_SHA256 = '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f'
INDEX_SHA256 = '6cd65d7eaeabcc32feb1d2a12f8acc64ed4b4db3b4e1e983784758523fe8eea1'
LIMITATIONS = [
    'Uncalibrated closed-set model scores, not a diagnosis.',
    'A user crop changes the input; score changes do not establish cause or symptom localization.',
    'References are illustrative source-training examples, not independent validation or classifier inputs.',
    'Reference retrieval uses the separate original frozen DINO encoder, not the adapted DINO classifier.',
    'Reference selection is class-conditioned: up to two predicted-label and one per other label, distinct groups.',
]


def _identifier(value):
    if value is not None and (type(value) is not str or not value or len(value)>512):
        raise ValueError('Bounded server-derived query identity required.')


def _view(data, image, crop):
    """Crop only the model decoder's already EXIF-oriented RGB image."""
    box = [0, 0, 1, 1] if crop is None else crop
    if (type(box) not in (list,tuple) or len(box)!=4
            or any(type(x) not in (int,float) or not math.isfinite(x) for x in box)
            or not (0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1)):
        raise ValueError('Nonempty finite normalized left/top/right/bottom required.')
    bounds=[math.floor(box[0]*image.width),math.floor(box[1]*image.height),
            math.ceil(box[2]*image.width),math.ceil(box[3]*image.height)]
    selected=image if crop is None else image.crop(tuple(bounds))
    selected_data=data
    if crop is not None:
        from PIL import Image
        # Fresh pixels discard EXIF/metadata: the second decoder must not rotate again.
        selected=Image.frombytes('RGB',selected.size,selected.tobytes())
        stream=io.BytesIO();selected.save(stream,format='PNG');selected_data=stream.getvalue()
    if not bounded_bytes(selected_data):
        raise ValueError('Selected encoded view exceeds the unchanged8MiB model boundary.')
    return selected,selected_data,dict(kind='original' if crop is None else 'crop',
        box=list(box),pixel_box=bounds,width=selected.width,height=selected.height,
        pixel_sha256=hashlib.sha256(selected.tobytes()).hexdigest(),
        encoded_sha256=hashlib.sha256(selected_data).hexdigest())


def _unavailable(status='unavailable'):
    return dict(status=status,identity=None,cards=[],limitations=list(LIMITATIONS))


def analyze_image(data, *, model, legacy_root, crop=None, query_image_id=None,
                  query_group=None, include_references=True):
    """Predict exactly one original OR crop view; never choose/fuse attempts."""
    validate_model(model)
    if not bounded_bytes(data) or type(include_references) is not bool:
        raise ValueError('Bounded image bytes and explicit reference flag required.')
    _identifier(query_image_id);_identifier(query_group)
    with PredictionSession(model,legacy_root=legacy_root) as session:
        image=session._scope.backends().decode_input(model,data)
        selected,selected_data,view=_view(data,image,crop)
        if crop is not None:
            # Preserve each backend's own image boundary before loading a classifier.
            session._scope.backends().decode_input(model,selected_data)
        prediction=session.predict(selected_data).to_dict()
        references=_unavailable('reuse_original' if crop is not None else 'disabled')
        if include_references and crop is None and prediction['status']=='success':
            try:
                references=_reference_result(selected,legacy_root=legacy_root,
                    predicted_label=prediction['predicted_label'],input_sha256=hashlib.sha256(data).hexdigest(),
                    selected_sha256=view['encoded_sha256'],is_original=crop is None,
                    query_image_id=query_image_id,query_group=query_group)
                session._scope.check()
            except Exception:
                # A retrieval failure never destroys or replaces a valid prediction.
                references=_unavailable()
        return dict(schema_version=1,model=model,input_sha256=hashlib.sha256(data).hexdigest(),
                    view=view,prediction=prediction,references=references,limitations=list(LIMITATIONS))


def _reference_assets(root):
    """Only bounded admitted metadata; no weight/model/image load here."""
    module=importlib.import_module('experiments.leaf_interactive.references')
    root=Path(root)
    manifest=module._document(root/'outputs/leaf_interactive/incumbent_20260925/manifest.json',MANIFEST_SHA256)
    reference=manifest['reference']
    if (manifest.get('kind')!='accepted_incumbent_interactive_v1'
            or manifest.get('labels')!=list(LABELS)
            or reference.get('classifier_shared') is not False
            or reference['index']['sha256']!=INDEX_SHA256
            or manifest['source_manifest']['sha256']!=SOURCE_SHA256):
        raise ValueError('Pinned source reference identity required.')
    source_path=root/'outputs/leaf_refinement/prepared_20260924/inputs/source.json'
    index_path=root/'outputs/leaf_interactive/incumbent_20260925/references.json'
    source=module._document(source_path,SOURCE_SHA256)
    index=module._document(index_path,INDEX_SHA256)
    bank=module.load_reference_bank(source_path,index_path,source_sha256=SOURCE_SHA256,
        index_sha256=INDEX_SHA256,encoder_identity=reference['encoder_identity'],
        preprocess_identity=reference['preprocess_identity'])
    records={r['image_id']:r for r in source['items'] if r['split']=='train'}
    return dict(bank=bank,records=records,embeddings=index['embeddings'],reference=reference,
                image_root=root/'outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2')


def _cards(bank, records, features, predicted_label, *, input_sha256, selected_sha256,
           query_image_id, query_group):
    excluded={query_group}
    excluded.update(r['group_id'] for key,r in records.items()
        if key==query_image_id or r['image_sha256'] in (input_sha256,selected_sha256))
    # Original bank query excludes content and related groups before class ranking.
    group=records[query_image_id]['group_id'] if query_image_id in records else query_group
    cards=bank.query(features,predicted_label,query_group=group,query_sha256=input_sha256)
    safe=[]
    fields=('image_id','group_id','content_sha256','source','label','split','similarity','bank_sha256')
    for card in cards:
        if (card['image_id']==query_image_id or card['group_id'] in excluded
                or card['content_sha256'] in (input_sha256,selected_sha256)):
            continue
        if card['image_id'] not in records or card['split']!='train':
            raise ValueError('Foreign reference membership refused.')
        safe.append({key:card[key] for key in fields})
    return safe


def _reference_result(image, *, legacy_root, predicted_label, input_sha256,
                      selected_sha256, is_original, query_image_id, query_group):
    admitted=_reference_assets(legacy_root)
    matches=sorted(key for key,row in admitted['records'].items() if row['image_sha256']==input_sha256)
    if is_original and matches:
        features=admitted['embeddings'][matches[0]]
        feature_source='admitted_original_source_cache'
    else:
        assets=importlib.import_module('experiments.leaf_refinement.assets')
        references=importlib.import_module('experiments.leaf_interactive.references')
        incumbent=importlib.import_module('experiments.leaf_interactive.incumbent')
        admission=Path(legacy_root)/'outputs/leaf_refinement/assets/dinov2_vits14/admission.json'
        references._document(admission,admitted['reference']['admission']['sha256'])
        import torch
        previous=torch.get_num_threads()
        try:
            torch.set_num_threads(2)
            encoder,identity=assets.load_encoder(admission)
            if canonical(identity)!=canonical(admitted['reference']['encoder_identity']):
                raise ValueError('Original retrieval encoder differs from bank.')
            features=incumbent.DinoReferences(encoder,identity).reference_features(image)
        finally:
            torch.set_num_threads(previous)
        feature_source='original_frozen_dino_query'
    cards=_cards(admitted['bank'],admitted['records'],features,predicted_label,
        input_sha256=input_sha256,selected_sha256=selected_sha256,
        query_image_id=query_image_id,query_group=query_group)
    return dict(status='available',identity=dict(manifest_sha256=MANIFEST_SHA256,
        bank=admitted['bank'].identity,bank_sha256=admitted['bank'].digest,
        query_feature_source=feature_source,classifier_shared=False),
        cards=cards,limitations=list(LIMITATIONS))


def references_for_image(data, prediction, *, legacy_root, query_image_id=None, query_group=None):
    """Explicit original-view retrieval from a retained prediction; no classifier rerun."""
    if not bounded_bytes(data) or type(prediction) is not dict:
        raise ValueError('Bounded original and retained prediction required.')
    checked=PredictionResult(prediction.get('model'),prediction.get('image_sha256'),prediction.get('status'),
        tuple(prediction['probabilities']) if type(prediction.get('probabilities')) is list else None,
        prediction.get('predicted_label'),canonical(prediction.get('identity')),
        prediction.get('error'))
    if (checked.to_dict()!=prediction or checked.status!='success'
            or checked.image_sha256!=hashlib.sha256(data).hexdigest()):
        raise ValueError('Retained successful original prediction must match input.')
    _identifier(query_image_id);_identifier(query_group)
    with PredictionSession(checked.model,legacy_root=legacy_root) as session:
        image=session._scope.backends().decode_input(checked.model,data)
        try:
            result=_reference_result(image,legacy_root=legacy_root,predicted_label=checked.predicted_label,
                input_sha256=checked.image_sha256,selected_sha256=checked.image_sha256,is_original=True,
                query_image_id=query_image_id,query_group=query_group)
            session._scope.check()
            return result
        except Exception:
            return _unavailable()


def _read_reference(row, root):
    assets=importlib.import_module('experiments.leaf_refinement.assets')
    paths=importlib.import_module('experiments.leaf_reference.data')
    return assets.read_bytes(paths.safe_image_path(row,root),maximum=8*2**20)


def resolve_reference(image_id, *, legacy_root):
    """Opaque exact source membership only; authenticated originals, no ML or copy."""
    _identifier(image_id)
    with LegacyScope(legacy_root) as scope:
        admitted=_reference_assets(legacy_root)
        if image_id not in admitted['records']:
            raise ValueError('Unknown admitted source-training reference.')
        row=admitted['records'][image_id]
        data=_read_reference(row,admitted['image_root'])
        if hashlib.sha256(data).hexdigest()!=row['image_sha256']:
            raise ValueError('Reference image identity changed.')
        scope.check()
        return data
