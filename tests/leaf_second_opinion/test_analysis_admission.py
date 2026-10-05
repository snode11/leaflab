from dataclasses import replace
import pytest


def trusted_native_exchange():
    """Generated metadata at the trusted verifier seam, not native authority."""
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.admission import REAL_SOURCE, REAL_RECEIPTS, REAL_CHECKPOINTS, REAL_PREPARED, REAL_AUTHORITY
    from experiments.leaf_second_opinion.contracts import canonical_bytes, sha
    a, c = generated_collection()
    names = ('source','compact_0','compact_1','compact_2','dino_0','dino_1','dino_2','prepared','authority')
    bindings = tuple(zip(names,(REAL_SOURCE,*REAL_RECEIPTS,REAL_PREPARED,REAL_AUTHORITY)))
    states = tuple(replace(s,checkpoint_sha256=p) for s,p in zip(a.fold_states,REAL_CHECKPOINTS))
    a = replace(a,synthetic=False,bindings=bindings,fold_states=states,admission_sha256='')
    a = replace(a,admission_sha256=sha(canonical_bytes(a)))
    checkpoints = {(s.model,s.fold):s.checkpoint_sha256 for s in states}
    rows = tuple(replace(r,synthetic=False,admission_sha256=a.admission_sha256,
                 checkpoint_sha256=None if r.key.model=='qwen' else checkpoints[r.key.model,r.key.fold]) for r in c.attempts)
    loads = tuple(replace(r,checkpoint_sha256=None if r.model=='qwen' else checkpoints[r.model,r.fold]) for r in c.loads)
    return a,replace(c,attempts=rows,loads=loads,bindings=bindings)


def test_nine_named_native_pins():
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    a,c = trusted_native_exchange()
    assert len(admit_collection(a,c).production)==6380


@pytest.mark.parametrize('change',['missing','renamed','swapped','changed'])
def test_native_prepared_authority_pins_cannot_be_dropped(change):
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.contracts import sha,canonical_bytes
    a,c = trusted_native_exchange()
    pairs=list(a.bindings)
    if change=='missing': pairs.pop()
    if change=='renamed': pairs[-1]=('renamed',pairs[-1][1])
    if change=='swapped': pairs[-1],pairs[-2]=pairs[-2],pairs[-1]
    if change=='changed': pairs[-1]=('authority','0'*64)
    a=replace(a,bindings=tuple(pairs),admission_sha256='')
    a=replace(a,admission_sha256=sha(canonical_bytes(a)))
    with pytest.raises(ValueError,match='real authority'):
        admit_collection(a,replace(c,bindings=a.bindings))


def test_generated_exact_exchange():
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.features import build_feature_rows
    a,c = generated_collection()
    data = admit_collection(a,c)
    assert len(data.production) == 6380 and len(data.cold) == 9
    assert len(c.loads) == 16
    assert len(build_feature_rows(data)) == 580


@pytest.mark.parametrize('mutation', ['missing','duplicate','unknown','interrupted','specialist_failure','binding','group','rgb','load'])
def test_fail_closed_exchange(mutation):
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    a,c = generated_collection()
    rows = list(c.attempts)
    if mutation == 'missing': rows.pop()
    elif mutation == 'duplicate': rows[-1] = rows[0]
    elif mutation == 'unknown': rows[-1] = replace(rows[-1],status='unknown',error_code='worker_exit',predicted_label=None)
    elif mutation == 'interrupted': rows[-1] = replace(rows[-1],worker_reaped=False)
    elif mutation == 'specialist_failure': rows[0] = replace(rows[0],status='failed',error_code='prediction_failed',probabilities=None,predicted_label=None)
    elif mutation == 'binding': rows[0] = replace(rows[0],profile_sha256='a'*64)
    elif mutation == 'group': rows[0] = replace(rows[0],group_id='changed')
    elif mutation == 'rgb': rows[1] = replace(rows[1],view=dict(rows[1].view,rgb_sha256='a'*64))
    elif mutation == 'load': c = replace(c,loads=c.loads[:-1])
    with pytest.raises(ValueError):
        admit_collection(a,replace(c,attempts=tuple(rows)))


@pytest.mark.parametrize('status', ['invalid','failed'])
def test_qwen_terminal_retained(status):
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.features import build_feature_rows
    a,c = generated_collection()
    index = next(i for i,r in enumerate(c.attempts) if r.key.model == 'qwen' and r.key.purpose == 'production')
    row = c.attempts[index]
    updated = replace(row,status=status,error_code='invalid_output' if status == 'invalid' else 'prediction_failed',
                      raw_text=' invalid ' if status == 'invalid' else None,predicted_label=None)
    attempts = list(c.attempts); attempts[index] = updated
    rows = build_feature_rows(admit_collection(a,replace(c,attempts=tuple(attempts))))
    assert len(rows) == 580
    assert rows[0].targets[:2] == (0,0)


def test_cross_specialist_view_identity_refuses():
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    a,c = generated_collection()
    index = next(i for i,r in enumerate(c.attempts) if r.key.model=='dino' and r.key.view=='darker')
    rows = list(c.attempts)
    rows[index] = replace(rows[index],view=dict(rows[index].view,encoded_sha256='e'*64))
    with pytest.raises(ValueError,match='view identity'):
        admit_collection(a,replace(c,attempts=tuple(rows)))


@pytest.mark.parametrize('events', [({'attempt_id':'a'*64,'write_seconds':0.},),
                                   ({'attempt_id':'a'*64,'write_seconds':True},)])
