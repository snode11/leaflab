"""Static, self-contained panels from supplied real decoder arrays; no model calls."""
import base64
import html
import io
import math
import os
from pathlib import Path
import tempfile

from .blindfold_evaluate import LABELS, METHOD_ID, validate_errors


def write_reveal(path, rgb, masked_tiles, targets, predicted_centres, row, *, trained):
    """Accept unbatched CPU numpy arrays in B's raw RGB [0,1] public geometry.

    Caller supplies model.predict_patches output; never synthesize missing patches.
    This verifies numerical faithfulness, not the truth of caller provenance.
    """
    import numpy as np
    from PIL import Image
    shapes = ((3,224,224),(16,3,56,56),(16,3,16,16),(16,3,3,16,16))
    arrays = (rgb,masked_tiles,targets,predicted_centres)
    for array, shape in zip(arrays,shapes):
        if (not isinstance(array,np.ndarray) or array.shape != shape
                or not np.issubdtype(array.dtype,np.floating) or not np.isfinite(array).all()
                or np.any(array < 0) or np.any(array > 1)):
            raise ValueError('bounded finite raw RGB array with exact shape required')
    if (type(trained) is not bool or type(row.get('synthetic')) is not bool
            or row.get('method_id') != METHOD_ID or row.get('condition') not in
            ('blindfold_reconstruction','blindfold_discriminative','blindfold_combined')
            or row.get('status') != 'valid'):
        raise ValueError('valid reconstruction row and explicit provenance required')
    tiles = rgb.reshape(3,4,56,4,56).transpose(1,3,0,2,4).reshape(16,3,56,56)
    expected_mask = tiles.copy(); expected_mask[:,:,14:42,14:42] = .5
    if not np.array_equal(masked_tiles, expected_mask):
        raise ValueError('masked display must equal actual blindfold input')
    centres = tiles[:,:,14:42,14:42]
    # PyTorch area interpolation uses adaptive average bins for 28 -> 16.
    expected_targets = np.empty((16,3,16,16),dtype=np.float64)
    for y in range(16):
        for x in range(16):
            expected_targets[:,:,y,x] = centres[:,:,math.floor(y*28/16):math.ceil((y+1)*28/16),
                math.floor(x*28/16):math.ceil((x+1)*28/16)].mean(axis=(2,3))
    if not np.allclose(targets,expected_targets,atol=1e-6,rtol=1e-5):
        raise ValueError('targets disagree with actual hidden centres')
    errors = np.abs(predicted_centres-targets[:,None]).mean(axis=(2,3,4))
    saved_errors = validate_errors(row)
    validate_errors(row,'context_')
    if not np.allclose(errors,row['tile_errors'],atol=1e-6,rtol=1e-5):
        raise ValueError('displayed predictions disagree with recorded errors')
    choice = int(np.argmin(saved_errors))
    scores = np.exp(-(np.array(saved_errors)-min(saved_errors))/.05); scores /= scores.sum()
    if row.get('predicted_label') != LABELS[choice] or not np.allclose(scores,row.get('probabilities'),atol=1e-6,rtol=1e-5):
        raise ValueError('displayed decision must derive from errors')

    def picture(array):
        pixels = np.rint(array.transpose(1,2,0)*255).astype('uint8')
        stream = io.BytesIO()
        Image.fromarray(pixels).save(stream,format='PNG')
        encoded = base64.b64encode(stream.getvalue()).decode('ascii')
        return '<img width="112" src="data:image/png;base64,'+encoded+'">'

    provenance = ('SYNTHETIC' if row['synthetic'] else 'REAL INPUT') + (' / TRAINED' if trained else ' / UNTRAINED')
    parts = ['<!doctype html><meta charset="utf-8"><title>Blindfold evidence</title>',
             '<h1>'+provenance+'</h1>', '<p>Image: '+html.escape(str(row.get('image_id')))+
             '; condition: '+html.escape(row['condition'])+'</p>',
             '<p>Hypothesis reconstructions are not realistic alternative diseases or cured tissue.</p>',
             '<p>RGB display is quantized to 8-bit; errors use original floating-point arrays. '+
             'Provenance is supplied by the caller, not independently attested.</p>', picture(rgb),
             '<p>Class errors: '+html.escape(str(saved_errors))+'; decision: '+LABELS[choice]+'</p>',
             '<table><tr><th>Tile</th><th>Original</th><th>Masked input</th><th>Actual centre</th>'+''.join('<th>'+x+'</th>' for x in LABELS)+'</tr>']
    for t in range(16):
        cells = [picture(tiles[t]),picture(masked_tiles[t]),picture(targets[t])]
        cells += [picture(predicted_centres[t,c])+'<br>MAE '+format(float(errors[t,c]),'.6f') for c in range(3)]
        parts.append('<tr><th>'+str(t)+'</th>'+''.join('<td>'+cell+'</td>' for cell in cells)+'</tr>')
    parts.append('</table>')
    payload = ('\n'.join(parts)+'\n').encode('utf-8')
    path = Path(path).absolute()
    if path.is_symlink() or path.parent.resolve() != path.parent:
        raise ValueError('unsafe panel output')
    if path.exists():
        if not path.is_file() or path.read_bytes() != payload: raise ValueError('panel output conflict')
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.reveal-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary,path)
    finally:
        os.unlink(temporary)
