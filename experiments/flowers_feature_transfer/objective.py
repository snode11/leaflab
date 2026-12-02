"""Source-exact logit objectives plus detached, once-reduced feature distance."""
from .protocol import CONDITIONS, feature_coefficient


def feature_distance(projected, teacher):
    import torch
    if (projected.ndim != 3 or projected.shape[1:] != (10, 768) or teacher.shape != projected.shape
            or len(projected) == 0 or not torch.isfinite(projected).all() or not torch.isfinite(teacher).all()):
        raise ValueError('finite matching N×10×768 feature targets required')
    target = teacher.detach().to(projected)
    student_unit = projected / projected.norm(dim=-1, keepdim=True).clamp_min(1e-6)
    teacher_unit = target / target.norm(dim=-1, keepdim=True).clamp_min(1e-6)
    return .5 * (student_unit - teacher_unit).square().sum(-1).mean()


def objective(outputs, labels, global_logits, view_logits, teacher_features, condition, ids, epoch,
              *, source_objective, feature_weight=None):
    if condition not in CONDITIONS:
        raise ValueError('unknown fixed condition')
    coefficient = feature_coefficient(epoch)
    # feature_weight is only the declared lambda-zero mechanics diagnostic, not
    # a training hyperparameter or a coefficient-search interface.
    if feature_weight is not None:
        if feature_weight != 0.:
            raise ValueError('only explicit zero-weight mechanics check is permitted')
        coefficient = 0.
    values = dict(source_objective(outputs, labels, global_logits, view_logits,
                                  'relative' if condition == 'C' else 'view_matched', ids, epoch))
    values['base_total'] = values['total']
    values['feature'] = values['total'].new_zeros(())
    values['feature_coefficient'] = coefficient if condition in ('F', 'F_shuffle') else 0.
    if condition in ('F', 'F_shuffle') and coefficient:
        values['feature'] = feature_distance(outputs['projected_features'], teacher_features)
        values['total'] = values['base_total'] + coefficient * values['feature']
    return values
