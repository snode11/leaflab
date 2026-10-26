"""One-batch timing on a separate recognizer; no optimizer or checkpoint writes."""
import time
from contextlib import contextmanager


def measure_batch(recognizer, images, labels, *, synchronize, report=lambda value: None):
    from .native import per_image_losses
    if not 1 <= len(images) <= 8 or len(images) != len(labels):
        raise ValueError('one bounded diagnostic batch required')
    seconds = {}
    @contextmanager
    def stage(name):
        synchronize(); start = time.monotonic()
        yield
        synchronize(); seconds[name] = time.monotonic() - start
        report(dict(stage=name, seconds=seconds[name]))
    batches = []; weights = []
    with stage('views'):
        for image in images:
            _, (views, scores, _) = recognizer.scored_views(image)
            batches.append(views); weights.extend(scores)
    with stage('encode'):
        inputs = recognizer.encode_batch(batches, labels)
        targets = inputs.pop('labels')
    with recognizer.gates(weights):
        with stage('forward'):
            output = recognizer.runtime.model(**inputs, use_cache=False)
        with stage('loss'):
            losses = per_image_losses(output.logits, targets)
            if not losses.isfinite().all(): raise ValueError('nonfinite diagnostic loss')
        with stage('backward'):
            (losses.sum() / len(images)).backward()
    return dict(seconds=seconds, losses=losses.detach().cpu().tolist(),
                input_shape=list(targets.shape), optimizer_steps=0)
