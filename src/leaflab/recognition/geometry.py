"""Shared 384px / 12x12 geometry for generated tests and remote native work."""
import math
import random

SIZE = 384
GRID = 12


def content_rect(size, side=SIZE):
    w, h = size
    if min(w, h, side) <= 0:
        raise ValueError('invalid image dimensions')
    scale = min(side/w, side/h)
    nw, nh = max(1, round(w*scale)), max(1, round(h*scale))
    x, y = (side-nw)//2, (side-nh)//2
    return x, y, x+nw, y+nh


def letterbox(image, side=SIZE):
    from PIL import Image
    rect = content_rect(image.size, side)
    x0, y0, x1, y1 = rect
    canvas = Image.new('RGB', (side, side))
    canvas.paste(image.convert('RGB').resize((x1-x0, y1-y0), Image.Resampling.BICUBIC), (x0, y0))
    return canvas, rect


def mask_grid(mask, image_size):
    from PIL import Image
    if mask.size != image_size:
        raise ValueError('mask/image geometry mismatch')
    x0, y0, x1, y1 = content_rect(image_size)
    binary = mask.convert('L').point(lambda p: 255 if p > 0 else 0)
    canvas = Image.new('L', (SIZE, SIZE))
    canvas.paste(binary.resize((x1-x0, y1-y0), Image.Resampling.NEAREST), (x0, y0))
    values = list(canvas.resize((GRID, GRID), Image.Resampling.BOX).getdata())
    return [[v/255 for v in values[y*GRID:(y+1)*GRID]] for y in range(GRID)]


def checked_grid(scores):
    if len(scores) != GRID or any(len(row) != GRID for row in scores):
        raise ValueError('expected 12x12 predicted grid')
    if any(not math.isfinite(v) or not 0 <= v <= 1 for row in scores for v in row):
        raise ValueError('invalid predicted score')
    return scores


def iou(a, b):
    area = lambda q: (q[2]-q[0])*(q[3]-q[1])
    intersection = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    return intersection / (area(a)+area(b)-intersection)


def select_regions(scores, image_size, *, mode='learned', seed=0):
    checked_grid(scores)
    if mode not in ('learned', 'grid', 'random'):
        raise ValueError('unknown region selection')
    x0, y0, x1, y1 = content_rect(image_size)
    w, h = image_size
    candidates = {}
    for y in range(GRID-3):
        for x in range(GRID-3):
            left, top, right, bottom = max(x*32, x0), max(y*32, y0), min((x+4)*32, x1), min((y+4)*32, y1)
            if right <= left or bottom <= top:
                continue
            box = (round((left-x0)*w/(x1-x0)), round((top-y0)*h/(y1-y0)),
                   round((right-x0)*w/(x1-x0)), round((bottom-y0)*h/(y1-y0)))
            if box[0] >= box[2] or box[1] >= box[3]:
                continue
            score = sum(scores[j][i] for j in range(y,y+4) for i in range(x,x+4))/16
            # Stable ordering and original-coordinate deduplication, including padding.
            candidates[box] = max(score, candidates.get(box, -1))
    ordered = sorted(candidates, key=lambda b: (-candidates[b], b))
    if mode == 'random':
        ordered = sorted(candidates); random.Random(seed).shuffle(ordered)
    elif mode == 'grid':
        ordered = sorted(candidates, key=lambda b: (b[1], b[0], b))
    if not ordered:
        raise ValueError('image too small for detail crops')
    first = ordered[0]
    second = next((b for b in ordered[1:] if iou(first,b) <= .25), None)
    if second is None:
        raise ValueError('two separated detail crops unavailable')
    return [first, second]


def crop_grid(scores, image_size, box):
    """Sample the *predicted* original grid in a detail view, preserving padding."""
    checked_grid(scores)
    gx0, gy0, gx1, gy1 = content_rect(image_size)
    x0, y0, x1, y1 = box
    cx0, cy0, cx1, cy1 = content_rect((x1-x0,y1-y0))
    out = []
    for y in range(GRID):
        row = []
        for x in range(GRID):
            px, py = (x+.5)*32, (y+.5)*32
            if not (cx0 <= px < cx1 and cy0 <= py < cy1):
                row.append(0.); continue
            ox, oy = x0+(px-cx0)/(cx1-cx0)*(x1-x0), y0+(py-cy0)/(cy1-cy0)*(y1-y0)
            col = min(11,int((gx0+ox/image_size[0]*(gx1-gx0))/32))
            line = min(11,int((gy0+oy/image_size[1]*(gy1-gy0))/32))
            row.append(scores[line][col])
        out.append(row)
    return out
