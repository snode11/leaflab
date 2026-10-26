"""Bounded saved-JSON diagnostic, never pretrained inference or score fitting.

Gate values are reconstructed from retained maps. FP32 reduction order can differ
from CUDA; this is not an exact historical activation or shuffle replay.
"""
import argparse
import json
import math
from pathlib import Path
import statistics
import struct

from .balanced_results import CONDITIONS, SEEDS, read_pinned, require
from .geometry import checked_grid, content_rect, crop_grid


def to_f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def to_bf16(value):
    require(math.isfinite(value), 'nonfinite multiplier')
    bits = struct.unpack('<I', struct.pack('<f', value))[0]
    bits = (bits + 0x7fff + ((bits >> 16) & 1)) & 0xffff0000
    return struct.unpack('<f', struct.pack('<I', bits))[0]


def reconstruct_gates(row):
    w, h = row['width'], row['height']
    require(type(w) is int and type(h) is int and w > 0 and h > 0, 'invalid dimensions')
    checked_grid(row['grid'])
    boxes = row['regions']
    require(len(boxes) == 2, 'two detail views required')
    gates = [1.]*144
    padding = 0
    for box in boxes:
        require(len(box) == 4 and all(type(v) is int for v in box), 'invalid box')
        x0, y0, x1, y1 = box
        require(0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h, 'box outside image')
        values = [to_f32(v) for line in crop_grid(row['grid'], (w,h), box) for v in line]
        mean = to_f32(math.fsum(values)/144)
        gates.extend(to_bf16(to_f32(1 + to_f32(.5*to_f32(v-mean)))) for v in values)
        cx0, cy0, cx1, cy1 = content_rect((x1-x0,y1-y0))
        padding += sum(not (cx0 <= (x+.5)*32 < cx1 and cy0 <= (y+.5)*32 < cy1)
                       for y in range(12) for x in range(12))
    return dict(bf16_gates=gates, padding_tokens=padding)


def extent(values):
    return dict(min=min(values), median=statistics.median(values), max=max(values))


def inspect_saved(results):
    names = {f'{s}-{c}' for s in SEEDS for c in CONDITIONS}
    require(set(results) == names, 'all fifteen saved arms required')
    reference = results['17-balanced_guided']['predictions']
    require(bool(reference) and len({r['image_id'] for r in reference}) == len(reference),
            'nonempty distinct photos required')
    geometry_fields = ('image_id','width','height','regions','grid')
    expected = [[r[k] for k in geometry_fields] for r in reference]
    fields, score_rows, total = set(), 0, 0
    for name in sorted(names):
        rows = results[name]['predictions']
        require([[r[k] for k in geometry_fields] for r in rows] == expected,
                'saved per-photo geometry differs')
        for r in rows:
            require(name == f"{r['seed']}-{r['condition']}", 'row identity differs')
            fields.update(r)
            score_rows += any(k in r for k in ('class_scores','class_logits','class_probabilities','logits','logprobs'))
            total += 1
    spans, deviations, changed, padded = [], [], [], []
    for r in reference:
        value = reconstruct_gates(r); detail = value['bf16_gates'][144:]
        for start in (0,144):
            view = detail[start:start+144]
            spans.append(max(view)-min(view)); deviations.append(statistics.pstdev(view))
        changed.append(sum(v != 1 for v in detail)/288)
        padded.append(value['padding_tokens'])
    return dict(schema='leaflab_guidance_saved_diagnostic_v1',
        distinct_photos=len(reference), prediction_outcomes=total,
        geometry_equal_all_runs=True, prediction_fields=sorted(fields),
        class_score_field_rows=score_rows,
        score_adjustment_status=('BLOCKED_MISSING_CLASS_SCORES' if score_rows == 0
                                 else 'REQUIRES_SEPARATE_SCORE_SCHEMA_ADMISSION'),
        detail_views=len(spans), reconstructed_flat_bf16_details=sum(v == 0 for v in spans),
        reconstructed_bf16_gate_span=extent(spans), reconstructed_bf16_gate_std=extent(deviations),
        reconstructed_nonuniform_token_fraction=extent(changed),
        photos_with_detail_padding=sum(v > 0 for v in padded), detail_padding_tokens=sum(padded),
        native_activation_status='NOT_RECORDED', exact_historical_shuffle_status='NOT_RECONSTRUCTED',
        limitations=[
            'Metadata reconstruction, not real model execution or recorded CUDA activations.',
            'FP32 mean reduction order may differ from the historical CUDA kernel.',
            'Actual content-derived shuffle seeds were not retained; no historical permutation is invented.',
            'Scorer grids are spatial maps, not three-disease posterior scores.',
            'Shuffle preserves full per-view multisets, not necessarily padding/content-conditional ones.',
            'Nonuniform multipliers do not establish useful learned residuals or disease localization.',
            'All photos are exposed development; no offsets are fitted or held tests opened.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('saved_json_directory', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    pins = json.loads((args.saved_json_directory/'source-pins.json').read_text())
    inputs = {f'{s}-{c}.json': pins[f'{s}-{c}.json'] for s in SEEDS for c in CONDITIONS}
    results = {name[:-5]: read_pinned(args.saved_json_directory,name,pin) for name,pin in inputs.items()}
    report = inspect_saved(results)
    report['input_pins'] = inputs
    with args.output.open('x') as out:
        json.dump(report,out,sort_keys=True,indent=2); out.write('\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('input_pins','prediction_fields')},indent=2))


if __name__ == '__main__':
    main()
