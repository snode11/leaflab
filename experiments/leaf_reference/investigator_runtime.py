"""Label-free, bounded paired-region inspection of a single photograph."""
import math
import random
import time

from .data import LABELS

POLICIES = ('learned', 'random', 'fixed', 'preview_contrast')


def investigate(model, image, *, policy='learned', max_steps=3, seed=0,
                manual_pairs=None, stop_on_nonpositive=True, image_size=224):
    """Return a recomputable trace; no image labels or candidate outcomes are read.

    Softmax values are uncalibrated class scores. The fixed ambiguity heuristic
    is not healthy/unknown recognition. Comparisons should use a fixed pair
    budget and report unique crop encodings as overlapping pairs have real cost.
    """
    import torch
    from PIL import Image, ImageOps
    from .investigator import BOXES, PAIRS, METHOD_ID, prepare_canvas, prepare_region

    if (policy not in POLICIES or type(max_steps) is not int or not 0 <= max_steps <= 3
            or type(seed) is not int or seed < 0 or type(stop_on_nonpositive) is not bool
            or type(image_size) is not int or not 64 <= image_size <= 448):
        raise ValueError('invalid inspection policy, budget, seed or stopping option')
    manual = manual_pairs is not None
    if manual and (not isinstance(manual_pairs, (list, tuple))
            or len(manual_pairs) > max_steps
            or any(type(p) is not int or not 0 <= p < len(PAIRS) for p in manual_pairs)
            or len(set(manual_pairs)) != len(manual_pairs)):
        raise ValueError('manual pairs must be unique candidate IDs within the step budget')
    if not isinstance(image, Image.Image) or min(image.size) < 1:
        raise ValueError('nonempty PIL image required')
    image = ImageOps.exif_transpose(image).convert('RGB')
    anchor = next(model.parameters(), None)
    if anchor is None:
        anchor = next(model.buffers(), None)
    device = anchor.device if anchor is not None else torch.device('cpu')
    original_training = model.training
    started = time.perf_counter()
    model.eval()

    def checked(tensor, shape, name):
        if (not isinstance(tensor, torch.Tensor) or tuple(tensor.shape) != shape
                or not torch.isfinite(tensor).all()):
            raise ValueError(f'{name} must have finite shape {shape}')
        return tensor

    def outcome(logits):
        checked(logits, (1, 3), 'logits')
        scores = logits.double().softmax(-1)[0].cpu().tolist()
        if not all(math.isfinite(x) for x in scores):
            raise ValueError('finite class scores required')
        chosen = int(logits.argmax(-1).item())
        return scores, LABELS[chosen]

    try:
        with torch.inference_mode():
            preview = model.preview(prepare_canvas(image, size=image_size).unsqueeze(0).to(device))
            state = checked(preview['state'], (1, 64), 'state')
            tokens = checked(preview['tokens'], (1, 9, 64), 'preview tokens')
            logits = checked(preview['logits'], (1, 3), 'logits')
            scores, label = outcome(logits)
            steps = [dict(index=0, pair_id=None, region_ids=[], boxes=[],
                          scores=scores, predicted_label=label)]
            cache, used = {}, set()
            random_order = list(range(len(PAIRS)))
            random.Random(seed).shuffle(random_order)
            stop_reason = 'manual_complete' if manual else 'budget_exhausted'
            count = len(manual_pairs) if manual else max_steps
            for index in range(count):
                available = [i for i in range(len(PAIRS)) if i not in used]
                utility = None
                if manual:
                    pair_id = manual_pairs[index]
                elif policy == 'learned':
                    values = checked(model.score_actions(state, tokens, logits),
                                     (1, len(PAIRS)), 'action scores')[0].cpu().tolist()
                    pair_id = max(available, key=lambda i: values[i])
                    utility = float(values[pair_id])
                    if stop_on_nonpositive and utility <= 0:
                        stop_reason = 'nonpositive_utility'
                        break
                elif policy == 'random':
                    pair_id = next(i for i in random_order if i not in used)
                elif policy == 'fixed':
                    pair_id = available[0]
                else:
                    # Fixed generic preview contrast, not a lesion/health claim.
                    values = [float((tokens[0, i] - tokens[0, j]).square().mean())
                              for i, j in PAIRS]
                    pair_id = max(available, key=lambda i: values[i])
                region_ids = PAIRS[pair_id]
                missing = [i for i in region_ids if i not in cache]
                if missing:
                    rgb = torch.stack([prepare_region(image, i, size=image_size) for i in missing]).to(device)
                    features = checked(model.encode_regions(rgb), (len(missing), 64), 'region features')
                    cache.update({i: feature for i, feature in zip(missing, features)})
                pair = torch.stack([cache[i] for i in region_ids]).unsqueeze(0)
                updated = model.update(state, pair)
                state = checked(updated['state'], (1, 64), 'state')
                logits = checked(updated['logits'], (1, 3), 'logits')
                scores, label = outcome(logits)
                used.add(pair_id)
                steps.append(dict(index=index + 1, pair_id=pair_id,
                    region_ids=list(region_ids), boxes=[list(BOXES[i]) for i in region_ids],
                    scores=scores, predicted_label=label, predicted_utility=utility,
                    new_encodings=len(missing)))
    finally:
        model.train(original_training)
    ordered = sorted(scores, reverse=True)
    return dict(schema_version=1, method_id=METHOD_ID, policy=policy, manual=manual,
                labels=list(LABELS), max_steps=max_steps, image_size=image_size,
                stop_on_nonpositive=stop_on_nonpositive, stop_reason=stop_reason,
                status='inconclusive' if ordered[0] - ordered[1] < .15 else 'valid',
                predicted_label=label, scores=scores, steps=steps,
                unique_regions=sorted(cache), elapsed_seconds=time.perf_counter() - started)
