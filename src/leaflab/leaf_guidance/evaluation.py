"""Calibration fixed before evaluation; explicit ties and zero-answer cases."""
import math
import numpy as np
from .contracts import require


def error_labels(rows):
    return np.array([int(np.argmax(r['probabilities'])!=r['label']) for r in rows],dtype=np.float32)


def checked_scores(rows,scores):
    values=np.asarray(scores,dtype=np.float64)
    require(bool(rows) and values.shape==(len(rows),) and np.isfinite(values).all()
            and (values>=0).all() and (values<=1).all(),'bounded score per row required')
    return values


def calibrate(rows,scores,coverage):
    require(all(r['role']=='calibration' for r in rows),'Calibration rows only')
    require(type(coverage) in (int,float) and 0<coverage<=1,'coverage must be in (0,1]')
    values=checked_scores(rows,scores)
    threshold=float(np.sort(values)[math.ceil(coverage*len(values))-1])
    return dict(threshold=threshold,requested_coverage=coverage,
                actual_coverage=float(np.mean(values<=threshold)),ids=[r['sample_id'] for r in rows],
                tie_rule='retain inclusive; report actual coverage')


def summarize(rows,scores,threshold):
    values=checked_scores(rows,scores)
    require(type(threshold) in (int,float) and math.isfinite(threshold) and 0<=threshold<=1,'bounded threshold required')
    accepted=values<=threshold; errors=error_labels(rows).astype(bool)
    n=int(accepted.sum()); wrong=int((accepted&errors).sum())
    return dict(total=len(rows),accepted=n,review=len(rows)-n,errors=wrong,
                correct_retained=n-wrong,coverage=n/len(rows),selective_risk=wrong/n if n else None)
