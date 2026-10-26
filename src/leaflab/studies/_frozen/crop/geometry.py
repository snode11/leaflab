"""Label-free deterministic candidates in original-image coordinates."""
import itertools
import math
from leaflab.recognition.geometry import checked_grid, content_rect, select_regions, iou
from leaflab.studies._frozen.score.protocol import require


def widen(box, size):
    x0,y0,x1,y1=box;w,h=size
    dx,dy=(x1-x0)/4,(y1-y0)/4
    return [max(0,math.floor(x0-dx)),max(0,math.floor(y0-dy)),
            min(w,math.ceil(x1+dx)),min(h,math.ceil(y1+dy))]


def distance(a,b):
    # Four times squared center distance; only relative ordering is used.
    return (a[0]+a[2]-b[0]-b[2])**2+(a[1]+a[3]-b[1]-b[3])**2


def window_bank(scores,size):
    """Same finite 4×4 grid-window family as the retained crop selector."""
    x0,y0,x1,y1=content_rect(size);w,h=size;bank={}
    for y in range(9):
        for x in range(9):
            l,t,r,b=max(x*32,x0),max(y*32,y0),min((x+4)*32,x1),min((y+4)*32,y1)
            if r<=l or b<=t:continue
            box=(round((l-x0)*w/(x1-x0)),round((t-y0)*h/(y1-y0)),
                 round((r-x0)*w/(x1-x0)),round((b-y0)*h/(y1-y0)))
            if box[0]>=box[2] or box[1]>=box[3]:continue
            score=sum(scores[j][i] for j in range(y,y+4) for i in range(x,x+4))/16
            bank[box]=max(score,bank.get(box,-1))
    return bank


def make_pool(scores,size):
    require(len(size)==2 and all(type(n) is int and 0<n<=100000 for n in size),'invalid image dimensions')
    checked_grid(scores)
    boxes=[list(b) for b in select_regions(scores,size)]
    wide=[]
    for box in boxes[:2]:
        expanded=widen(box,size)
        if expanded not in boxes:boxes.append(expanded)
        wide.append(boxes.index(expanded))
    extra=[];bank=window_bank(scores,size)
    for _ in range(2):
        anchors=[boxes[i] for i in [0,1,*extra]]
        options=[b for b in bank if list(b) not in boxes and all(iou(b,a)<=.25 for a in anchors)]
        if not options:break
        best=min(options,key=lambda b:(-min(distance(b,a) for a in anchors),-bank[b],b))
        extra.append(len(boxes));boxes.append(list(best))
    pairs=[list(p) for p in itertools.combinations(range(len(boxes)),2)]
    diverse=min(pairs,key=lambda p:(-distance(boxes[p[0]],boxes[p[1]]),iou(boxes[p[0]],boxes[p[1]]),p))
    return dict(boxes=boxes,pairs=pairs,extra_indices=extra,
                rules=dict(original=[0,1],wider=sorted(wide) if wide[0]!=wide[1] else [0,1],max_separation=diverse))
