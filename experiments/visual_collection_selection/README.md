# Prospective collection-study foundation

Pure Python 3.11 protocol and metrics for the corrected 2 October 2026
specialist-guided collections plan. No image/model/runtime/worker/file reader is
loaded. Member A owns feature production, pool construction and all selectors;
this package does not implement or modify them.

## Contract, not executed research

`draft_protocol()` returns an independent editable draft: 12 exact families,
two text tasks plus one image task per family (36), development F01/F05/F09
(9 tasks), nine evaluation families (27), exact visible axes and eight C0–C7
recipes. It includes M=60/K=12/k<=8, two views, tuning/threshold/bootstrap choices
and proposed resource ceilings. C4 and C5 share the stable kernel and two-view
disagreement; C4 alone omits the multiplicative stability gate. C6 replaces
adapted features with corresponding initialization; C7 averages original kernels.
These are recipe identities, not novelty/effectiveness claims.

`validate_protocol(protocol, *, authenticate=None)` never returns frozen. Draft
absence is explicit. `ready_for_freeze` requires two distinct actual human rater
records, a pre-output reviewed appearance manual, authenticated source580
membership and twelve pre-output image anchors bound to the exact first text
query, source content/group and those raters. `authenticate(ref)` is injected:
it must verify genuine retained bytes against `record_ref`/`sha256` and return
that record. The foundation performs no file I/O and does not certify a caller's
human assertion. Main must admit actual provenance/participation; generated
test records are never human evidence.

For each anchor both reviewers supply independent boolean eligibility decisions
over the complete lexicographically ordered admitted-ID prefix through the
chosen item. The chosen item must be the first jointly eligible item. A complete
580-item record also works, but full-gallery judgments for every family are NOT
required: no skipped earlier IDs may hide an eligible anchor. No eligible anchor
means resolve the family before freeze, not a post-output replacement. The image
task references its family anchor record; its query pixels are not in this draft.
Readiness does not grant feature smoke, scientific execution, consent, institutional
approval, novelty certification or candidate promotion.

## Exact selector and scorer seam

Members have exactly `item_id`, `image_sha256`, `group_id`, matching Member A;
no broad `id` alias. The source-only research pool requires known nonempty groups,
unlike the generic app's possible unknown groups. `validate_pool` checks collapsed
content/groups, M<=60 and optional image-query self/content/group exclusions;
it never ranks/collapses features. Source gallery records may contain known
duplicates; only the task pool must have one representative per content/group.

`score_task(pool_members, selected_ids, ratings, axes, *, failed=False,
query_identity=None) -> TaskScore` uses exact relevance 0/1/2 and visible-category
records, never disease truth. Every pool item's relevance and both required axes
must be judged. `not_judged`/absent records are incomplete, not zeros. A selector
failure/empty set scores zero precision and zero coverage where its reference
denominator is defined; undefined axes stay null for every method. Missing slots
count zero in P@12. Partial relevance is reported separately. Coverage averages
the nonempty axes' fractions of pool-relevant, non-unclear values represented by
selected relevant items; neither empty axis is a negative score or library recall.

`score_selection(feature_pool, selector_snapshot, ratings, axes, *,
query_identity=None)` consumes A's public automatic metadata without reading
feature values. It binds pool/rank/query/source/index/selected identities, exact
requested/returned/shortage counts and C0–C7. Manual edits, ineligible snapshots
and nonempty locks/exclusions refuse. Automatic selected IDs must agree exactly.

Immutable `TaskScore` validates count/precision/coverage equations. Its canonical
raw `judgments_sha256` binds all pool ratings (including unselected items), axes
and pool identity, but NOT method/selection. Across methods a rater must use the
same raw judgments; both raters must use the same task pool. The two raters may
disagree: hashes are NOT forced equal across raters. The future runner must retain
and authenticate those raw judgments; a derived digest is not human testimony.

## Equal estimators, tuning and uncertainty

`aggregate_comparison(protocol, left, right, *, split='evaluation')` consumes
`{reviewer_id: {task_id: TaskScore}}` for the same two reviewers. It rejects pool,
axis, reference-denominator and raw-judgment drift. Precision uses all 27 planned
tasks (9 on development). D is condition-independent: coverage defined for both
reviewers from complete common-pool judgments, never selected-set outcomes.
Paired differences average tasks equally, then reviewers equally. Missing human
ratings return incomplete/null. Report D/exclusions/family support. Positive
coverage completeness requires |D|>=20 and support in every evaluation family.
The future judging harness must publish D before selection unmasking and verify
every condition against the same retained judgments, not choose a favourable D.

`choose_mmr(protocol, baseline, {0.5: scores, 0.7: scores, 0.9: scores})` uses only
development tasks, the same D_dev and both reviewers. Keep variants no worse than
-0.02 precision relative to C0, maximize coverage then precision, break exact
ties by 0.7/0.9/0.5. No eligible variant or wholly undefined development coverage
uses disclosed 0.9 fallback. Missing judgments block tuning, never trigger fallback.

`family_bootstrap(protocol, left, right)` uses Python3.11
`random.Random(20261002).choices`, 10,000 nine-family draws, lexical family order,
carrying all three tasks/two raters/failures/undefined flags with multiplicity.
It recomputes the same equal-task/equal-reviewer differences. Linear quantiles
interpolate at (N-1)*p. No-defined-task draws remain null without redraw; any null
disables the coverage interval/adoption interval gate. This gate alone never
means adoption: practical gains, both raters, C3/C4/C6 attribution and genuine
human/evidence/resource admission still apply. Intervals are conditional fixed-
gallery/features/queries/two-rater exploratory pointwise intervals, not rater or
image-population/generalization/training/tuning uncertainty.

Only generated numeric/metadata fixtures currently exist. No actual gallery,
anchor, rater, panel, feature smoke, study result, usability or novelty is claimed.
The image-only auxiliary is not included in these primary coverage metrics; its
original-view whole-gallery precision/descriptive analysis is a later runner seam.

Focused verification from W (P is the existing approved Python3.11 interpreter):

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:src P -B -m pytest tests/experiments/test_visual_collection_selection.py -q -p no:cacheprovider
```

No installs, model calls, new images, user study or full-suite replay are required.
