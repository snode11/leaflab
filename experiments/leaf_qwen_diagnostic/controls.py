"""Pure source-metadata controls; no file resolver or native entry point."""
import copy

from . import records as r


def select_panel(rows, *, datasets, labels):
    r.require(type(datasets) is tuple and datasets==r.SOURCES and type(labels) is tuple and labels==r.LABELS)
    r.require(type(rows) in (list,tuple) and 0<len(rows)<=580)
    ids=set()
    for row in rows:
        r.closed(row,('image_id','dataset_id','group_id','image_sha256','label_id','split'))
        r.text(row['image_id']); r.text(row['group_id']); r.digest_text(row['image_sha256'])
        r.require(row['image_id'] not in ids and row['dataset_id'] in datasets and
                  row['label_id'] in labels and row['split']=='train')
        ids.add(row['image_id'])
    selected=[]; groups=set(); hashes=set()
    for source in datasets:
        for label in labels:
            options=sorted((x for x in rows if x['dataset_id']==source and x['label_id']==label),
                           key=lambda x:(x['image_sha256'],x['image_id']))
            chosen=next((x for x in options if x['group_id'] not in groups and x['image_sha256'] not in hashes),None)
            r.require(chosen is not None,'no eligible cell')
            selected.append(dict(chosen)); groups.add(chosen['group_id']); hashes.add(chosen['image_sha256'])
    r.validate_panel(selected)
    return tuple(selected)


def schedule(panel):
    r.validate_panel(list(panel))
    return tuple(r.expected_schedule(panel))


def effective_messages(messages, trial):
    from experiments.leaf_reference.qwen_runtime import messages as frozen_messages
    r.require(type(messages) is list and messages==frozen_messages() and trial in r.TRIALS,'unexpected messages/trial')
    if trial in r.TRIALS[:2]: return messages
    rotated=copy.deepcopy(messages)
    n=1 if trial=='original_cycle1' else 2
    prefix='Choose exactly one label for this leaf image:\n'
    rotated[1]['content'][1]['text']=prefix+'\n'.join(r.LABELS[n:]+r.LABELS[:n])
    return rotated


def supplied_image(original, trial):
    """Only in-memory inputs; gray control never combines with reordered prompts."""
    r.require(trial in r.TRIALS)
    if trial!='gray_canonical': return original
    from PIL import Image
    return Image.new('RGB',(448,448),(128,128,128))
