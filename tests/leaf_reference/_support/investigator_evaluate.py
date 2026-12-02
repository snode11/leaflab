import hashlib
import json

LABELS=['early_blight','late_blight','leaf_mold']
BOXES=[(x,y,x+.5,y+.5) for y in (0,.25,.5) for x in (0,.25,.5)]


def trace():
    scores=[.7,.2,.1]
    return dict(schema_version=1,method_id='leaf_investigator_v1',policy='learned',manual=False,
        labels=LABELS,max_steps=1,image_size=224,stop_on_nonpositive=False,stop_reason='budget_exhausted',status='valid',
        predicted_label=LABELS[0],scores=scores,unique_regions=[0,1],elapsed_seconds=.2,
        steps=[dict(index=0,pair_id=None,region_ids=[],boxes=[],scores=[.2,.7,.1],predicted_label=LABELS[1]),
            dict(index=1,pair_id=0,region_ids=[0,1],boxes=[list(BOXES[0]),list(BOXES[1])],
                 scores=scores,predicted_label=LABELS[0],predicted_utility=.3,new_encodings=2)])


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path,value):
    path.write_bytes(canonical(value)+b'\n')
