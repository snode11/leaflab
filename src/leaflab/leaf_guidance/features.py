"""Fit-only projection and deterministic class-major regional/reference tokens."""
import numpy as np

from .contracts import array,require,validate_features,RECIPE


def fit_transform(rows,dimensions=32):
    require(bool(rows) and all(r['role']=='fit' for r in rows),'Fit rows only for projection')
    require(type(dimensions) is int and 1<=dimensions<=64,'projection dimensions out of bounds')
    for r in rows: validate_features(r)
    x=np.concatenate([np.vstack((r['global_feature'],r['regions'])) for r in rows])
    require(dimensions<=min(x.shape),'insufficient Fit projection support')
    mean=x.mean(axis=0)
    _,_,v=np.linalg.svd(x-mean,full_matrices=False)
    v=v[:dimensions].copy()
    for row in v:
        if row[np.argmax(abs(row))]<0: row*=-1
    scale=np.maximum(((x-mean)@v.T).std(axis=0),1e-6)
    return dict(recipe=RECIPE,mean=mean.tolist(),components=v.tolist(),scale=scale.tolist(),
                fit_ids=[r['sample_id'] for r in rows])


def project(values,transform):
    require(transform['recipe']==RECIPE,'feature recipe differs')
    mean=np.asarray(transform['mean']); components=np.asarray(transform['components']); scale=np.asarray(transform['scale'])
    require(mean.ndim==1 and components.ndim==2 and components.shape[1]==len(mean)
            and scale.shape==(len(components),) and (scale>0).all(),'projection shape differs')
    require(all(np.isfinite(a).all() for a in (mean,components,scale)),'nonfinite projection')
    x=np.asarray(values,dtype=np.float64)
    require(x.shape[-1]==len(mean) and np.isfinite(x).all(),'projection input differs')
    return (x-mean)@components.T/scale


def matches(row):
    q=np.asarray(row['regions'],dtype=np.float64)
    q=q/np.maximum(np.linalg.norm(q,axis=1,keepdims=True),1e-12)
    result=[]
    for ref in row['references']:
        r=np.asarray(ref['regions'],dtype=np.float64)
        r=r/np.maximum(np.linalg.norm(r,axis=1,keepdims=True),1e-12)
        result.append(np.argmax(q@r.T,axis=1).tolist())
    return result


def features(row,transform):
    validate_features(row)
    q=project(row['regions'],transform); indices=matches(row); tokens=[]
    for c,ref in enumerate(row['references']):
        r=project(ref['regions'],transform)[indices[c]]
        onehot=np.broadcast_to(np.eye(3)[c],(4,3))
        tokens.append(np.concatenate((q,r,q-r,abs(q-r),onehot),axis=1))
    return dict(tokens=np.concatenate(tokens).astype(np.float32),
                context=np.r_[project(row['global_feature'],transform),row['probabilities']].astype(np.float32),
                reference_regions=indices)
