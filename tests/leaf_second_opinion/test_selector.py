import pytest


def test_exact_fit_schedule():
    from experiments.leaf_second_opinion.selector import build_fit_schedule
    schedule = build_fit_schedule()
    assert len(schedule) == 252
    assert sum(s.phase == 'tune' for s in schedule) == 216
    assert sum(s.phase == 'refit' for s in schedule) == 36
    for s in schedule:
        assert s.held_fold not in s.fit_folds
        assert s.validation_fold not in s.fit_folds


def test_scaling_image_equal_and_binary_preserved():
    from experiments.leaf_second_opinion.selector import fit_scaler
    scale = fit_scaler(((0.,0.,2.),(2.,1.,2.)), (1,))
    assert scale.mean == (1.,0.,2.)
    assert scale.transform((3.,1.,2.)) == (2.,1.,0.)


def test_validation_group_source_weight_not_image_or_class():
    from experiments.leaf_second_opinion.selector import validation_loss, choose_c
    # g1 mean=2, g2=8 -> source1=5; source2=1; overall=3.
    assert validation_loss((1.,3.,8.,1.), ('g1','g1','g2','g3'), ('a','a','a','b')) == 3
    assert choose_c({.1: .5+5e-13, 1.: .5, 10.: .6}) == .1


def test_constant_fit_and_nonconvergence():
    from experiments.leaf_second_opinion.selector import fit_binary
    assert fit_binary(((0.,),(1.,)),(1,1),.1).predict(((99.,),)) == (1.,)
    def bad_factory(**kwargs):
        class Bad:
            def fit(self,x,y):
                self.n_iter_ = [1000]
                return self
        return Bad()
    with pytest.raises(ValueError, match='converg'):
        fit_binary(((0.,),(1.,)),(0,1),.1, factory=bad_factory)


def test_complete_synthetic_fit_manifests_and_repeatability():
    from generated import tiny_rows
    from experiments.leaf_second_opinion.selector import fit_selectors
    result = fit_selectors(tiny_rows())
    assert len(result.fits) == 252
    assert len({f['fit_id'] for f in result.fits}) == 252
    assert len(result.scores) == 36*4
    assert result == fit_selectors(tiny_rows())
    for fit in result.fits:
        assert not set(fit['fit_ids']) & set(fit['evaluation_ids'])
        assert fit['cached_ancestry_leakage'] is True
        assert fit['fit_weighting'] == 'equal_image'
        assert fit['versions']['scikit-learn']
        assert len(fit['fit_input_sha256']) == 64


def test_fit_local_scaler_and_equal_direction_choice():
    from generated import tiny_rows
    from experiments.leaf_second_opinion.selector import fit_selectors, choose_c
    from experiments.leaf_second_opinion.features import binary_columns
    rows = tiny_rows()
    by_id = {r.image_id:r for r in rows}
    result = fit_selectors(rows)
    for fit in result.fits:
        x = [by_id[i].vector(fit['feature_set']) for i in fit['fit_ids']]
        for j,mean in enumerate(fit['mean']):
            assert mean == pytest.approx(0 if j in binary_columns(fit['feature_set']) else sum(v[j] for v in x)/len(x))
        if fit['phase'] == 'refit':
            tuned = [f for f in result.fits if f['phase']=='tune' and
                     (f['held_fold'],f['target'],f['feature_set']) == (fit['held_fold'],fit['target'],fit['feature_set'])]
            losses = {c:sum(f['validation_loss'] for f in tuned if f['c']==c)/2 for c in (.1,1.,10.)}
            assert fit['c'] == choose_c(losses)


def test_cumulative_deadline_stops_before_fit():
    from generated import tiny_rows
    from experiments.leaf_second_opinion.selector import fit_selectors
    with pytest.raises(ValueError, match='deadline'):
        fit_selectors(tiny_rows(),deadline=0,clock=lambda: 1.)


def test_parent_fit_hooks_include_constant_slots():
    from dataclasses import replace
    from generated import tiny_rows
    from experiments.leaf_second_opinion.selector import fit_selectors
    events=[]
    rows=tuple(replace(r,targets=(0,0,0)) for r in tiny_rows())
    result=fit_selectors(rows,reserve_fit=lambda i:events.append(('reserve',i)),
                         finish_fit=lambda i,d:events.append(('finish',i,d)))
    assert len(events)==504 and len({e[1] for e in events})==252
    for n,fit in enumerate(result.fits):
        assert events[2*n]==('reserve',fit['fit_id'])
        assert events[2*n+1][0:2]==('finish',fit['fit_id'])
