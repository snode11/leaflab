"""Generated CPU engineering example, never a real reliability experiment."""
from dataclasses import asdict, replace
import math
from pathlib import Path
import numpy as np
import torch

from leaflab.reliability.contracts import (
    DataRecord, ReferenceProfile, ReliabilityError, SpecialistOutput, validate_profile_roles,
)
from leaflab.reliability.features import FeatureTransform, pool_descriptors
from leaflab.reliability.runtime import (
    SyntheticRuntime, export_runtime, load_runtime, runtime_document, write_json,
)
from .teacher import TeacherSlot, TargetScaler, teacher_targets
from .train import correctness_targets, train_student
from .views import view_geometry

NOTICE = 'SYNTHETIC ONLY — NOT ADMITTED; generated features/teacher scores, no real-world accuracy claim.'


def _profile(category):
    return ReferenceProfile(f'synthetic-{category}', category, f'{category}:generated-bank-v1',
                            'synthetic-specialist-v1', tuple(f'{category}:bank-g{i}' for i in range(2)),
                            tuple(f'{category}:score-g{i}' for i in range(100)),
                            tuple(float(i) for i in range(100)))


def _generated():
    rng = np.random.default_rng(17)
    profiles = {p.profile_id: p for p in (_profile('pcb1'), _profile('pcb3'))}
    records, outputs, views, slots = [], [], [], []
    for p in profiles.values():
        records.extend(DataRecord(f'{p.category}:bank-{i}', group, p.category, 'bank', 0)
                       for i, group in enumerate(p.bank_groups))
        records.extend(DataRecord(f'{p.category}:score-{i}', group, p.category, 'score_reference', 0)
                       for i, group in enumerate(p.score_groups))
    for role, category, count in (('fit', 'pcb1', 48), ('tune', 'pcb1', 16),
                                  ('policy_cal', 'pcb1', 12), ('evaluation', 'pcb3', 12)):
        p = profiles[f'synthetic-{category}']
        for i in range(count):
            row = DataRecord(f'{category}:{role}-{i}', f'{category}:{role}-g{i}', category, role, i % 2)
            records.append(row)
            h = rng.uniform(0, 3, size=(4, 4))
            geometry = view_geometry(row.sample_id, 16, 16, h)
            descriptors = rng.normal(size=(4, 4, 40))
            global_pool, region_pool = pool_descriptors(descriptors, geometry.target, 16, 16)
            raw_score = float(90 + i % 15)
            outputs.append(SpecialistOutput(row.sample_id, row.group_id, p.profile_id, p.bank_id,
                                             p.specialist_id, raw_score, global_pool, region_pool,
                                             tuple(tuple(float(v) for v in line) for line in h),
                                             p.decision(raw_score)))
            views.append(geometry.to_dict())
            if role == 'fit':
                scores = rng.uniform(0, 1, size=4)
                attempts = tuple(TeacherSlot(name, 'failed', None)
                                 if name == 'original' and i % 13 == 0 else TeacherSlot(name, 'valid', float(q))
                                 for name, q in zip(('original', 'crop', 'target', 'control'), scores))
                slots.append((row.sample_id, attempts))
    validate_profile_roles(records, profiles)
    return tuple(records), tuple(outputs), profiles, views, slots


