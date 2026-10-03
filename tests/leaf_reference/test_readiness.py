"""Synthetic temporary annotation documents; never human evidence."""
import copy
import json

import pytest

from experiments.leaf_reference.readiness import assess_readiness

LABELS = ['early_blight', 'late_blight', 'leaf_mold']


def fixture(tmp_path):
    items = [dict(image_id=f'{label}-{i}', label_id=label, group_id=f'{label}-{i}',
                  dataset_id='plantvillage', split='train', eligibility='pending')
             for label in LABELS for i in range(20)]
    pilot = dict(schema_version=1, synthetic=False, items=items)
    files = []
    for name in ('person-a', 'person-b'):
        rows = [dict(image_id=x['image_id'], annotator_id=name, human_confirmed=True,
                     organ_target='leaf', reference_status='usable',
                     concern_box=[0, 0, .4, .4], reference_box=[.6, .6, 1, 1], elapsed_seconds=10)
                for x in items]
        path = tmp_path / f'{name}.json'
        path.write_text(json.dumps(dict(schema_version=1, annotator_id=name, annotations=rows,
                                       manifest_sha256='a' * 64, revisions={})))
        files.append(path)
    sizes = {x['image_id']: (100, 100) for x in items}
    cpu = dict(schema_version=1, device='cpu', machine='generated-fixture', trained=False,
               synthetic=True, warm_p95_seconds=.195, peak_rss_bytes=1024,
               modes=[dict(mode=mode, warm_p95_seconds=.195, warm_p50_seconds=.15,
                           cold_start_seconds=.3, warm_seconds=[.1, .2],
                           parameter_count=100, parameter_bytes=400)
                      for mode in ('raw_crop', 'gray_world', 'raw_pair', 'rgb_relative', 'log_relative')])
    return pilot, files, cpu, sizes


def run(args, **kw):
    pilot, files, cpu, sizes = args
    return assess_readiness(pilot, files, cpu, image_sizes=sizes, manifest_sha256='a' * 64,
                            software_checks_passed=True, **kw)


def edit(path, fn):
    d = json.loads(path.read_text()); fn(d); path.write_text(json.dumps(d))


def test_missing_humans_block_without_creating_files(tmp_path):
    args = fixture(tmp_path)
    r = assess_readiness(args[0], [], args[2], image_sizes=args[3], manifest_sha256='a' * 64)
    assert not r['pilot_gate_passed'] and not r['training_screen_ready']
    assert 'two_annotators_required' in r['blockers']
    assert not r['full_study_ready'] and not r['paid_run_ready']


def test_complete_pilot_allows_preparation_not_training_or_paid_launch(tmp_path):
    r = run(fixture(tmp_path))
    assert r['pilot_gate_passed']
    assert r['source_screen_preparation_ready']
    assert not r['training_screen_ready'] and not r['full_study_ready'] and not r['paid_run_ready']
    assert r['availability_agreement'] == 1
    assert r['annotators']['person-a']['classes']['early_blight']['usable_rate'] == 1
    assert 'human_identity_not_independently_verified' in r['limitations']


def test_none_uncertain_all_count_in_denominator(tmp_path):
    args = fixture(tmp_path)
    def alter(d):
        for row in d['annotations'][:5]:
            row.update(reference_status='uncertain', concern_box=None, reference_box=None)
    edit(args[1][0], alter)
    r = run(args)
    assert not r['pilot_gate_passed']
    c = r['annotators']['person-a']['classes']['early_blight']
    assert c['usable_rate'] == .75 and c['uncertain'] == 5 and c['n_images'] == 20


def test_shared_uncertain_not_counted_as_agreement(tmp_path):
    args = fixture(tmp_path)
    def alter(d):
        for row in d['annotations'][:13]:
            row.update(reference_status='uncertain', concern_box=None, reference_box=None)
    for p in args[1]: edit(p, alter)
    r = run(args)
    assert r['availability_agreement'] == pytest.approx(47 / 60)
    assert not r['pilot_gate_passed']


@pytest.mark.parametrize('change', ['incomplete', 'duplicate', 'extra', 'unconfirmed', 'same_person', 'overlap', 'tiny', 'fruit', 'time'])
def test_annotation_failures_cannot_pass(tmp_path, change):
    args = fixture(tmp_path)
    def alter(d):
        if change == 'incomplete': d['annotations'].pop()
        if change == 'duplicate': d['annotations'].append(d['annotations'][0])
        if change == 'extra': d['annotations'][0]['image_id'] = 'outsider'
        if change == 'unconfirmed': d['annotations'][0]['human_confirmed'] = False
        if change == 'same_person':
            d['annotator_id'] = 'person-b'
            for row in d['annotations']: row['annotator_id'] = 'person-b'
        if change == 'overlap': d['annotations'][0]['reference_box'] = [0, 0, .3, .3]
        if change == 'tiny': d['annotations'][0]['reference_box'] = [.9, .9, .91, .91]
        if change == 'fruit': d['annotations'][0]['organ_target'] = 'fruit'
        if change == 'time': d['annotations'][0]['elapsed_seconds'] = float('nan')
    edit(args[1][0], alter)
    r = run(args)
    assert not r['pilot_gate_passed'] and r['blockers']


@pytest.mark.parametrize('change', ['slow', 'ram', 'gpu', 'mode', 'nan', 'trained'])
def test_cpu_gates_fail_closed(tmp_path, change):
    args = fixture(tmp_path); cpu = args[2]
    if change == 'slow': cpu['modes'][0]['warm_p95_seconds'] = 2.01
    if change == 'ram': cpu['peak_rss_bytes'] = 2**31 + 1
    if change == 'gpu': cpu['device'] = 'cuda'
    if change == 'mode': cpu['modes'].pop()
    if change == 'nan': cpu['modes'][0]['warm_p95_seconds'] = float('nan')
    if change == 'trained': cpu['trained'] = 'false'
    assert not run(args)['pilot_gate_passed']


def test_pilot_external_or_unbalanced_refuses(tmp_path):
    args = fixture(tmp_path)
    args[0]['items'][0]['split'] = 'external'
    with pytest.raises(ValueError): run(args)


def test_inputs_are_not_mutated(tmp_path):
    args = fixture(tmp_path); before = copy.deepcopy(args[0])
    run(args)
    assert args[0] == before


def test_wrong_pilot_digest_refuses(tmp_path):
    args = fixture(tmp_path)
    edit(args[1][0], lambda d: d.update(manifest_sha256='b' * 64))
    assert not run(args)['pilot_gate_passed']


def test_cpu_forged_summary_cannot_hide_slow_raw_samples(tmp_path):
    args = fixture(tmp_path)
    args[2]['modes'][0]['warm_seconds'] = [3., 4.]
    assert not run(args)['pilot_gate_passed']


def test_readiness_cli_missing_annotations_has_machine_readable_blockers(tmp_path, monkeypatch, capsys):
    from experiments.leaf_reference import data, readiness
    args = fixture(tmp_path)
    path = tmp_path / 'pilot.json'; path.write_text(json.dumps(args[0]))
    monkeypatch.setattr(data, 'load_manifest', lambda path: args[0])
    out = tmp_path / 'readiness.json'
    assert readiness.main(['--pilot', str(path), '--output', str(out)]) == 2
    result = json.loads(out.read_text())
    assert 'two_annotators_required' in result['blockers']
    assert result['training_screen_ready'] is False
