"""Recipe-only view geometry. No actual blur, source RGB or native inverse crop."""
from dataclasses import dataclass
import hashlib
import math
import numpy as np

from leaflab.reliability.contracts import ReliabilityError, identifier

VIEW_VERSION = 'uniform-frame-quarter-square-row-major-digest17-blur5-sigma1-v1'


@dataclass(frozen=True)
class ViewGeometry:
    sample_id: str
    width: int
    height: int
    max_cell: tuple[int, int]
    heatmap_shape: tuple[int, int]
    side: int
    target: tuple[int, int, int, int]
    control: tuple[int, int, int, int]
    operator: str = 'blur'

    def to_dict(self):
        return {'version': VIEW_VERSION, 'sample_id': self.sample_id,
                'frame': 'synthetic-uniform-rgb', 'width': self.width, 'height': self.height,
                'max_cell': list(self.max_cell), 'heatmap_shape': list(self.heatmap_shape),
                'side': self.side, 'target': list(self.target), 'control': list(self.control),
                'seed': 17, 'grid': 'side-step-plus-last-edge-row-major', 'operator': self.operator,
                'blur': {'kernel': 5, 'sigma': 1.0, 'boundary': 'reflect',
                         'outside': 'unchanged', 'apply': 'box-only'}}


def view_geometry(sample_id, width, height, heatmap):
    identifier(sample_id)
    if type(width) is not int or type(height) is not int or min(width, height) < 4:
        raise ReliabilityError('view frame too small or invalid')
    try:
        h = np.asarray(heatmap, dtype=np.float64)
    except ValueError:
        raise ReliabilityError('invalid view heatmap') from None
    if h.ndim != 2 or min(h.shape) < 1 or not np.isfinite(h).all():
        raise ReliabilityError('invalid view heatmap')
    row, col = (int(i) for i in np.unravel_index(np.argmax(h), h.shape))
    k = min(width, height) // 4
    cx, cy = (col + .5) * width / h.shape[1], (row + .5) * height / h.shape[0]
    x0 = min(max(math.floor(cx - k / 2), 0), width - k)
    y0 = min(max(math.floor(cy - k / 2), 0), height - k)
    target = (x0, y0, x0 + k, y0 + k)
    xs = sorted(set(range(0, width - k + 1, k)) | {width - k})
    ys = sorted(set(range(0, height - k + 1, k)) | {height - k})
    candidates = [(x, y, x + k, y + k) for y in ys for x in xs
                  if x + k <= x0 or x >= x0 + k or y + k <= y0 or y >= y0 + k]
    if not candidates:
        raise ReliabilityError('no matched nonoverlapping control region')

    def rank(box):
        content = f'{VIEW_VERSION}|17|{sample_id}|' + '|'.join(map(str, box))
        return hashlib.sha256(content.encode('utf-8')).digest(), box

    control = min(candidates, key=rank)
    return ViewGeometry(sample_id, width, height, (row, col), h.shape, k, target, control)
