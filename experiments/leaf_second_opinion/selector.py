"""Finite cached-fold tuning. Fits are image-equal, validation is group/source-equal."""
from dataclasses import dataclass
import math
import warnings
import time
from importlib.metadata import version
from .features import FEATURE_SETS, binary_columns
from .contracts import canonical_bytes, sha

CS = (.1, 1., 10.)
TARGETS = ('help', 'harm', 'difficulty')


@dataclass(frozen=True)
class FitSpec:
    phase: str
    held_fold: int
    feature_set: str
    target: str
    c: float | None
    fit_folds: tuple
    validation_fold: int | None


def build_fit_schedule():
    result = []
    for held in range(3):
        others = tuple(f for f in range(3) if f != held)
        for features in FEATURE_SETS:
            for target in TARGETS:
                for c in CS:
                    for val in others:
                        result.append(FitSpec('tune', held, features, target, c,
                                              tuple(f for f in others if f != val), val))
                result.append(FitSpec('refit', held, features, target, None, others, None))
    return tuple(result)


@dataclass(frozen=True)
class Scaler:
    mean: tuple
    sd: tuple
    binary: tuple

    def transform(self, row):
        return tuple(x if i in self.binary else ((x-self.mean[i])/self.sd[i] if self.sd[i] else 0.)
                     for i, x in enumerate(row))


def fit_scaler(rows, binary):
    if not rows:
        raise ValueError('empty fitting partition')
    means = tuple(0. if i in binary else sum(r[i] for r in rows)/len(rows)
                  for i in range(len(rows[0])))
    sd = tuple(1. if i in binary else math.sqrt(sum((r[i]-means[i])**2 for r in rows)/len(rows))
               for i in range(len(means)))
    return Scaler(means, sd, tuple(binary))


def validation_loss(losses, groups, sources):
    grouped = {}
    for loss, group, source in zip(losses, groups, sources, strict=True):
        grouped.setdefault((source, group), []).append(loss)
    source_losses = {}
    for (source, _), values in grouped.items():
        source_losses.setdefault(source, []).append(sum(values)/len(values))
    if not source_losses:
        raise ValueError('empty validation partition')
    return sum(sum(v)/len(v) for v in source_losses.values())/len(source_losses)


def choose_c(losses):
    best = min(losses.values())
    return min(c for c, loss in losses.items() if loss <= best+1e-12)


@dataclass
class BinaryModel:
    constant: float | None
    estimator: object = None

    def predict(self, x):
        if self.constant is not None:
            return (self.constant,) * len(x)
        return tuple(float(p[1]) for p in self.estimator.predict_proba(x))


def fit_binary(x, y, c, *, factory=None):
    if len(set(y)) == 1:
        return BinaryModel(float(y[0]))
    if factory is None:
        from sklearn.linear_model import LogisticRegression
        factory = LogisticRegression
    from sklearn.exceptions import ConvergenceWarning
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter('always', ConvergenceWarning)
        model = factory(C=c, penalty='l2', solver='lbfgs', fit_intercept=True,
                        class_weight=None, max_iter=1000, tol=1e-8, random_state=20261004)
        model.fit(x, y)
    if max(model.n_iter_) >= 1000 or any(issubclass(w.category, ConvergenceWarning) for w in observed):
        raise ValueError('selector did not converge')
    return BinaryModel(None, model)


@dataclass(frozen=True)
class SelectorResult:
    fits: tuple
    scores: tuple


def fit_selectors(rows, *, deadline=None, clock=time.monotonic, reserve_fit=None, finish_fit=None):
    """No producer retraining; this schedule does NOT remove cached ancestry leakage."""
    rows = tuple(rows)
    if len({r.image_id for r in rows}) != len(rows) or {r.fold for r in rows} != {0,1,2}:
        raise ValueError('unique IDs and three folds required')
    versions = {name: version(name) for name in ('numpy','scipy','scikit-learn')}
    fits, predictions, validation = [], {}, {}
    for spec in build_fit_schedule():
        if deadline is not None and clock() >= deadline:
            raise ValueError('shared cumulative deadline exceeded')
        train = tuple(r for r in rows if r.fold in spec.fit_folds)
        evaluate = tuple(r for r in rows if r.fold == (spec.held_fold if spec.phase == 'refit' else spec.validation_fold))
        key = (spec.held_fold, spec.feature_set, spec.target)
        c = spec.c
        if spec.phase == 'refit':
            c = choose_c({candidate: sum(validation[key, candidate])/2 for candidate in CS})
        fit_id = sha(canonical_bytes(dict(phase=spec.phase,held_fold=spec.held_fold,
            feature_set=spec.feature_set,target=spec.target,c=c,
            input_rows=[dict(image_id=r.image_id,x=r.vector(spec.feature_set),target=r.targets[TARGETS.index(spec.target)]) for r in train],
            evaluation_ids=[r.image_id for r in evaluate],versions=versions,seed=20261004)))
        if reserve_fit is not None:
            reserve_fit(fit_id)
        x = tuple(r.vector(spec.feature_set) for r in train)
        scaler = fit_scaler(x, binary_columns(spec.feature_set))
        target = TARGETS.index(spec.target)
        model = fit_binary(tuple(scaler.transform(v) for v in x), tuple(r.targets[target] for r in train), c)
        probs = model.predict(tuple(scaler.transform(r.vector(spec.feature_set)) for r in evaluate))
        losses = tuple(-math.log(max(1e-12,min(1-1e-12,p if r.targets[target] else 1-p)))
                       for r,p in zip(evaluate,probs,strict=True))
        loss = validation_loss(losses, tuple(r.group_id for r in evaluate), tuple(r.source for r in evaluate))
        if spec.phase == 'tune':
            validation.setdefault((key,c), []).append(loss)
        else:
            for row,p in zip(evaluate,probs,strict=True):
                predictions.setdefault((row.image_id,spec.feature_set), {})[spec.target] = p
        parameters = ({'constant':model.constant} if model.constant is not None else
                      {'coefficients':model.estimator.coef_[0].tolist(),'intercept':float(model.estimator.intercept_[0])})
        fits.append(dict(phase=spec.phase, held_fold=spec.held_fold, feature_set=spec.feature_set,
                         target=spec.target, c=c, fit_ids=tuple(r.image_id for r in train),
                         evaluation_ids=tuple(r.image_id for r in evaluate),
                         mean=scaler.mean, sd=scaler.sd, binary=scaler.binary,
                         parameters=parameters, validation_loss=loss,
                         target_support=sum(r.targets[target] for r in train),
                         fit_weighting='equal_image', validation_weighting='group_source_direction',
                         cached_ancestry_leakage=True, versions=versions, seed=20261004,
                         solver='lbfgs',penalty='l2',max_iter=1000,tol=1e-8,
                         class_weight=None,fit_intercept=True))
        fits[-1]['fit_input_sha256'] = sha(canonical_bytes([
            dict(image_id=r.image_id,x=r.vector(spec.feature_set),target=r.targets[target]) for r in train]))
        fits[-1]['fit_id'] = fit_id
        if finish_fit is not None:
            finish_fit(fit_id,sha(canonical_bytes(fits[-1])))
    scores = tuple(dict(image_id=image_id, feature_set=features, **values)
                   for (image_id,features),values in sorted(predictions.items()))
    return SelectorResult(tuple(fits),scores)