def run_synthetic(output: Path, *, epochs=20):
    output = Path(output)
    if not output.is_absolute() or output.exists():
        raise ReliabilityError('synthetic output must be absolute and not already exist')
    if type(epochs) is not int or not 1 <= epochs <= 200:
        raise ReliabilityError('epochs must be between 1 and 200')
    records, outputs, profiles, views, slots = _generated()
    by_id = {o.sample_id: o for o in outputs}

    def partition(role):
        rows = tuple(r for r in records if r.role == role)
        return rows, tuple(by_id[r.sample_id] for r in rows)

    fit_rows, fit_outputs = partition('fit')
    tune_rows, tune_outputs = partition('tune')
    _, cal_outputs = partition('policy_cal')
    _, evaluation_outputs = partition('evaluation')
    transform = FeatureTransform.fit(fit_rows, fit_outputs, profiles)
    vectors = tuple(teacher_targets(attempts) for _, attempts in slots)
    target_scaler = TargetScaler.fit(fit_rows, vectors)
    targets, valid = target_scaler.transform(vectors)
    fit_x = transform.transform(fit_outputs, profiles).astype(np.float32)
    tune_x = transform.transform(tune_outputs, profiles).astype(np.float32)
    errors, tune_errors = correctness_targets(fit_rows, fit_outputs), correctness_targets(tune_rows, tune_outputs)
    # Same original-image inputs, seed, batches and labels; only lambda differs.
    trained = {arm: train_student(fit_x, errors, targets, valid, tune_x, tune_errors,
                                  fit_records=fit_rows, tune_records=tune_rows,
                                  auxiliary_weight=weight, seed=17, epochs=epochs)
               for arm, weight in (('P', .3), ('C2', 0.))}
    output.mkdir(mode=0o700, parents=True)
    thresholds, calibration_scores, predictions, selection = {}, {}, [], {}
    maximum_difference = 0.
    for arm, fit in trained.items():
        # Calibrate the exact exported NumPy predictor, not a float32 surrogate.
        provisional = SyntheticRuntime(runtime_document(fit.model, transform, profiles, .5, arm=arm))
        scores = [provisional.predict(o).error_score for o in cal_outputs]
        if any(s is None for s in scores):
            raise ReliabilityError('synthetic calibration incomplete')
        threshold = sorted(scores)[math.ceil(.9 * len(scores)) - 1]
        thresholds[arm], calibration_scores[arm] = threshold, scores
        export_runtime(output / f'{arm}.json', fit.model, transform, profiles, threshold, arm=arm)
        runtime = load_runtime(output / f'{arm}.json')
        with torch.inference_mode():
            expected = torch.sigmoid(fit.model(torch.tensor(transform.transform(evaluation_outputs, profiles),
                                                         dtype=torch.float32))[0]).numpy()
        for o, score in zip(evaluation_outputs, expected):
            result = runtime.predict(o)
            if result.error_score is None:
                raise ReliabilityError('synthetic prediction incomplete')
            maximum_difference = max(maximum_difference, abs(result.error_score - float(score)))
            predictions.append({'arm': arm, 'sample_id': o.sample_id, **asdict(result)})
        selection[arm] = {'seed': fit.seed, 'best_epoch': fit.best_epoch, 'fit_rows': fit.fit_rows,
                          'tuning_bce_synthetic_only': fit.tune_bce}
    unknown = runtime.predict(replace(evaluation_outputs[0], profile_id='unknown')).status
    missing = load_runtime(output / 'missing.json').predict(evaluation_outputs[0]).status
    invalid = SyntheticRuntime(status='invalid').predict(evaluation_outputs[0]).status
    generated = {'schema': 'generated-reliability-fixture-v1', 'synthetic': True,
                 'notice': NOTICE, 'records': [asdict(r) for r in records],
                 'outputs': [asdict(o) for o in outputs], 'views': views,
                 'teacher_attempts': [{'sample_id': sample, 'slots': [asdict(s) for s in attempts]}
                                      for sample, attempts in slots],
                 'target_values': [list(v.values) for v in vectors],
                 'target_scaler': target_scaler.to_dict()}
    write_json(output / 'generated.json', generated)
    report = {'schema': 'synthetic-reliability-example-v1', 'synthetic': True, 'production_admitted': False,
              'notice': NOTICE, 'teacher_calls': 0, 'fit_rows': len(fit_rows), 'input_dimension': 72,
              'failed_teacher_slots': sum(s.status != 'valid' for _, a in slots for s in a),
              'selection': selection, 'thresholds': thresholds, 'calibration_scores': calibration_scores,
              'predictions': predictions, 'unknown_profile_status': unknown,
              'missing_artifact_status': missing, 'invalid_artifact_status': invalid,
              'reload_max_absolute_difference': maximum_difference,
              'environment': {'numpy': np.__version__, 'torch': str(torch.__version__)},
              'limitations': ['one generated image per known group', 'uniform synthetic frame only',
                              'recipe-only blur; no pixels or Qwen scoring', 'no scientific calibration or accuracy']}
    write_json(output / 'results.json', report)
    return report