def test_invalid_timing_event_refuses(events):
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    a,c = generated_collection()
    with pytest.raises(ValueError):
        admit_collection(a,replace(c,timing_events=events))


def test_relabelled_synthetic_authority_is_not_real():
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.contracts import canonical_bytes, sha
    a,c = generated_collection()
    a = replace(a,synthetic=False,admission_sha256='')
    a = replace(a,admission_sha256=sha(canonical_bytes(a)))
    rows = tuple(replace(r,synthetic=False,admission_sha256=a.admission_sha256) for r in c.attempts)
    with pytest.raises(ValueError,match='real authority'):
        admit_collection(a,replace(c,attempts=rows))


@pytest.mark.parametrize('purpose', ['production', 'cold'])
@pytest.mark.parametrize('defect', ['preparation', 'missing_view', 'integrity', 'unknown',
                                   'digest', 'recipe', 'malformed_mapping', 'malformed_text'])
def test_qwen_failure_boundary_refuses(purpose, defect):
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    a, c = generated_collection()
    index = next(i for i, r in enumerate(c.attempts)
                 if r.key.model == 'qwen' and r.key.purpose == purpose)
    row = replace(c.attempts[index], status='failed', error_code='prediction_failed',
                  predicted_label=None, raw_text=None)
    if defect == 'preparation':
        row = replace(row, error_code='preparation_failed', view=None)
    elif defect == 'missing_view':
        row = replace(row, view=None)
    elif defect == 'integrity':
        row = replace(row, error_code='identity_mismatch')
    elif defect == 'unknown':
        row = replace(row, status='unknown', error_code='worker_exit')
    elif defect == 'digest':
        row = replace(row, view=dict(row.view, rgb_sha256='e'*64))
    elif defect == 'recipe':
        row = replace(row, view=dict(row.view, parameters={'factor': .85}))
    elif defect == 'malformed_mapping':
        row = replace(row, raw_text={})
    elif defect == 'malformed_text':
        row = replace(row, raw_text='silently converted malformed response')
    rows = list(c.attempts)
    rows[index] = row
    with pytest.raises(ValueError):
        admit_collection(a, replace(c, attempts=tuple(rows)))


@pytest.mark.parametrize('purpose', ['production', 'cold'])
@pytest.mark.parametrize('status', ['failed', 'invalid'])
def test_bound_terminal_failure_and_exact_invalid_text_preserved(purpose, status):
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.features import build_feature_rows
    a, c = generated_collection()
    index = next(i for i, r in enumerate(c.attempts)
                 if r.key.model == 'qwen' and r.key.purpose == purpose)
    raw = ' early_blight\n' if status == 'invalid' else None
    row = replace(c.attempts[index], status=status,
                  error_code='invalid_output' if status == 'invalid' else 'prediction_failed',
                  predicted_label=None, raw_text=raw)
    rows = list(c.attempts)
    rows[index] = row
    data = admit_collection(a, replace(c, attempts=tuple(rows)))
    retained = next(r for r in data.production + data.cold if r.attempt_id == row.attempt_id)
    assert retained.raw_text == raw and retained.view == row.view
    assert len(build_feature_rows(data)) == 580
    if purpose == 'production':
        assert next(r for r in build_feature_rows(data) if r.image_id == row.key.image_id).targets[:2] == (0, 0)


class _BoundaryAdapter:
    def __init__(self, defect):
        self.defect = defect

    def predict(self, data):
        return {'missing': {}, 'extra': {'raw_text': 'early_blight', 'extra': 1},
                'not_dict': [], 'not_string': {'raw_text': 1}}[self.defect]

    def close(self):
        pass


class _BoundaryFactory:
    def __init__(self, defect):
        self.defect = defect

    def __call__(self, spec):
        return _BoundaryAdapter(self.defect)


class _BoundaryDispatch:
    def __init__(self, view, defect):
        self.view = view
        self.defect = defect

    def __call__(self, key):
        from experiments.leaf_second_opinion.contracts import CollectionError
        if self.defect in ('source_digest', 'source_recipe'):
            raise CollectionError('generated ' + self.defect + ' mismatch')
        return {'data': b'generated-numerical-boundary-only', 'view': self.view}


@pytest.mark.parametrize('purpose', ['production', 'cold'])
@pytest.mark.parametrize('defect', ['missing', 'extra', 'not_dict', 'not_string', 'source_digest', 'source_recipe'])
def test_corrected_worker_journal_exchange_is_incomplete(tmp_path, purpose, defect):
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.analysis_admission import admit_collection
    from experiments.leaf_second_opinion.contracts import SessionSpec, Limits, plain
    from experiments.leaf_second_opinion.journal import CollectionJournal
    from experiments.leaf_second_opinion.lifecycle import run_session
    a, c = generated_collection()
    row = next(r for r in c.attempts if r.key.model == 'qwen' and r.key.purpose == purpose)
    spec = SessionSpec(purpose, 'qwen', None, (row.key,))
    with CollectionJournal.create(tmp_path/'boundary', a, Limits()) as journal:
        run_session(spec, dispatch=_BoundaryDispatch(plain(row.view), defect),
                    process_factory=_BoundaryFactory(defect), journal=journal)
        result = journal.publish()
    assert result.status == 'partial'
    assert result.attempts[0].status == 'unknown'
    with pytest.raises(ValueError, match='incomplete'):
        admit_collection(a, result)
