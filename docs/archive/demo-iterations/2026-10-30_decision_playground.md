# Decision Playground & Challenge Extension Iteration Logs (30 October 2026)

Consolidated candidate, review, comparison, extension, team-run, and release documents from the 30 October 2026 Decision Playground iteration.

Merged from **6** original documents (full text preserved losslessly).

## Contents

- [DECISION_PLAYGROUND_20261030.md — Decision Playground — independent working candidate](#decision_playground_20261030md-decision-playground-independent-working-candidate)
- [DECISION_PLAYGROUND_COMPARE_20261030.md — Comparing Main's candidate with the external expert](#decision_playground_compare_20261030md-comparing-mains-candidate-with-the-external-expert)
- [DECISION_PLAYGROUND_REVIEW_20261030.md — Decision Playground: combined independent review](#decision_playground_review_20261030md-decision-playground-combined-independent-review)
- [CHALLENGE_EXTENSION_20261030.md — Decision Playground — keep and extend](#challenge_extension_20261030md-decision-playground-keep-and-extend)
- [DECISION_PLAYGROUND_TEAM.md — Run the extended Decision Playground](#decision_playground_teammd-run-the-extended-decision-playground)
- [DECISION_PLAYGROUND_RELEASE.md — LeafLab Decision Playground — team review](#decision_playground_releasemd-leaflab-decision-playground-team-review)

---

## DECISION_PLAYGROUND_20261030.md — Decision Playground — independent working candidate

> Original path: `docs/DECISION_PLAYGROUND_20261030.md`

## Decision Playground — independent working candidate

30 October 2026. Main's candidate for comparison with the user's external
expert. This is separate from the existing demo and editable presentation.

### Open it

[Open the Decision Playground](http://127.0.0.1:61428/).

It starts with Flowers, deliberately keeping one task in the main workbench.
The original application still opens Tomato and retains all earlier tools.
Nothing here replaces that app, changes the expert commission or edits the PPT.

The primary interaction is an image/decision bench, not a sequence of slides:

1. Click the photograph to unfold its ten actual captured inputs. Select a
   detail to see its exact pixels and original-photo bounds.
2. Move the persistent whole/detail balance. Both students' class scores,
   leading labels and score competition update from precise arithmetic.
3. Find the next actual leading-class boundary, or click a winner region.
   Restore the real 50/50 model outputs at any time.
4. Try the permanently available regression photograph. Keep observations,
   restore their exact photo/mix/capture state and export bound values.

At 50/50 the cards show actual recorded final outputs. Every other setting is
explicitly a **what-if calculation on recorded branch probabilities**, not
new inference, retraining, validated tuning or a promoted model improvement.
Selecting a tile changes the displayed pixels/geometry; no per-tile score or
attention explanation is fabricated. Training-reference class photos are
labelled examples, not retrieved neighbours or explanations of the prediction.

### What this candidate demonstrates

The full photograph and pooled details can disagree. One fixed combination
can overturn a correct whole-view answer. Changing the learned teaching recipe
and changing a score mixture are different operations; this tool keeps those
distinctions visible. It also makes score margin and stable mistakes inspectable
without claiming that a slider fixes recognition across the dataset.

For photograph 74, A's calculated leading class changes at approximately
52.434% whole contribution. The just-across state has only a 0.0470 percentage-
point lead, explicitly labelled near-tie. B's corresponding boundary is around
22.441%. For photograph 4, B has no further leading-class change toward the whole
view from 50/50; it remains a valid unfavorable result rather than a forced win.
These are computations on two intentionally selected, previously examined
examples—not accuracy estimates, crop truth or a demonstrated new algorithm.

The optional research panel separately retains the actual three-fit study:
86.82% versus 91.21% mean macro recall, independently rounded +4.40 pp, 6,149 official
test photographs, 102 classes, three separately fitted seeds, conditional 98.75%
interval [3.6805, 5.1030] pp, 1,182 corrections and 417 regressions across 18,447 seed–
photograph comparisons. Its values come from the bound retained data.

### Engineering, sources and size

Source-only code: `apps/decision-playground/`,
`tools/serve_decision_playground.py`, and
`tests/presentation/test_decision_playground.py`.

The server reads the existing verified expert ZIP directly. It does not expand
or duplicate photographs, responses, model weights or datasets. The original
byte-verified ten-view adapter checks SHA, input/request/checkpoint identity,
all 102-class vectors, logits/probabilities, fixed fusion and all ten captures.
The original source photograph additionally passes a browser SHA/dimension/decode
gate before its matching scores become ready. Selected capture previews are
hidden while decoding and guarded against obsolete selections.
The candidate adds pure mixture/envelope/geometry/export functions, not an ML
runtime. Unknown routes, external Hosts and all write methods are refused.

To run from this checkout, with an existing copy of the expert ZIP:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B tools/serve_decision_playground.py --archive /absolute/path/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip
```

The listener chooses a loopback port unless `--port` is supplied. Current
Main-owned listener 61428/PID17787, session83511. No old app listener was restarted.
Two prior prototype listeners were stopped after exact identity checking when
local source routes were added. Those were this candidate's development
servers only, never a model or rented instance.

16 MiB additional-write admission passed before implementation, including small
screenshots/export; no assets or dependencies were downloaded. Current QA is a
few MiB outside Git, not another expanded preservation tree. Source/fonts/assets
are reused in place. No commit, push, provider action or external upload.

### Actual tests and browser checks

Main operated owned Ego35/p1; p2 was only a controlled fault fixture. Completion
kept only p1 for the user and closed the fixture; no operation after finish.
User-owned
demo tabs/workspaces were not claimed, navigated, refreshed or closed.

- 25 focused Node checks cover 102-vector arithmetic, normalization/refusal,
  stable ties, true upper-envelope regions, independent interior winner checks,
  turn/no-turn, frozen versus custom modes, exact capture geometry, bound export,
  102-row identity/escaping, direct-photo operation, reserved dock space,
  photo hash/decode admission, and correct exact-versus-numerical-tie wording.
- 17 Python checks cover source whitelist, path traversal/unknown routes,
  loopback Host restrictions, write refusal and manifest-reader delegation.
  The final proportional Python run also included the 18 unchanged expert-packet
  regression checks: 35 passed. No unchanged React/ML suite rerun is inferred.
  New behavior and repairs were observed failing before their implementations.
- Actual pointer mixing at 88.7433477404369% whole returned the same leading
  classes and scores as an independent direct calculation on the saved vectors.
  Whole-only and details-only keyboard endpoints work; tile-arrow selection,
  original-photo activation, reset, boundary jump and no-turn were operated.
- Both photographs and their failure/success badges remain available. Restoring
  observation 1 recovered photograph 74, capture 3 and exact weight
  `0.5245883114191787`, still labelled counterfactual.
- All 102 rows were actually opened. The research panel displayed source-bound
  means, difference, interval and gains/harms. Native dialog Escape/return works.
- A real browser-generated observation export contains 2 observations /20,358
  bytes. Independent source/request/checkpoint checks and 408 scalar comparisons
  passed with maximum absolute difference 0. SHA256
  `420025d0a1ca43ff71e03cc124ac2612e2a88237cdb92a5303319252487abe50`.
- Final operated Fetch API trace logged five GETs (data, both source photos and
  both receipts), zero writes and zero runtime errors. Ordinary DOM image/font
  loads are separate from that fetch instrumentation; no total-request count
  is inferred. Both source images were hash-checked and decoded before ready.
- A controlled 503 receipt fixture displayed no substitute result and Retry
  recovered the same photograph. A held photograph4 response was released after
  switching back to74; after its digest completed,74 and its own source/output
  remained selected. These were injected browser fixtures, not real model or
  service incidents. No native call was issued.
- The review's delayed/failed-photo cases were actually exercised after repair:
  while photo 4 was held, no cards appeared and the previous source image stayed
  hidden; its receipt was not requested early. Release admitted the matching
  667×500 pixels. Image failure remained neutral; Retry recovered photo 4.
  Rapid 74→4→74 with late photo/receipt completion preserved photo 74, its source
  URL and its own A/B winners. A held detail-1 preview stayed hidden; selecting
  detail 2 then releasing detail 1 preserved detail 2's displayed pixels/caption.
- Reduced motion had zero running animations while selection still worked.
  Desktop 1440×900 and 1920×1080 appearances were rendered and inspected. A 720×450
  viewport checks desktop 200%-equivalent reflow, not phone support or native
  browser zoom. The settled scrollport ends above the dock; horizontal overflow
  was absent. Settled reflow measured app bottom = dock top =252px, with an18px
  body floor. Physical projector readability remains human work.

QA files are in
`/Users/virayatta/Library/Application Support/LeafLab-Decision-Playground-20261030`.
Useful captures: `final-1440-opening.png`,
`final-1440-calculated-boundary.png`, `final-1920-recorded.png`,
`final-1920-regression.png`, `desktop-200pct-equivalent-reflow.png`.
Earlier screenshots are development evidence, not a claim of final appearance.

Actual browser checks found and fixed two usability defects: the primary
balance was initially below the fold; a fixed dock then occluded lower controls.
The final layout reserves a separately scrolling viewport above the persistent
dock. Opening the image frames its newly exposed inputs. Important badges and
score labels were enlarged. Motion follows real state changes; no fake scans,
animated score counting, fabricated attention or idle waits.

### Review, attribution and remaining limits

The existing Presentation owner completed the one bounded combined review:
[REVISE C0/I1/M1](2026-10-30_decision_playground.md#decision_playground_review_20261030md--decision-playground-combined-independent-review), frozen to its inspected
snapshot. Main closed I1 with source-photo hash/dimension/decode admission,
latest-generation publication and separately gated capture previews, plus the
slow/failure/stale browser proof above. Main closed M1 by reserving the exact
tie label for actual score equality; the higher-ID tiny-positive-lead generated
fixture now reports a numerical near-tie without changing ranking. Final25 Node
and35 Python checks pass. No second reviewer ACCEPT or human approval is claimed.
No replacement agent or scientific-owner wake. Main owns implementation, tests, actual browser
operation and final integration. Existing team/expert retain source, evidence
and Flowers visual-system authorship. UI/accessibility guidance informed native
controls, explicit focus, readable typography and reduced motion; quantitative
guidance informed common axes, stable class identities and honest scenario labels.
No human aesthetic approval, student contribution, grade or novel result follows.

All 17 protected R6 sources match their frozen size/SHA manifest; composition
SHA remains `f6945e894f9c6007c71796f6058f215050636c4ff72b83dcf5dd5464b4b267d9`.
The original PPTX, scripts and final expert ZIP hashes remain unchanged. Existing
55374,53203 and59043 preview listeners are preserved. This request leaves work
on the existing isolated branch: no merge, commit, push or worktree cleanup.

This is a working **candidate**, not a completed 10–12-minute final demonstration.
The short operator route is in [the comparison guide](2026-10-30_decision_playground.md#decision_playground_compare_20261030md--comparing-mains-candidate-with-the-external-expert).
No long functional-duration claim is inferred from a script or fast automated
walkthrough. The external expert's concept has not arrived, so no comparison
winner is declared. Preserve both alternatives for actual user assessment.

No new training is needed for these bounded retained-data interactions. Fresh
arbitrary-image/crop answers need integration with existing frozen models and
an admitted runtime, not necessarily new training. Validated healthy/background/
unknown rejection, better Tomato field reliability or a new learned selector
would need separately designed model/data evaluation; this prototype does not
repair those deficiencies. No such run is started here.

---

## DECISION_PLAYGROUND_COMPARE_20261030.md — Comparing Main's candidate with the external expert

> Original path: `docs/DECISION_PLAYGROUND_COMPARE_20261030.md`

## Comparing Main's candidate with the external expert

The user wants a stronger image-operated research demonstration, not another
dashboard or presentation. Main's separate candidate is now available; the
expert result remains pending. Do not grade either by screenshots alone.

### A concrete test drive for Main's candidate

Open [Decision Playground](http://127.0.0.1:61428/). This is a short functional
test route, not proof of10–12 minutes of substantive final demonstration.
Explain only what the current operation actually does; do not pad its length.

| Operate | What the audience can see | Easy speaking cue |
|---|---|---|
| Begin with photograph74 at50/50 | Same input; A17 misses, B17 matches the source reference | “The architecture is the same. The earlier teaching differs.” |
| Click the photograph; choose several captured details | Exact captured pixels move into the popout and their original bounds follow | “One overview and nine overlapping details enter both students.” |
| Drag to details-only, then whole-only, then restore50/50 | Two measured branch vectors produce different leaders; the fixed final answers return | “The pooled details can disagree with the whole. These custom mixes are what-if arithmetic.” |
| Use A's right boundary arrow | A's leader changes just beyond52.434% whole; the small margin is explicit | “A small arithmetic change can flip a label. It is not evidence of a better trained model.” |
| Keep that state; switch to photograph4 | The regression is still visible; B can remain wrong across a direction of the balance | “The newer teaching is not better on every photograph.” |
| Keep the regression and restore the first observation | Exact earlier photo, captured region and mix return | “We can compare and revisit the same experiment state.” |
| Open all102 classes or the optional study context | Full score competition, and separate aggregate evidence with gains and harms | “These selected examples explain behavior; the full study estimates performance.” |
| Export | The selected image, request, receipt, checkpoint pins and calculated values stay bound | “This is reproducible arithmetic, not a new benchmark run.” |

### Compare both candidates using the same questions

1. In the first few seconds, can an unfamiliar viewer identify the purpose,
   the operable image/control and the change to watch?
2. After the first result, are there several useful operations with genuine
   consequences? Do they require typing, guessing or following an Inspect tour?
3. Can a presenter challenge a result and show a failure, rather than repeatedly
   revealing favorable saved answers?
4. Does it communicate this project's compact/multi-view/teacher–student
   research and usefulness, rather than become an unrelated AI image toy?
5. Are scientific output, replay, calculated scenario and proposed capability
   visibly distinct? Are controls changing what their labels say they change?
6. Are images, class labels, meaningful score differences and current state
   readable from a presentation distance? Does motion make the operation clearer?
7. Is there evidence of the full functional10–12-minute target and a separate
   five-minute cut, without static slides, artificial waits or a long script
   disguising a short interaction?
8. What actually runs now? What still needs integration, new data or training?
   Are effort, resource/cost, evaluation and fallback requirements explicit?

Main's present strength is inspectable, source-bound direct manipulation and
real decision arithmetic, with both a correction and a harm. Its main limits
are only two full-branch specimens, replay rather than fresh input inference,
and no proven10–12-minute functional depth. Those are not excuses to restrict
the expert to the same feature set. A stronger new concept should win if it
fits the topic and is demonstrably clearer, more useful and more operable.

The existing app/PPT and expert pack remain unchanged. This comparison is for
human concept selection, not scientific approval or automatic integration.

---

## DECISION_PLAYGROUND_REVIEW_20261030.md — Decision Playground: combined independent review

> Original path: `docs/DECISION_PLAYGROUND_REVIEW_20261030.md`

## Decision Playground: combined independent review

30 October 2026. Owner: [Support Supervisor] — Presentation, Demo and Viva. Return to [Main Supervisor] — FYP-1 Integration.

### Outcome

**REVISE — C0 / I1 / M1.** This is a distinct, genuinely computed interaction candidate, not another Next/Inspect slideshow. Recorded-versus-calculated boundaries are substantially clear. Fix one image-readiness gap and one numerical tie-label inconsistency. This does not approve a completed 10–12-minute experience, research improvement, expert comparison or human aesthetic acceptance.

### Scope and evidence

Worktree: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

Read the complete Decision Playground design specification and plan; all six production files in `apps/decision-playground/` (`index.html`, `lab.mjs`, `render.mjs`, `app.mjs`, `playground.css`, `dock.css`); both Node tests; `tools/serve_decision_playground.py`; and `tests/presentation/test_decision_playground.py`. Also inspected the unchanged `apps/presenter/ten-view-data.mjs` adapter to understand receipt/checkpoint/input validation, without changing or re-auditing the protected original implementation.

Viewed these available supplied images in `/Users/virayatta/Library/Application Support/LeafLab-Decision-Playground-20261030/`: `final-1920-recorded.png`, `final-1440-calculated-boundary.png`, `final-1920-regression.png`, and `desktop-200pct-equivalent-reflow.png`. The last is reflow evidence, not my operation or certification of actual browser zoom. Earlier `initial-1440.png`/`dock-1440.png` appearances are not the acceptance baseline.

Fresh offline checks: **19 Node tests passed** across the two files, and **17 Python route tests passed** using the existing `/opt/anaconda3/bin/pytest`, with bytecode/cache disabled. No installation or service start. An additional generated-vector check reproduced M1 below. No actual model output or study result was recomputed. Main's pointer/boundary/restore/export/browser observations and ZIP-byte verification remain Main-owned evidence, not operations performed by this reviewer.

### Preserve these strengths

- `mix` performs normalized linear probability arithmetic; `output` returns the exact retained final vector at precisely 0.5 and validates its agreement with half-plus-half. Custom mixes are separately labelled counterfactual, not trained/evaluated/promoted models.
- The envelope considers all pairwise crossings across 102 classes and retains actual interval winners rather than treating every crossing as an answer change. Next-turn jumps beyond a leading-class boundary, and stable/no-turn outcomes are explicit. Stable class IDs and the shared raw-score axis avoid relabelling or rescaling the competition opportunistically.
- Receipt hashes, input/request identity, checkpoint pins, branch/final consistency and identical A/B captures are checked by the existing adapter. The generation token rejects late receipts for obsolete selections. Preserve these guards while addressing I1.
- Selecting a capture locates recorded bounds and displays its actual input; it does not claim tile scores, attention or lesion localization. Both the correction and unfavorable regression remain immediately selectable. Training examples are labelled as class references, not retrieved evidence.
- The candidate computes changing rankings, regions and source-bound observations rather than merely revealing prepared text. Four observation slots preserve case/mix/capture and both vectors with request/receipt/checkpoint pins; export explicitly records `native_execution:false` and scenario limitations. The current source has a directly operable photograph and keyboard alternatives.
- The final renders retain the Flowers identity and readable leading results. The dock stays available; `ResizeObserver` reserves a separate scrollport rather than covering lower controls. Natural scrolling is appropriate. The study remains separate from the two selected seed-17 photographs and includes uncertainty, denominator and harms.
- Source/specification explicitly leave duration, arbitrary-image inference, new research and human acceptance pending. No unsupported full-functional-duration claim was found. The server limits local source routes and delegates retained assets/API refusals to the existing read-only packet reader; no native runtime is introduced.

### I1 — Confirm the displayed source image before publishing a ready result

**Location:** `apps/decision-playground/app.mjs`, `selectCase`, especially lines 29–49 and the catch at 50–55.

The code assigns the new photograph's `src`, awaits only its receipt, then publishes `state.context`, ready status and both score cards. There is no corresponding image-load/decode/error gate. A cached receipt can resolve before the replacement photograph decodes, briefly pairing the new heading/scores with previously painted pixels. A failed original-image read can also leave an apparently ready arithmetic/export context. The receipt-generation check does not establish what pixels the browser has displayed.

This is a source-level finding, not a browser failure I reproduced. Main should keep the generation guard and confirm the exact selected image has loaded/decoded for that generation before exposing a ready result. On image failure, retain an explicit neutral retry state and do not enable calculation/export for an unconfirmed visual source. Clear partial context/readiness on any admission failure. Selected-capture changes should likewise not leave an old popout presented as the newly selected bounds while decoding.

**Bounded proof:** cached receipt with delayed image, failed image, and rapid A→B→A selection; assert that only the latest confirmed pixels/receipt can become ready. No new model execution or change to the existing adapter is needed.

### M1 — Do not call a merely numerical near-tie an exact lower-ID tie

**Location:** `apps/decision-playground/render.mjs` line 36, compared with `lab.mjs` lines 11–13.

The renderer labels any lead below `1e-8` pp **“Exact tie · lower class ID breaks tie”**, but ranking uses the actual score difference and falls back to class ID only on equality. A valid synthetic vector `[0.5−1e−12, 0.5+1e−12, …zeros]` selects class 1 while displaying that exact/lower-ID claim; its lead is approximately `2e−10` pp. This was reproduced with the current pure functions, not research data.

Keep the arithmetic and recorded winners unchanged. Reserve the exact/lower-ID message for actual equality; use numerical/near-tie wording otherwise. Add this higher-ID, tiny-positive-lead fixture alongside the existing equal-score test.

### Rubric, attribution, limits and handoff

The demo/rubric checklists focused the review on operable depth, truthful scenario labels, source/result identity, understandable failures and evidence scope. Impact: Demo/Implementation Efforts, Presentation, defensible Q&A and reproducibility communication. Credit the existing adapter/records/assets and distinguish Main's prototype implementation from this AI-role review; no human student-authorship, novelty, grade or institutional approval is inferred.

I did not navigate or operate a browser, start/stop a preview, load models, train, call providers, acquire assets, alter the PPT/current app, upload or publish. Frozen research findings and ZIP custody were accepted as supplied, not scientifically or byte-wise revalidated here. Screenshots cannot establish functional, physical-projector or human acceptance.

**Post-snapshot integration note:** Main acknowledged I1 and reports a corrective byte/hash/dimension-bound photo-decoding helper, joint photo/receipt admission, hidden pending pixels and retained generation checks in progress. Main reports the new photo fixtures are currently RED. The 19 Node/17 Python passes above apply to the inspected pre-correction source, not that new helper. Main will record final source/screenshots and bounded closure evidence in `docs/DECISION_PLAYGROUND_20261030.md`. No correction verification or second ACCEPT is claimed by this reviewer; M1 remains recorded for Main's closure as well.

**Files changed:** only this review. **Self-review:** complete requested source/test coverage; final available renders inspected; one code-level admission risk and one reproduced copy defect isolated; calculated scenarios kept separate from evaluated research. **Next handoff:** Main closes I1/M1 with bounded fresh proof and its final browser/source checks, without another routine full review or invented second ACCEPT. Review frozen to the source and images inspected for this candidate.

---

## CHALLENGE_EXTENSION_20261030.md — Decision Playground — keep and extend

> Original path: `docs/CHALLENGE_EXTENSION_20261030.md`

## Decision Playground — keep and extend

30 October 2026. Main's additive response to the user's request to keep the bench
they like and add substantially more meaningful operation, informed by their
external Challenge Studio delivery. This is local implementation, not a new
scientific experiment, a replacement app or a claim of human visual acceptance.

### Open

[Extended Decision Playground](http://127.0.0.1:62906/studio).
Loopback listener62906/PID23591, session59558. `/` still opens the original bench;
`/studio` adds the connected tools. Original candidate61428, original app55374,
prior53203 and enlarged59043 remain available and returned HTTP200 at handoff.
No user-owned browser space was claimed, refreshed, navigated or closed.
Owned Ego36 finished exactly once, retaining only result p2; expert-view p1 and
controlled fixture p3 closed. No browser operation followed finish. Final p2 has
all102 classes/all three fits, motion enabled and2 saved challenges. Its expanded
bench still retains capture3/whole weight0.51 and1 observation underneath.

The bench remains the opening: same photograph, exact captured inputs, continuous
branch balance, actual leader boundaries and the unfavorable example. Its own
observations remain separate and are not cleared by the new tools.

### What was added

#### One mix, two photographs

**Carry the mix to two photos** opens an admitted A17/B17 comparison wall.
The same continuous whole/detail coefficient changes both photos' calculations
together. The two source images and all four leading answers remain visible
together at1440×900. The complete leader regions consider all102 classes.
Actual50/50 is always recoverable; other settings are explicitly what-if
arithmetic on saved branches. Near ties and exact deterministic ties are named.

The correction does not erase the regression: at whole-only, photo74's A and B
both lead with passion flower while photo4's B still leads with great masterwort.
No branch balance repairs photo4's B leading-class mismatch. This concerns those
two saved vectors, not a general model impossibility or accuracy estimate.

#### An image-operated class lens

**Open the102-flower lens** shows102 authentic training-class reference pictures.
They are not missing official-test photographs, retrieved neighbours or attention
maps. Click a class, combine classes, clear the selection, restore all102, or
select the five classes with lower three-fit mean recall. Switch17/29/43/all.
Integer retained counts recalculate the selected cohort's macro recall and four
paired outcome groups immediately. Unique photos and repeated seed–photo outcomes
stay separate. No subset interval, new benchmark or fitted improvement is invented.

The complete-study mean86.82%→91.21%, independently rounded+4.40pp, stays pinned
and cannot change with the selection. Passion flower is only+0.29pp, with28
corrections and26 regressions across693 outcomes/231 distinct test photographs.
The five lower-mean classes together show−2.94pp,7 corrections/17 regressions
across465 outcomes/155 photos. Their seed29 view is+1.05pp and seed43 is−4.90pp;
the UI states that the five-class selection is defined by the three-fit mean.
It does not silently choose a favorable seed as the study result.

A collection is headed by its actual selected classes, not one unrelated focused
photo. Removing a class moves the focused error trail to a remaining member.
Empty selection shows no substitute cohort or old confusion result.

#### Follow real error destinations

For a focused class, the A/B error trails show where its actual retained wrong
answers went, including a count-preserving remainder. Clicking a destination
follows that class and its cohort. The reference pictures illustrate categories;
the counts, not those training photos, come from the official test. Lines express
class/count relationships, not causal pixel importance.

The changed-case ledger includes all1,599 retained B−A correction/regression
records, filtered by selected class, seed and outcome,25 per page. Both gains
and harms remain available. Only exact seed17/photo74 or4 can open the full
branch bench. Other records expose their actual reference-match facts without
inventing their missing photograph, predicted category or other-seed response.

#### Keep and reproduce the investigation

Up to4 immutable wall/lens challenges can be kept, restored and exported.
The original bench's observations are not overwritten. Exports retain IDs,
input/request/receipt/checkpoint bindings, exact coefficients/full vectors, or
class/seed/outcome selection, source hash, integer totals and calculated recall.
A failed current tool cannot prevent export of earlier kept challenges; Retry
remains available. Four occupied slots disable Keep until one is removed.

### Expert review, implementation and source boundaries

Main read the supplied expert's complete pasted response, concept, technical
contracts and build-data source, and operated its standalone HTML: crop editing,
five-frame sweep, carried tray, branch comparison, regression and class view.
The new-pixel operations are real, but their predictions remain unscored.
That is why this extension prioritizes result-backed investigation instead of
transplanting previews and calling them a completed native demo.

The expert, existing team and original photographers retain theme, method,
scientific/data/source and asset credit. Main authored this additive implementation
and its checks. UI/accessibility guidance influenced native controls, readable
figures, bounded dialog layout, focus ownership and reduced motion; it did not
replace the user's Flowers theme with the search tool's unrelated mobile style.

Source code: `apps/decision-playground/studio*`, `study.mjs`, existing shared
receipt-cache/ready exports and active-surface Escape helper, and
`tools/serve_decision_playground.py`. Tests live beside the modules and under
`tests/presentation/test_decision_playground.py`.

The server reads the original verified commission ZIP in place. No archive was
extracted, no asset/model/dataset/cache/dependency downloaded or copied. The
bounded `/study-lens.json` projection validates102 labels, supports, three seed
identities, integer confusion totals/diagonals, recalls and paired differences.
Its canonical source SHA256 is
`2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2`.
Every read uses the existing manifest verification; only local read routes are
enabled and write methods are refused. No native, teacher, optimizer, training
or provider action was issued. A read-only request to the protected original
runtime readiness returned401; no key retry or inference followed. This is not
a verified native-runtime availability result.

### Actual verification

-44 Node checks pass, including original regression tests, precise mixtures,
  ownership/normalization, class aggregation, confusion remainders, source-bound
  ledger selection, copy semantics, failed-tool export and active-surface Escape.
-48 Python checks pass:30 current source/route/projection tests and18 unchanged
  portable-packet regressions. Drift in counts, labels, seeds, paired differences
  or training-reference scope refuses instead of showing plausible results.
- Browser operated pointer balance at73.7203039539059% whole, keyboard endpoints,
  all four simultaneous outputs, all102 classes, each seed, multi-selection,
  class removal, negative/empty/all presets, ledger→exact photo4→resumed lens,
  snapshot restoration, four-slot limit/removal and actual downloads.
- After class2 was added and removed, the remaining passion-flower cohort and
  its error trail both returned to class76. Following the retained Canterbury-
  bells error destination selected Monkshood/class8 and its own trail.
- Native Escape now closes Studio without changing the expanded bench:
  capture3, whole weight0.51 and1 bench observation were preserved, with focus
  returning to the lens launcher. Field arrow→Enter selected class77/Lotus.
- Explicit Reduce motion and emulated system preference each produced0 running
  animations while selection still worked.1440×900 and1920×1080 were rendered
  and inspected.720×450 checks desktop200%-equivalent reflow, not phone support
  or native zoom: no horizontal document overflow, dialog within viewport, and
  scrollport bottom exactly meeting the footer top.
- Held sourcephoto4 displayed no partial wall or substituted scores; closing
  while held and releasing it did not reopen the tool or change the bench.
- Injected study503 stayed neutral. Previously kept wall data still downloaded
  with `current:null`; Retry recovered the same class source and kept the pin.
- Held study data released after switching to the wall did not switch the tool
  or publish a stale class result. Reopening the lens used the same completed
  read once. Fault fixtures are controlled browser tests, not real incidents.
- Normal operated Fetch API instrumentation recorded6 GETs and0 writes/errors;
  ordinary image/font loads are separate from that instrumentation. No claim
  about total network requests or live model throughput is inferred.
- Actual102,023-byte four-challenge export SHA256
  `905273f1f20fa36a8afa6a208b2dba927e7a0302499c159ee8c6775f26bce0bf`:
  independent upstream recomputation verified408 vector entries with maximum
  error0, exact request/input/receipt/checkpoint identity, all lens summaries and
  canonical source hash. The failure-recovery export preserves its earlier pin.
- Four protected PPT/script/composition/commission artifacts and all17 pinned
  original source members retain their hashes. No PPT content was modified.

QA files: `/Users/virayatta/Library/Application Support/LeafLab-Challenge-Extension-20261030`.
Useful final appearances: `wall-final-1440.png`, `lens-final-1440.png`,
`error-trails-final-1920.png`, `full-study-final-1440.png`, and
`desktop-zoom-equivalent.png`. Earlier captures are development history, not
claims of final appearance.16MiB additional-write admission passed; the source
and few-MiB QA are small, not a duplicate preservation tree.

### One independent combined review

Existing Presentation owner`019fcd54-4c7b-7da1-acb1-08202b3e8f60`, requested
6.1SolMax/default tier for the named repeated-delivery/claim-confusion risk.
Turn`01a18b62-9c42-71a2-995e-cc3d96415683`, cursor
`35fd2ee3-9629-4313-98f8-59c497d8a006:16`, frozen REVISE C0/I1/M1.

I1: combined-mode deselection could leave another class's image/error trail
beside the remaining cohort. Main repaired selection ownership, collection
headings and focused-class membership, with RED→GREEN generated and actual
browser/snapshot checks. M1: Escape leaked into the underlying bench. Main
reproduced it and added an active-surface shortcut predicate, RED→GREEN generated
and real expanded-bench checks. No second reviewer ACCEPT is claimed. Review
was source/render/engineering communication, not independent scientific/human
approval. All existing owners are finished/frozen; no replacement team.

### Demonstration route and honest remaining work

An operator can now change a branch explanation, carry it to the unfavorable
photo, challenge the selected example with its full class, compare runs,
follow an error destination and preserve the investigation. These are live
local computations/linked selections, not delayed slides or mandatory typing.

For the five-minute presentation slot, choose a few such questions rather than
tour every control. For an extended review, add class combinations, seed
variation, negative cases, exact-case return and a reproducible exported session.
These are planning routes, not timed human rehearsal or proof of10–12 minutes.
Do not count browser orchestration, file-picker delays or unscored crop previews
as substantial native demonstration time.

No new training is needed for these additions. Fresh predictions for arbitrary
new crops require authorized frozen-runtime integration, preprocessing/output
parity, exact input ownership and target-machine verification. Improved disease
rejection/generalization would need separate evidence, not a UI promise.
Human presentation-length, viewing-distance, projector and concept acceptance
remain open. User can compare this extension with their expert's prototype.
The existing branch/worktree stays as-is: no merge, commit, push, training,
rental, presentation rewrite, automatic promotion or further owner wake queued.

---

## DECISION_PLAYGROUND_TEAM.md — Run the extended Decision Playground

> Original path: `docs/DECISION_PLAYGROUND_TEAM.md`

## Run the extended Decision Playground

30 October 2026. This is the version the user asked us to keep and publish
before making further additions. It is independent of the preserved Tomato /
Flowers unified workbench. No model, training, GPU, npm install or image service
is needed for this retained-results version.

### Get the source and the existing private evidence

Use the existing private repository `oba00/leaflab`, branch
`codex/team-demo-2026-10-26`. Private-repository access is needed for its release
assets too. Do not make the photographs/evidence public or bypass access checks.

The only evidence download is the already-built **44,740,109-byte** canonical
packet. The server reads it directly; do not extract another asset tree.
Reuse an existing exact copy rather than downloading it again.

```sh
git clone --branch codex/team-demo-2026-10-26 https://github.com/oba00/leaflab.git
cd leaflab
python3 -B tools/storage_guard.py --preflight --incoming-bytes 67108864
gh release download decision-playground-2026-10-30 --repo oba00/leaflab \
  --pattern LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --dir outputs/decision-playground-assets
```

Do not clone over an existing checkout. If you already have this branch, update
it in your usual way while preserving local changes. The64MiB write estimate
covers this one download plus small verification/runtime metadata; storage
admission still requires25GiB reserve plus twice the incoming estimate. Test
environments/dependencies need separate admission if you do not already have them.

Verify the packet with your platform's SHA256 utility. On macOS:

```sh
shasum -a 256 outputs/decision-playground-assets/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip
```

Required SHA256:
`3a31c65d8bee3a6ebfce3ef2ef35d2cfef1a6ee479a01c4d6ca827c98639e225`

The private release keeps assets outside Git. It contains the existing curated
reference/evidence packet and presentation context, not model weights, raw
training datasets or experiment caches. Original source/photographer notices
remain applicable. Never force-add it to Git or bypass the storage hooks.

### Run

Python3.11+ is sufficient; this server uses only the standard library. From the
checkout root, choose an unused local port:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B tools/serve_decision_playground.py \
  --archive outputs/decision-playground-assets/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --port 8768
```

Open **http://127.0.0.1:8768/studio** for the extended version.
**http://127.0.0.1:8768/** keeps the original photo bench.
Do not use the owner's machine-specific localhost port as a teammate service.
If the port is occupied, choose another; do not kill an unrelated demo server.

Start with the photo, then use **Carry the mix to two photos** or
**Open the102-flower lens**. The new tools preserve the bench underneath.
The server refuses model-execution requests; new crops are not silently scored
or replaced with saved results. No API key or provider connection is needed.

### Check the implementation

Use your existing Node/Python test environment. Node tests need Node18+; the
Python checks use pytest. They do not load model weights or real tensors.

```sh
node --test apps/decision-playground/tests/*.test.mjs
python3 -B -m pytest tests/presentation/test_decision_playground.py \
  tests/presentation/test_ambitious_expert_packet_20261030.py -q
```

At publication:44 Node and48 Python checks passed. The archive-builder source
is included to support the generated packet checks; teammates do not need to
run the owner-specific packet builder. Do not run it as part of demo setup.

Suggested browser checks:

1. Open the ten actual captures, keep an observation and change the score mix.
2. Apply one mix to correction AND regression; restore actual50/50.
3. Choose a class, combine/remove classes, switch each fitted run and restore
   all102. The full-study anchor must remain fixed.
4. Follow an error destination; check that the selected class and counts agree.
5. Open an available exact seed17 case, then resume the lens. Missing photos
   and other-seed responses must not be invented.
6. Keep/restore/export challenges. Escape must preserve the underlying expanded
   bench and its observations. Reduced motion must preserve the same states.

### What the results mean

Only50/50 is the recorded final score fusion. Other mixtures are what-if
arithmetic, not evaluated model improvements. Class pictures are training
references, not the missing official-test case photographs. Subsets are
post-hoc descriptive views, not new benchmarks; repeated fits are not extra
independent photos. The complete study remains86.82%→91.21% mean macro recall,
independently rounded+4.40pp, with1,182 corrections AND417 regressions.

[Implementation / actual browser checks / limitations](2026-10-30_decision_playground.md#challenge_extension_20261030md--decision-playground--keep-and-extend).
No new training is required for these tools. Fresh arbitrary-crop predictions
still require separately verified existing-runtime integration. Human rehearsal,
projector readability and a completed10-minute native demonstration are not claimed.

---

## DECISION_PLAYGROUND_RELEASE.md — LeafLab Decision Playground — team review

> Original path: `docs/DECISION_PLAYGROUND_RELEASE.md`

## LeafLab Decision Playground — team review

The liked photo bench is preserved. The extended entry adds:

- One score balance across both recorded A17/B17 photographs.
-102 image-led class choices with per-seed/combined descriptive calculations.
- Actual confusion destinations, all1,599 changed-case identities and immutable
  saved challenges/exports.
- Larger comparison results, keyboard ownership and reduced motion.

Read `docs/DECISION_PLAYGROUND_TEAM.md` in the source branch for setup and checks.
Use `/studio` for the extension and `/` for the original bench. No model, GPU,
new training or npm install is needed.44 Node/48 Python checks and actual
browser flow/failure/export/reflow checks passed on the author's environment.

The attached existing evidence packet is44,740,109 bytes, SHA256
`3a31c65d8bee3a6ebfce3ef2ef35d2cfef1a6ee479a01c4d6ca827c98639e225`.
Read it in place; no extraction, duplicate cache or model download is needed.
Photographs and records stay within this private project. Preserve their
notices and do not republish them as unrestricted assets.

Custom score mixtures are arithmetic, not new inference or trained gains.
Class subsets do not replace the complete study. Fresh crop predictions and
human presentation-length/projector acceptance remain separate work.
