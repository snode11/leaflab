"""NumPy-only research inference. No labels, teachers, model downloads or pickle."""
import numpy as np
from .contracts import require,canonical
from .features import features


def sigmoid(x):
    return np.exp(-np.logaddexp(0,-x))


def predict(bundle,row,*,profile):
    require(bundle['schema_version']==1 and bundle['admission']=='not_validated_for_deployment','research bundle required')
    require(canonical(profile)==canonical(bundle['profile']),'classifier/encoder profile differs')
    require(bundle['kind'] in ('generated','development'),'bundle kind differs')
    f=features(row,bundle['transform']); d=len(bundle['transform']['scale'])
    weights=bundle['weights']
    shapes={'regions.0.weight':(48,4*d+3),'regions.0.bias':(48,),
            'regions.2.weight':(32,48),'regions.2.bias':(32,),
            'attention.weight':(1,32),'attention.bias':(1,),
            'auxiliary.weight':(3,32),'auxiliary.bias':(3,),
            'error.0.weight':(32,35+d),'error.0.bias':(32,),
            'error.2.weight':(1,32),'error.2.bias':(1,)}
    require(set(weights)==set(shapes),'student weight fields differ')
    w={k:np.asarray(v,dtype=np.float64) for k,v in weights.items()}
    require(all(w[k].shape==s and np.isfinite(w[k]).all() for k,s in shapes.items()),'student weight shape/value differs')
    def linear(x,key): return x@w[key+'.weight'].T+w[key+'.bias']
    h=np.maximum(0,linear(np.maximum(0,linear(f['tokens'],'regions.0')),'regions.2'))
    a=linear(h,'attention').ravel(); a=np.exp(a-a.max()); a/=a.sum()
    context=np.r_[(h*a[:,None]).sum(axis=0),f['context']]
    score=float(sigmoid(linear(np.maximum(0,linear(context,'error.0')),'error.2'))[0])
    evidence=sigmoid(linear(h,'auxiliary'))
    require(np.isfinite(h).all() and np.isfinite(a).all() and np.isfinite(evidence).all()
            and np.isfinite(score),'nonfinite student output')
    threshold=bundle['calibration']['threshold']
    require(type(threshold) in (int,float) and np.isfinite(threshold) and 0<=threshold<=1,'invalid policy threshold')
    return dict(error_score=score,decision='retain' if score<=threshold else 'review',
        attention=a.tolist(),predicted_evidence=evidence.tolist(),
        reference_regions=f['reference_regions'],scope='generated_not_a_model_result' if bundle['kind']=='generated' else 'development_only',
        notice='Uncalibrated error score; region weights are not lesion localisation or a causal explanation.')
