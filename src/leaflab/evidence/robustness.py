"""Explicit single-transform stability checks; no model load during previews."""
import base64
import hashlib
import io
import math

from leaflab.inference import PredictionSession
from leaflab.inference.contracts import OutputError, bounded_bytes, canonical, validate_model

LIMITATIONS = [
    'Scores are uncalibrated closed-set outputs, not diagnostic probabilities.',
    'A changed or stable prediction measures this input perturbation, not accuracy.',
    'Crop, blur and brightness do not establish disease causality or symptom localization.',
    'Both views use the same selected model and original preprocessing; no model fallback or score fusion.',
]


def _number(value, low, high):
    return type(value) in (int,float) and low<=value<=high and math.isfinite(value)


def validate_transform(transform):
    """Return a detached closed JSON transform; never clip invalid parameters."""
    if type(transform) is not dict:
        raise ValueError('An exact transform object is required.')
    kind=transform.get('kind')
    if type(kind) is not str:
        raise ValueError('Select crop, blur or brightness.')
    if kind=='crop' and set(transform)=={'kind','box'}:
        box=transform['box']
        if (type(box) is list and len(box)==4
                and all(_number(x,0,1) for x in box)
                and box[0]<box[2] and box[1]<box[3]):
            return dict(kind=kind,box=[float(x) for x in box])
    elif kind=='blur' and set(transform)=={'kind','radius'}:
        if _number(transform['radius'],0,4):
            return dict(kind=kind,radius=float(transform['radius']))
    elif kind=='brightness' and set(transform)=={'kind','factor'}:
        if _number(transform['factor'],.5,1.5):
            return dict(kind=kind,factor=float(transform['factor']))
    raise ValueError('Invalid transform fields or bounds.')


def _decode_preview(data):
    from PIL import Image, ImageOps
    if not bounded_bytes(data):
        raise ValueError('Image must be nonempty bytes up to 8 MiB.')
    try:
        with Image.open(io.BytesIO(data)) as image:
            if (image.format not in ('JPEG','PNG','WEBP')
                    or image.width*image.height>20_000_000
                    or getattr(image,'n_frames',1)!=1):
                raise ValueError('Unsupported image.')
            image.load()
            return ImageOps.exif_transpose(image).convert('RGB')
    except Exception:
        raise ValueError('Use a single JPEG/PNG/WebP up to 20 megapixels.') from None


def _transform(image, transform):
    from PIL import Image, ImageEnhance, ImageFilter
    kind=transform['kind']
    if kind=='crop':
        left,top,right,bottom=transform['box']
        image=image.crop((math.floor(left*image.width),math.floor(top*image.height),
                          math.ceil(right*image.width),math.ceil(bottom*image.height)))
    elif kind=='blur':
        image=image.filter(ImageFilter.GaussianBlur(transform['radius']))
    else:
        image=ImageEnhance.Brightness(image).enhance(transform['factor'])
    # Do not retain EXIF, profiles or source metadata in the new model input.
    image=Image.frombytes('RGB',image.size,image.tobytes())
    stream=io.BytesIO()
    image.save(stream,format='PNG')
    data=stream.getvalue()
    if not bounded_bytes(data):
        raise ValueError('Lossless transformed image exceeds the model 8 MiB boundary.')
    return image,data


def _view(image, data, transform):
    return dict(kind='original' if transform is None else transform['kind'],
        transform=transform,width=image.width,height=image.height,
        pixel_sha256=hashlib.sha256(image.tobytes()).hexdigest(),
        encoded_sha256=hashlib.sha256(data).hexdigest())


def preview_transform(data, *, transform):
    """Stripped bounded JPEG thumbnail, with separate full-view/model-byte identity."""
    from PIL import Image
    transform=validate_transform(transform)
    selected,encoded=_transform(_decode_preview(data),transform)
    view=_view(selected,encoded,transform)
    thumbnail=selected.copy()
    thumbnail.thumbnail((512,512),Image.Resampling.LANCZOS)
    stream=io.BytesIO()
    thumbnail.save(stream,format='JPEG',quality=85)
    preview=stream.getvalue()
    if len(preview)>256*1024:
        raise ValueError('Preview exceeds 256 KiB.')
    return dict(mime='image/jpeg',image_base64=base64.b64encode(preview).decode('ascii'),
        view=view,preview=dict(width=thumbnail.width,height=thumbnail.height,
                              encoded_sha256=hashlib.sha256(preview).hexdigest()))


def analyze_pair(data, *, model, legacy_root, transform):
    """Two serial calls in one unchanged session, with an exact identity comparison."""
    validate_model(model)
    transform=validate_transform(transform)
    if not bounded_bytes(data):
        raise ValueError('Image must be nonempty bytes up to 8 MiB.')
    with PredictionSession(model,legacy_root=legacy_root) as session:
        decoder=session._scope.backends().decode_input
        original=decoder(model,data)
        selected,encoded=_transform(original,transform)
        # Reject backend-invalid transformed input before spending either prediction.
        decoder(model,encoded)
        before=session.predict(data).to_dict()
        after=session.predict(encoded).to_dict()
        changed=None
        if before['status']==after['status']=='success':
            if canonical(before['identity'])!=canonical(after['identity']):
                raise OutputError('Pair model identity differs; stability cannot be compared.')
            changed=before['predicted_label']!=after['predicted_label']
        return dict(schema_version=1,model=model,input_sha256=hashlib.sha256(data).hexdigest(),
            transform=transform,original=dict(view=_view(original,data,None),prediction=before),
            transformed=dict(view=_view(selected,encoded,transform),prediction=after),
            changed=changed,limitations=list(LIMITATIONS))
