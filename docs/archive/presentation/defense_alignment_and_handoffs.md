# Presentation Archive — Defense Alignment, Cues, and Final Handoffs

Presentation alignment notes, selected flower examples, pull-apart cue, math slide rebuild plan, closing slides, upload handoffs, and final PPT/demo review from `docs/presentation/`.

Merged from **9** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/presentation/DEMO_ALIGNMENT_AFTER_PRESENTATION_20261029.md`](#docspresentationdemo_alignment_after_presentation_20261029md)
- [`docs/presentation/LEAFLAB_FINAL_HANDOFF_20261104.md`](#docspresentationleaflab_final_handoff_20261104md)
- [`docs/presentation/LEAFLAB_FINAL_UPLOAD_AUTHOR_20261104.md`](#docspresentationleaflab_final_upload_author_20261104md)
- [`docs/presentation/LEAFLAB_SELECTED_FLOWER_EXAMPLES_20261104.md`](#docspresentationleaflab_selected_flower_examples_20261104md)
- [`docs/presentation/FLOWER_LAB_PULL_APART_CUE_20261105.md`](#docspresentationflower_lab_pull_apart_cue_20261105md)
- [`docs/presentation/PPT_MATH_REBUILD_20261110_PLAN.md`](#docspresentationppt_math_rebuild_20261110_planmd)
- [`docs/presentation/CLOSING_SLIDES_20261111.md`](#docspresentationclosing_slides_20261111md)
- [`docs/presentation/VIRAYATTA_SMOOTH_DEMO_REVISION_20261111.md`](#docspresentationvirayatta_smooth_demo_revision_20261111md)
- [`docs/presentation/WHOLE_PPT_AND_DEMO_REVIEW_20261111.md`](#docspresentationwhole_ppt_and_demo_review_20261111md)

---
## docs/presentation/DEMO_ALIGNMENT_AFTER_PRESENTATION_20261029.md

# Demo alignment after the presentation

**30October — user has now authorized this alignment.** The final fifty-slide
deck and slide41 run sheet govern the current
[additive implementation](../superpowers/specs/2026-10-30-presentation-demo-alignment-design.md).
The earlier task boundary below remains history: the presentation-only turn
did not edit the app. This new task adds saved presentation mode while retaining
the old preview, tools, scientific evidence and finished PPT unchanged.

This is a handoff for the user's next demo-refinement stage. It is not permission
to change the app, run models, collect data, train or rent compute in the current
presentation-only task.

## Presentation contract

Use the same Flowers editorial identity: warm ivory, forest green, lilac for the
teaching comparison, restrained terracotta for changed input and limitations,
large serif headings and authentic photographs. Keep an image-operated workspace,
not thirty-four slides turned into thirty-four app pages. A different slide
typeface need not force a new web-font dependency or an app theme replacement.

The presenter should be able to explain each action in one sentence:

| Stage | Presenter action | What the audience learns |
|---|---|---|
| Tomato original | Show one photo and its actual three-category result | The practical task and the current supported classes |
| Changed view | Submit one explicit crop, or explicitly replay its recorded output | Input changes can change a prediction, without proving improvement |
| Flowers comparison | Give A17 and B17 the same flower photograph | Same student architecture, different earlier training guidance |
| Pull apart | Move Whole / Nine details / Together | Actual input captures and measured branch outputs differ |
| Counterexample | Select the retained regression | A higher average does not help every photograph |
| Complete study | Open the full A/B result, then return | The measured gain comes from the complete evaluation, not selected cases |

The five-minute route has six segments and only 323 spoken words. It leaves
operation/observation time instead of padding with menus. Finish early rather
than add arbitrary clicks. The audience watches the presenter; it need not learn
an evidence-management system. Every visible choice must have a visible effect
or be removed from the primary path.

## Facts that must remain separate

- Flowers official-test A/B evidence: 6,149 photographs, 102 classes, three
  fitted seeds. Mean macro recall 86.8187% / 91.2143%, +4.3956 pp. A17/B17 examples
  are individual fitted models, not the three-seed means or a seed ensemble.
- The full C recipe and disrupted D control stay available in research detail.
  C-B is a smaller supported gain; C-D explanation is unresolved. Do not silently
  replace the A17/B17 demo with another checkpoint or assign B vectors to C.
- Tomato is a three-category classifier, not a lesion detector or validated
  healthy/background/unknown screen. Cropping changes input geometry. A source
  label for the whole photo does not become a verified crop label.
- Saved replay and native inference remain explicit modes. A previous completed
  crop keeps its own pixels, scores and request binding; a new draft is unscored.
- Whole/detail/together are three discrete measured vectors with fixed equal
  fusion, not adjustable weights or independent scores for each detail tile.
- Negative adaptive, Bridge and feature-transfer findings remain accessible,
  without pretending they repair one another or the Tomato application.

## Genuine research work remains optional and separate

Reliable Tomato input rejection needs representative healthy, background and
unsupported examples, a frozen evaluation plan and validation. Training may be
needed, but no training or model capability is promised by visual polish.
Do not invent a confidence threshold or mark visually green pixels healthy.
The user's background-crop observation is a real reason for this next task,
not a reason to hide the result or manufacture a successful crop demonstration.

## Existing state to preserve

Keep the current connected demo, all user browser spaces, native results and
same-request recovery, the original app entries and useful local services.
Do not reset command allowances, replace unsaved work or repeat completed
native QA merely to align copy. Start the later stage from the current verified
app and the user's current session, using a new owned browser test workspace if
testing is needed. This presentation turn makes no app change.

## docs/presentation/LEAFLAB_FINAL_HANDOFF_20261104.md

# LeafLab final handoff — 4 November 2026

## Current deliverables

- `/Users/virayatta/Downloads/LeafLab_Final_Presentation_and_Team_Pack_2026-11-04.zip`
- `/Users/virayatta/Downloads/LeafLab_Flower_Lab_Final_32_Slides_2026-11-04.pptx`
- Demo: http://127.0.0.1:53800/flower-lab

ZIP: 14,879,697 bytes; SHA256 `27131c9eb477d448434524a7b4215755b5a3b952584b1a5c6ea3f81d2d8e8bd5`. 46 members; all member bytes and CRC checked. Previous editions were not overwritten. The pack includes a readable offline index, editable 32-slide deck, native PowerPoint PDF preview, three script PDFs/Markdown, team guide, separate Q&A, screenshot demo guide, authentic fallback inputs, source reports and fonts/licenses. It does not bundle model weights or private uploaded photos.

PPTX: 6,882,643 bytes; SHA256 `b18901f6e01aa607fc932a6de0d5fb26cc460c15aaa78b803645f470f767a184`. All32 slides visible with notes, eight native tables, three native charts with original embedded workbooks. Native PowerPoint opened without repair and exported all32 pages. Thirty unmodified slides render pixel-identically to the accepted Botanical Composition deck;29/30 align the follow-up explanation and exact Passion Flower demo. All32 Say paragraphs agree with the speaker notes. Six reading PDFs,46pages total, passed source/bounds checks and individual-page visual review.

## Upload and verification

Upload photo is beside Change photo. JPEG/PNG up to8MiB; choosing a file never starts inference. Unknown upload label stays explicit. Run executes the existing A17/B17 local CPU models; Load retrieves exact previous outputs. Invalid files preserve the old photo; opening either picker stops playback, and history cannot race a validating upload.

Tests:10 upload,107 focused,725 frontend; zero failures. Independent internal code review ended C0/I0/M0. Actual browser checks used owned workspace6 only, with no change to the user's tabs. JPEG and PNG selection, unsupported rejection, both picker cancellations, existing-upload result loading and one real new paired blur input were verified. Request`4bd6aee9e2c443909c1c890c043b231b` completed in4.8686s, with two student forwards and zero teacher forwards. This is an engineering check, not a new benchmark. Allowance changed105→106; remaining22;92rows and zero unresolved requests at completion. No retry, allowance reset, training, rental or service restart.

Saved main route: Passion Flower `flowers-74`; whole`3b25ac03`, Keep`055fd461`, Hide`7657a5ec`. Same-class scores, aligned pixel divider, actual Detail3, branch what-if reset50/50, Response Reel and Whole study were checked. At1280×720 the page has no horizontal overflow and the44px upload button fits beside Change photo. The guide calls out a small scroll for Follow one class.

## Scope and remaining human work

Preserved the accepted theme and all scientific values. New upload execution uses the real fixed models but does not validate arbitrary-image accuracy, unknown-class rejection or calibrated confidence. Main five-minute route uses exact saved evidence; upload and branch arithmetic are optional extensions.

Before assessment: fill verified names/contributions, time the three-person rehearsal, and check the actual projector. Internal engineering/AI review is not independent scientific or human presentation approval. No Git commit or push was requested/performed. Existing untracked source files remain preserved in the worktree.

Private build receipts: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.final-handoff-20261104.BerN61/`. See `delivery.json`, `finalization.json`, `custody.json`, `native-render-check.json`, `script-note-parity.json`, `browser-final-check.json`, `reading-pdf-index.json` and `pdf-visual-review.json`.

## docs/presentation/LEAFLAB_FINAL_UPLOAD_AUTHOR_20261104.md

# Flower Lab visible upload — author handoff

4 November 2026. Scope: **Task 1 only** of `docs/superpowers/plans/2026-11-04-final-handoff-and-upload.md`.

Status: implementation and local regression checks complete; static files are ready for Main's actual browser acceptance. No service restart is required for these static files. Browser upload/chooser rendering and live receipt verification remain Main's responsibility.

## Delivered behavior

- **Upload photo** is visible beside **Change photo**, in the existing image heading and existing theme.
- The original chooser's **Open your photo** action remains. Both actions use the same file input and the same validated upload/source-registration pipeline; there is no second uploader.
- The sole hidden JPEG/PNG file input now sits outside the chooser. Both actions close an open chooser before opening the native file picker, keeping the input outside a modal's inactive background.
- Busy work, a pending accepted request, source/result loading and an active edit gesture block both upload actions. File-change handling also checks the same guard. Asynchronous file reading/validation locks competing source controls and Run until it finishes.
- Existing history selections cannot start receipt loading during upload validation. Source selection's intentional saved-result restore still runs after its own source loading completes.
- Invalid-file errors appear in the workspace's existing live status as well as the chooser error field. Unsupported types, oversized files, decoding failures and invalid dimensions preserve the current source/draft and do not register a source or run a model.
- Cancellation preserves the current source, draft, selected record and followed class. The file-input value is cleared so the same file can be selected again.
- Either picker action stops saved playback before opening the picker, including when the picker is cancelled. Already-queued playback ticks cannot change the selected response afterward.
- Valid JPEG/PNG selections register and display an unknown-reference-label source. Uploading does not submit a model job; the existing explicit Run or exact saved Load remains separate. Existing completed records remain attached to their original source.

The unchanged `workshop-picker.mjs` supplies the actual validation: JPEG/PNG, nonempty files no larger than 8 MiB, byte-count consistency, decoded dimensions at least 32 × 32 and no more than 20 million pixels. The unchanged registration/selection path checks source identity, safe source URL, source hash/bytes/dimensions and unknown upload labels. No scientific preprocessing, geometry, model choice or inference behavior was changed.

## Exact changed files

| File | Change |
| --- | --- |
| `apps/decision-playground/flower-lab.html:25` | Add visible Upload photo beside Change photo; move the one existing input outside the dialog; retain dialog upload button. |
| `apps/decision-playground/flower-lab.css:118` | Three scoped rules for wrapping heading actions and long uploaded titles; reuse existing colors, fonts and buttons. |
| `apps/decision-playground/flower-lab.mjs:74` | Disable the visible upload button under the existing interaction guard. |
| `apps/decision-playground/flower-lab.mjs:111` | Block competing history/receipt selection while source/upload loading owns the workspace. |
| `apps/decision-playground/flower-lab.mjs:201` | Share the guarded picker action; stop playback before opening; lock validation in flight; show validation failures in the workspace status. |
| `apps/decision-playground/flower-lab-lifecycle.test.mjs:122` | Ten upload/retention/no-inference checks, including two reviewer regressions; extend only browser/transport test boundaries. |
| `docs/presentation/LEAFLAB_FINAL_UPLOAD_20261104.diff` | Narrow before/after review diff for the four code/test files above. |
| `docs/presentation/LEAFLAB_FINAL_UPLOAD_AUTHOR_20261104.md` | This report. |

The diff was generated against an in-memory snapshot taken immediately before this task's first edit, not against Git HEAD. This matters because these existing Flower Lab files were already untracked/dirty, and Main had additional authored presentation/UI changes. The diff contains only the upload task's four code/test files; it does not flatten or replace the earlier work.

## Test-first proof

Baseline before editing production: **97 focused Flower Lab tests passed**.

After adding the eight upload checks and before implementation, this command exited 1:

```sh
node --test --test-reporter=spec --test-name-pattern='upload|Upload|JPEG and PNG' apps/decision-playground/flower-lab-lifecycle.test.mjs
```

Observed RED: **8 tests, 3 passed, 5 failed**. Failures were the expected missing behaviors:

1. Visible action/input placement: no Upload photo action beside Change photo.
2. Shared picker handler: the new action's handler was undefined.
3. Busy/pending guard: the new action was not disabled.
4. Visible validation error: workspace status remained empty for a rejected GIF.
5. Validation-in-flight lock: competing source controls remained enabled.

The three passing checks established existing behavior to preserve: cancellation, validated JPEG/PNG registration without a model job, and registration-error retention. No production change preceded the five expected failures.

After the minimal HTML/CSS/handler correction, the same upload command exited 0: **8 passed, 0 failed** (73.802 ms). The added checks cover both upload entry points, busy/pending/loading/reading/gesture guards, unsupported/oversized/corrupt/small-dimension files, cancellation, both accepted MIME types, unchanged old receipts, unknown upload truth, validation-in-flight locking and registration failure.

### Reviewer follow-up: two reproduced interaction defects

The read-only reviewer then identified one important race and one minor cancellation issue. Both were reproduced in the actual-page harness before their fixes:

```sh
node --test --test-reporter=spec --test-name-pattern='history selection during delayed upload|opening either upload picker' apps/decision-playground/flower-lab-lifecycle.test.mjs
```

Observed RED: **2 failed, 0 passed**. With upload decoding delayed, selecting an existing history row started a delayed receipt read. Registration then returned early because the page was reading; the source remained `flowers-74` instead of the expected synthetic upload. Separately, picker cancellation left playback active, allowing a queued tick to select a different saved response.

Two production-line corrections address the causes: `openRecord` now includes `state.loading` in its guard, and the shared picker action invokes `stopPlayback()` before opening. `choose` already clears its loading flag before intentionally restoring its selected saved receipt; the new regression verifies that path remains working. It also checks one source registration and zero job submissions. The playback check covers both entry points and invokes a stale tick after cancellation to prove it stays inert.

The same two-test command then passed **2/2** (60.866 ms). No browser, live service, native model, backend or Git operation was used for this follow-up. The narrow diff and hashes below include these corrections.

The combined upload-pattern command was rerun after the updated report/diff: **10 passed, 0 failed** (90.281 ms). A reverse `patch --dry-run` check succeeded for all four code/test files; hashes were rechecked afterward and unchanged.

Final focused command:

```sh
node --test --test-reporter=spec apps/decision-playground/flower-lab*.test.mjs
```

Result after the review fixes: **107 passed, 0 failed** (320.504 ms).

Final full frontend command:

```sh
node --test --test-reporter=spec apps/decision-playground/*.test.mjs apps/presenter/tests/*.test.mjs
```

Result after the review fixes: **725 passed, 0 failed** (6,060.564 ms).

Syntax check:

```sh
node --check apps/decision-playground/flower-lab.mjs
```

Result: exit 0. The tests execute the actual page functions and unchanged upload validation; only browser decoding, file-picker events and transport are synthetic boundaries. They do not open a browser, call the live service or execute a model. The synthetic fixture's allowance is not evidence of the live service's allowance.

## Review bindings

| File | SHA256 at static handoff |
| --- | --- |
| `flower-lab.html` | `e5dab77e28f6c29d3e7734207510723089f71a8e950c0844fad5eec282d81dd5` |
| `flower-lab.css` | `fb28dfca64d85612d1cee8b22f46341b50681d4ca9fbbd8f2cf051b88b108300` |
| `flower-lab.mjs` | `ef81c752414b50b6b846a6285c04036541f3a0119e8fca30116444407f6a4d3d` |
| `flower-lab-lifecycle.test.mjs` | `8007f273a32e332f025d8938bec3880e3222f65adfa32804b1626400fca88c21` |
| `LEAFLAB_FINAL_UPLOAD_20261104.diff` | `4ceebf154539e42f7e65fd1c71fc8adad5fd762d6ce0896b62b804f1e663c2f3` |

## Main's remaining acceptance

In Main's owned browser workspace, reload `/flower-lab` and confirm the two heading actions fit the intended viewport. Click Upload photo, cancel and confirm retention. Accept authentic JPEG/PNG files, confirm unknown reference labels and no automatic model execution, and reject an unsupported file while the chooser is closed. Check the retained chooser upload action too. Use the existing explicit Run/Load workflow and receipt identity checks for any permitted live result verification; no new inference was performed by this implementation owner.

No backend, source registry, journal, live browser storage, service process, inference allowance, model asset, old route, PPT/PDF, package or unrelated dirty file was accessed for mutation by this task. No Git commit or push was made. The approved-plan, TDD and verification skills governed the narrow scope and red/green proof; Main retains the final browser and presentation release checks.

## docs/presentation/LEAFLAB_SELECTED_FLOWER_EXAMPLES_20261104.md

# Selected flower examples for a clearer presentation

These are deliberate demonstration choices, not another sample used to estimate accuracy. The full official-test results, corrections and regressions remain the evidence for the study. All outputs below already exist; no new training or inference was performed to prepare this list.

## A visually clear starting point

**Pink primrose, catalogue training reference 6736.** Both A17 and B17 return Pink primrose on the original image. Its native 750×500 original is better suited to presentation than enlarging a 224×224 model capture. The source is a previously seen training photograph; do not describe this as an unseen success.

The whole-input receipt is `c5a356765b1a4fcbaa9b150f12a86d35`. Both recorded raw Pink-primrose scores are 0.9999997019767761. Scores are uncalibrated. This is not 100% certainty or an accuracy estimate.

The ten actual 224×224 captures were recovered directly from that completed response. Their original integer source bounds and RGB hashes are in the private `teaching-inputs.json`. They illustrate the real source-to-view pipeline; they are not 448×448 teacher captures or another official-test result.

## A meaningful input experiment with saved outcomes

Use that same primrose and the exact recorded centre cover `[188,125,563,375]` of its 750×500 canvas. This is saved receipt `47d32172083b4263a7c1802a8347ce85`.

| Same class score, raw 0–1 | Original | Centre covered |
| --- | ---: | ---: |
| A17 ordinary teaching |0.9999997019767761|0.5008832812309265|
| B17 view-matched teaching |0.9999997019767761|0.9296271204948425|

Both labels remain Pink primrose. A useful spoken observation is: “We hid the same area from both students. Their labels stay the same, but their scores respond differently.” Do not claim that this one chosen intervention proves general robustness, a causal mechanism, calibrated confidence, or correct edited-input truth.

The original and changed image bytes are copied from completed input files, not recreated in a browser or inferred from the rectangle. `demo-input-pair.json` binds both exact inputs and saved model outputs. The running demo was not altered; this is a presentation asset/selection guide, not a claim that the current browser automatically loads these records.

## A prettier example tied to an actual correction

**Water lily, previously examined official-test photo 254.** The original 667×500 image is attractive and its retained outputs show the contribution directly: A17 predicts Siam tulip; B17 predicts Water lily, matching the source reference. Saved paired request `2637a13f9d274fd3962865b2d6955d41`. This is a selected correction, not a typical-case claim. The corresponding source data and immutable photograph hash are in private `selected-test-example.json`.

The complete gain/harms slides remain in the talk. Neither this photo nor the primrose substitutes for the 6,149-photo, three-fitted-seed comparison.

## Other available strong saved recognitions

Artichoke training reference 4103 is correctly recognized by both students on the full image. One retained off-centre crop, receipt `6f04bad299eb452b99c076888e0251ec`, changes A's preferred class to Sweet pea while B keeps Artichoke. This is an exploratory crop response; edited-input truth is not verified. The whole image is aesthetically less suitable for the title than the other flowers, but useful for discussing input sensitivity.

The uploaded pocket-orchid photo was traced by exact bytes to catalogue training reference 5091. Both students correctly recognize it, but its background is mostly black and it must not be introduced as an unseen internet success.

## Photograph-only cover

The sharper Fischer.H passionflower is an authentic subject photograph used only for the cover. It has no assigned model prediction or dataset membership. Visible credit, CC BY-SA 4.0 link and source-page attribution belong with that image. It is not an extra success case.

## Latest visual direction

Keep the established Botanical Editorial identity. Visual richness comes from actual photographs, exact crop geometry, connected teacher-target/student-logit diagrams, paired seed results and the saved original/covered-input comparison. Do not add the generated decorative sprig or any unrelated illustrative filler.

## docs/presentation/FLOWER_LAB_PULL_APART_CUE_20261105.md

# Flower Lab: presenter cue for Pull apart

Use this in the existing slide 30 demo slot (14:00–18:00). The deck, scripts and offline fallback are unchanged.

1. Begin with the saved Passion Flower whole-image result `3b25ac03`. Open `7657a5ec` (Hide window) in **Response Reel → All records**. Use **Compare pixels** to move between the full saved inputs. The same-class score for Passion Flower drops in both students: A17 44.73% → 21.16%, B17 46.07% → 12.36%.
2. Choose **Pull apart this answer**. On **Overview**, point to the count: this edit changed all ten captured views. Select **Detail 3** to show the exact outlined region and its saved before/after crops. If time permits, **Detail 5** is almost entirely covered, a clear contrast without another model run.
3. Say: “These crops overlap. This one covered region changed all ten inputs here. When I pick a detail, I’m showing the pixels both students saw, not asking either model to make a new prediction.” Return via **Back to image**, then **Whole study** for the measured research result. If behind at 17:10, go straight to Whole study.

Checked the full saved route at 1280 × 720. Both Detail 3 captures matched their native receipts, the selected bounds were `[333, 0, 667, 250]`, and the displayed model scores stayed unchanged when switching crops. The browser made no inference submissions; all 132 recorded identities and 28 available paired inputs were unchanged. All 549 frontend tests passed.

## docs/presentation/PPT_MATH_REBUILD_20261110_PLAN.md

# Approved 34-slide methodology rebuild

Final status: completed as **41 slides**, following the user's subsequent request for seven silent section dividers. Current file: `/Users/virayatta/Downloads/LeafLab_Final_Defense_41_Slides_2026-11-10.pptx`. After the user's outline-only correction, SHA256 is `f647eb90ea0e50b40b87cd0ecd714f8da5b7fdb23d2fe05266b5ec8e25d4be54`, 6,932,363 bytes. Browser handover 38, return 40, conclusion 41. The original November 5 source remains byte-identical.

Outline-only correction: removed the three visible slide ranges, three time ranges and total-duration footer from page 2. Presenter notes retain all private timing and page guidance. Every other slide and all notes are byte-identical to the initial 41-slide delivery (SHA256 `5fc7524602c2ffa8d00f780370311a55b6b9a31daf6b1ea0192f9e9214822b42`). Native PowerPoint rendering of the revised outline was inspected. The saved current deck was safely refreshed and reopened at the outline, with a recovery copy and receipts under `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.outline-20261110.64SYmi`.

10 November 2026. User approved rebuilding the 34-slide structure with clear outlines, academic titles and large maths. The user then clarified the current PPT. PowerPoint readback confirmed the active, saved file is `/Users/virayatta/Downloads/LeafLab_Final_Team_Pack_2026-11-06/Presentation/LeafLab_Final_Defense_2026-11-05.pptx`, SHA256 c8606cb857b326c2ae9d1c33cf72f306dee00ceeac225399cb85d17b46682cf6, 32 slides. Use this source only. Preserve it and all user-owned open documents.

## Scope and method

Follow the three approved Markdown files in `/Users/virayatta/Downloads/LeafLab_PPT_Structure_Update_2026-11-10/`. Deliver a new editable 34-slide PPTX. Preserve original scientific results, charts, workbooks, authentic photographs and accepted masters/layouts. No app, model, inference, training, quotas or GitHub changes.

The Artifact Session source-import attempt refused a new local target because this thread is already bound to artifact_CZGhNxlbqE2vGmXbcYHlGRmmPnYqn71E. Read-only inspection showed that artifact is an obsolete 50-slide Tomato/Flowers draft, state version 27, not the authorised source. Do not edit or reset it. Use the local Artifact Tool fallback against the correct current PPTX, with native OOXML custody preservation for existing masters, images, charts and workbooks. Import and author through the public JavaScript library. Any native-math or package-preservation adaptation must remain explicit, checked and confined to the new file.

Private build: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.math-structure-20261110.UInPqi`. Expected final PPTX count is one. Artifact-operation marker already succeeded once; do not repeat. Storage preflight for 200 MiB passed. No subagents or other owners are woken.

## Tasks

- [x] Inspect every source slide, current geometry, source notes, masters, table/chart ownership and template fonts.
- [x] Verify native large-equation rendering and editability on an owned test deck before final packaging.
- [x] Author the two new slides, outline, updated academic titles, mathematical method content and part labels through Artifact Tool.
- [x] Preserve undeclared source objects and dependencies, apply exact old/new mapping, and synchronise numbering and 34 speaker-note passages.
- [x] Validate the 34-slide package, required native tables/charts/workbooks, source hashes and equations against the recorded implementation.
- [x] Open only the new private validation copy in PowerPoint, export its PDF and close that copy without saving over the original.
- [x] Inspect every final slide at readable size, repair any defects, rerender changed slides and verify the final PPTX.
- [x] Save and byte-verify the new PPTX download. Record scope and any remaining human rehearsal/projector checks. Leave all app and user demo state untouched.

## Exact scientific safeguards

Attention reads projected features and normalises across nine views per class. Pool raw detail logits before Softmax. Average overview/detail probabilities 50/50. H averages branch cross-entropies; global KD uses temperature-scaled log fused probabilities, not averaged logits. B adds ten corresponding-view KL terms. C adds detail-minus-overview relative guidance. D disrupts only the teacher association in R, retaining G and V. T=4 and recorded coefficients remain fixed. Evaluation is macro recall averaged over three fitted seeds. Preserve both gains and harms, independent rounding, conditional intervals and the unresolved C-D result.

## Delivery checks

34 visible main slides, no QA slides. Part 1 slides 1-13, Part 2 slides 14-30, Part 3 slides 31-34. Browser handover is new slide 32 and return is new slide 33. Target 20 minutes including a 4.5-minute demo, not a measured human timing claim. Keep the source PowerPoint open/saved and unchanged. Math should be large, editable and accompanied by symbol definitions and an easy explanation.

## User addition: silent section dividers

The user subsequently asked for extra section slides so the teachers can see the current section, without additional speech. Add seven native, editable, theme-matched dividers around the 34 content slides. The new total is 41 slides, superseding the earlier 34-total requirement. Retain every content slide, research value and time budget.

Sections: Background and Objectives; System Design; Teaching Methodology; Experimental Setup; Results; Demonstration; Discussion and Conclusion. Do not add QA slides. Divider notes contain no spoken passage. Member 1 covers final pages 1–15, Member 2 pages 16–35 and Member 3 pages 36–41. Open the browser from final page 38 and return to final page 40, passing the silent Discussion divider at 39. Update outline ranges, all folios and all note references together. The protected demo remains unchanged.

- [x] Author seven silent dividers and update physical slide references through Artifact Tool.
- [x] Preserve all content and native evidence while inserting the dividers.
- [x] Validate, render in native PowerPoint, inspect all 41 final pages and verify source custody.

## Final verification

All 41 pages are visible and individually reviewed from actual native PowerPoint renders. Seven dividers have no Say passage. Sixteen equations remain native Office Math; eight tables, three charts and their original workbook data remain editable. All 55 protected source master/layout/theme/chart/workbook/media parts are byte-identical. Table cells retain the original values. Final integrity and geometry findings are zero, with no geometry warnings, and the exact final file imports through Artifact Tool. Native PowerPoint opened the final file, reported 41 slides, exported its preview and closed only that validation copy. A final notes-only correction changed one stale count reference; all 41 visual slide parts remained byte-identical to the individually reviewed version.

The 20-minute route is a planning budget. Actual team rehearsal and physical-projector readability remain human checks. No app, training, model, quota, demo, GitHub or unrelated worktree changes were made by this presentation task. Private receipts are `final-audit.json`, `sections-notes-finalization.validation.json`, `notes-only-custody.json` and `delivery.json` under the private build named above. Only the final PPTX is handed off.

## docs/presentation/CLOSING_SLIDES_20261111.md

# Closing slides update — 11 November 2026

Scope: make the final conclusion recognisable and add an editable Thank You page. No demo or scientific-result changes.

## Current delivery: presenter name and rehearsal documents

The latest name-only correction is `/Users/virayatta/Downloads/LeafLab_Final_Defense_Jin_Tang_2026-11-11/LeafLab_Final_Defense_Jin_Tang_2026-11-11.pptx`, with its matching PDF. **Jin Tang** replaces the old name order in the cover, outline, headers, notes and Thank You page. ID `t330034046` is unchanged. All other PPTX package bytes are preserved from the complete-conclusion revision below. The current deck remains 42 editable slides.

Separate preparation package: `/Users/virayatta/Downloads/LeafLab_Presenter_Preparation_2026-11-11/`. It contains the corrected presentation, Virayatta Te's 4-page full speaking script, 18-page screenshot/action demo guide, and a 44-page Q&A guide covering every slide (116 questions). Editable Markdown and small evidence records are included; Q&A is not inserted into the PowerPoint.

The route uses the existing `images-6.jpeg` results: framing, painted-patch/branch inspection, tile arrangement, blur/colour comparison and the full study. The repeated branch-slider sequence is reserved for questions. Slide 38 opens the browser; return through silent 39 to 40, conclude on 41 and finish on 42. Browser target 4:30; team-plan target 20:50 assumes earlier speakers finish at 14:15. This is an estimate, not a timed human rehearsal. Existing 11 November checked browser captures are reused; the app, models and results were not changed or re-executed for this document update.

Current PPTX SHA256: `b28c0fc0d538c3018cb22880a273ca2b08050f450fd564120730ac363e18a350`.
Current PDF SHA256: `a952631bc6f599fef66ad8d94ec2fd6694ecc1ec7282db6817d0b143eec08037`.

## Retained complete-conclusion revision

Latest delivery after the complete-conclusion revision:

- `/Users/virayatta/Downloads/LeafLab_Final_Defense_Conclusion_2026-11-11/LeafLab_Final_Defense_Conclusion_2026-11-11.pptx`
- Matching 42-page PDF in the same folder.

Slide 41 now explicitly lists A (ordinary), B (view-matched), C (relative-view), and D (disrupted-pair control), their training differences and mean macro recalls. The conclusion connects the recognizer, the B−A main gain, the smaller C−B gain, the unresolved C−D pairing explanation, the working A17/B17 demo, and the follow-up limits. These are four main experimental conditions, including a control, not four independent algorithm inventions. Its short spoken conclusion is in the slide notes.

Only slide 41 and its speaker-note body changed. Every other PPTX package part is byte-identical to the prior 42-slide delivery, including the cover, formulas, diagrams and Thank You page. The PDF preserves all other page content streams. Native editable table/text validation and visual review of the updated closing slide passed. The demo was not changed.

PPTX SHA256: `3d83d3bd7599d0e1f3e9162e7ca0d4b76c63818c23ef251cca198dbba122afd5`.
PDF SHA256: `d2130746bdf26424c0780747626106898f0d9d7f5718cd7668848ab344c8854b`.

## Earlier closing-page update

Previous delivery (retained):

- `/Users/virayatta/Downloads/LeafLab_Final_Defense_Closing_2026-11-11/LeafLab_Final_Defense_Closing_2026-11-11.pptx`
- Matching PDF in the same folder.

Slide 41 now has the prominent title **Conclusion**, with “Better teaching, compact deployment” as its subtitle. All findings remain intact. Slide 42 is **Thank You**, using the same forest-green background and Instrument Serif/Sans typography. Presenter names remain in the corrected order, with no IDs repeated on the closing page.

Delivery keeps slides 1–40, their masters, layouts, media and theme unchanged. The source 41-slide files remain available. The browser cue stays on slide 38; Member 3 returns through silent slide 39 to discussion on 40 and conclusion on 41. Advance to 42 and say: “Thank you for listening. We are happy to take your questions.”

Verification: 42-slide native package and chart checks; unchanged-part comparison; 42-page PDF; visual inspection of closing pages and whole-deck scan. The PDF preserves the prior PowerPoint rendering of unchanged pages 1–40 and appends the checked new closing pages. A full LibreOffice re-export distorted native equations, so that rendering is not delivered. This is an internal technical check, not independent human approval or a new research audit. The editable source remains a PowerPoint file, not a page-image deck.

## docs/presentation/VIRAYATTA_SMOOTH_DEMO_REVISION_20261111.md

# Virayatta Te: current demo-script revision

11 November 2026. This supersedes the timed branch-calculator sequence in the earlier Member 3 guide. It does not replace the PowerPoint or application.

## What changed

The overview-only / details-only / restore sequence is now optional Q&A. Keep the short branch table and actual input captures, then use the saved blur and black-and-white tests to explain a concrete limitation. The browser script uses plain spoken transitions and explains why each test matters, without reciting every score.

## Current files

- Download pack: `/Users/virayatta/Downloads/LeafLab_Virayatta_Demo_Guide_2026-11-11.zip`
- Speaking PDF and editable Markdown: `Virayatta_Te_Natural_Speaking_Script` in that folder.
- Screenshot guide PDF and editable Markdown: `Virayatta_Te_Screenshot_Guide` in that folder.
- `ALL_RESULTS.csv`, actual screenshots, `CHECKS.json` and the file manifest are included.

## Timed route

| Browser clock | Purpose |
| --- | --- |
| 0:00-0:25 | Same photo, same compact design, two differently taught models. |
| 0:25-1:15 | Whole / 80% / 20% framing: the response does not steadily improve with tighter crops. |
| 1:15-2:05 | Saved grey patch, actual branch table, Detail 8: the final label can hide disagreement. |
| 2:05-2:50 | Intact versus scattered tiles: B keeps its label but is affected too. |
| 2:50-3:40 | Blur versus black-and-white: the two edits produce different responses. |
| 3:40-4:10 | Full study: distinguish selected-image behaviour from average teaching improvement. |
| 4:10-4:30 | Return to PowerPoint; silent 39, then 40 and 41. |

Use images-6.jpeg, 679 x 452, not the earlier square upload. The black-and-white result is A17 Bee Balm 43.79% and B17 Globe Thistle 41.75%; it is not an accuracy estimate. Each manipulation starts from the original, and the tile comparison uses its own intact-grid control. The saved patch and results must be restored exactly, not redrawn and passed off as equivalent.

The current 41-slide cover-plain deck stays unchanged. Slide 37 introduces the follow-ups, slide 38 opens the browser, 39 is silent, 40 discusses limits, and 41 concludes the whole project. Member 3 allocation remains 14:15-20:15; browser 4:30. The browser script is 323 words (about 176 seconds at 110 words/minute); these are planning estimates, not a measured human rehearsal.

## Checks

Full saved route checked in a separate browser workspace on 11 November, with zero new model requests and 38 existing records before and after. Actual screen captures retained. Both PDFs rendered and visually inspected. Current deck hashes unchanged. No new training, app edit, Git commit or push in this revision.

## docs/presentation/WHOLE_PPT_AND_DEMO_REVIEW_20261111.md

# Current PowerPoint and demonstration review

11 November 2026. Source: `LeafLab_Final_Defense_41_Slides_2026-11-10.pptx`, SHA256 `f647eb90ea0e50b40b87cd0ecd714f8da5b7fdb23d2fe05266b5ec8e25d4be54`.

**Resolution, later on 11 November:** the alignment fixes below have now been applied to the new dated editable deck, with a native PowerPoint PDF and matching Member 3 guide. See [PPT_DEMO_ALIGNMENT_20261111.md](PPT_DEMO_ALIGNMENT_20261111.md). The review below is retained as the historical finding, not a list of still-open fixes. The original source deck remains unchanged.

## Main decision

Keep the presentation's research story and the existing Flower Lab. The missing connection was between operating the demo and explaining the recognizer. The browser should demonstrate the implemented input pipeline, the two branch outputs and the deployed combination rule. The complete official test, not the selected uploaded photograph, supplies the performance claim.

This review does not overwrite the PowerPoint. The revised Member 3 guide supplies corrected narration and navigation now. The small slide changes below should be applied to the same editable deck, not used as a reason for another redesign.

## What the demonstration now explains

1. **Training changes; architecture stays fixed.** A already uses teacher guidance. B adds guidance matched to each view. The students have separately learned weights.
2. **Image edits change actual model inputs.** Cropping rebuilds the overview and nine details. A same-canvas mask can affect several overlapping captures.
3. **The final label hides computation.** Overview and pooled details can disagree. The deployed answer averages the probability for each same class, not the two winning percentages.
4. **A controlled perturbation exposes a limitation.** Rearranging an intact tile grid changes arrangement while retaining the same grid pixels. B retaining its label does not make its 99.05% to 53.00% score drop disappear.
5. **The full test answers the research question.** B minus A is +4.40 percentage points in mean macro recall across the three fitted seeds. Both corrections and regressions are counted.

The revised interface makes the A/B training distinction and shared deployment recipe visible; gives each tool a specific question; and derives a short interpretation from the selected completed response. Draft edits never acquire an invented result or replace the explanation of an earlier completed response.

## Required alignment fixes

| Priority | Location | Finding | Exact correction |
| --- | --- | --- | --- |
| High | Slide 38 | Its Passion Flower example differs from the chosen `images-6.jpeg` browser route. Its crowded central copy includes the browser cue beside a different result. | Use the same bird-of-paradise upload and the whole-image-to-patch response used in the guide. Title: **Operate the recognizer. Trace the answer.** Three short cues: **Change the input / Inspect the ten views / Follow the 50/50 answer**. Keep one clear **Open Flower Lab** cue. Do not label the upload as verified ground truth. |
| High | Slide 38 notes | The failure route still says to continue to slide 33. | Return through silent divider 39 to **40**, then **41**. Replace the old browser script with the new screenshot-matched guide. |
| High | Shared PDF | The PDF beside the current PPTX is older than the PPTX and contains superseded content. | Export a fresh PDF from the current deck after the targeted edits. Do not redistribute the old PDF as the latest presentation. |
| Medium | Slide 37 | “Extra feature guidance versus C” can suggest that F is C with one extra term. | Label it **F = B + feature guidance, compared with C**. Keep it a separate exposed-validation follow-up. The notes already preserve this distinction. |
| Medium | Slide 40 | “Input sensitivity, not test accuracy” only states a limitation and misses the working-system contribution. | Replace that row with **Working recognizer: edited input → actual views → branch outputs → final answer**. Add **This selected example does not estimate accuracy** as the boundary. |
| Medium | Member 3 closing script | The previous illustrated guide closed without restating the measured gain; this differs from slide 41, which already contains it. | Use the new closing passage: implemented recognizer, controlled teaching comparison, +4.40 pp mean macro recall, unchanged student architecture, teacher training-only. Do not remove the limitation on the relative-pairing explanation. |

## Keep these already correct elements

- There are **41 visible slides**, including seven intentional silent section dividers: **3, 6, 16, 24, 29, 36, 39**. None is hidden. This is 34 content slides, not 41 full speaking segments.
- Member 1 covers **1-15**; Member 2 **16-35**; Member 3 **36-41**. Slide **38** is the browser switch. The browser returns to **40**, then the conclusion on **41**.
- The current PPTX outline has no audience-facing times or slide ranges. The older PDF does; do not “fix” the already-correct PPTX outline.
- Current slide 31 correctly shows B17 **91.09%**. The old PDF's **91.10%** is stale. B29 is 91.35%; B43 is 91.20%.
- Slide 36's section number is correctly **06** in the PPTX. Do not mistake its physical page number 36 for the section number.
- Slide 41 already states **+4.40 pp**, the evaluation population, compact student deployment and the unresolved pairing explanation. Its scientific conclusion is not empty; the previous spoken version failed to connect it to the demonstration.
- The ordinary baseline already has a teacher. D retains the correctly matched view term and disrupts only the relative teacher pairing. C-D is not a test of removing all view guidance.
- Macro recall, class score and accuracy are not interchangeable. The 18,447 outcome count repeats 6,149 photographs over three seeds; it is not 18,447 unique photographs.

## Whole-deck content and diagram check

| Slides | Check and decision |
| --- | --- |
| 1-6 | Practical motivation → compact architecture → research question. Keep the separation between training guidance and deployment. No measured speed-up claim. |
| 7-9 | One overview and nine overlapping half-width/half-height details; each resized to 224 × 224; shared MobileNetV3 Small; ten 576-dimensional outputs. Geometry and data flow are consistent with the retained implementation. |
| 10-12 | 576 → 128 projection; class-specific attention normalized across nine views; weighted raw detail logits before Softmax; final 50/50 average of overview/detail probability vectors. Do not average raw branch logits or winning scores from different classes. |
| 13-15 | Labels plus teacher guidance; frozen DINOv2 ViT-B/14 with the retained Flowers head; teacher training-only. The browser operates student checkpoints, not the teacher. |
| 17-23 | A retains global distillation. B adds the mean of ten corresponding-view KL terms with T=4. C adds relative detail-minus-overview guidance. D permutes only relative teacher detail associations. Arrow directions and KL teacher/student order match the written methods. |
| 25-28 | 20 epochs for this teaching study, not the separate 60-epoch adaptive study; 1,020 train / 1,020 validation / 6,149 test; four recipes × three fitted seeds; class-average recall then average across fits. |
| 30-35 | Main B-A +4.40 pp, C-B +0.48 pp, C-D +0.18 pp with an interval crossing zero. Corrections 1,182 / regressions 417; class directions 86 / 11 / 5. No population-wide seed uncertainty or universal robustness claim. |
| 37-41 | Keep the main A/B result separate from follow-ups. Align the actual demonstration, its return cue and its spoken conclusion as specified above. |

## Visual export boundary

All 41 slides were read in actual presentation order, including their notes, and inspected in a new LibreOffice rendering. That rendering shows **stretched equation typography** on several math pages (especially 10-12, 17, 19, 21-22 and 28); page 28 also exposes an empty upper-limit placeholder. The mathematical definitions remain readable in the source, but this export is not suitable as a final audience PDF. This is an observed rendering problem, not a claim that PowerPoint itself renders identically.

Check those pages in Microsoft PowerPoint's Slide Show and use its PDF export after editing. If the distortion appears there too, resize the native equation objects without changing the formulas. Do not flatten the equations to screenshots merely to conceal an export problem. Desktop PowerPoint rendering and physical projector readability have not been verified in this pass.

Slide 38 is too dense even in the fresh rendering. Simplifying that one handover page is more useful than adding another explanation slide.

## Timing and presentation recommendation

Keep the team target at **20 minutes**, with a **21-minute ceiling**. Member 3 has six minutes: about 30 seconds on 37, 4:30 in the browser including the return, 30 seconds on 40, and 30 seconds on 41. The new script has **345 browser words: approximately 3:08 of speech at 110 words/minute**, leaving about 1:22 for the actual clicks and pauses. A human timed rehearsal is still required.

The main path is **frame → mask → trace the branches → check the actual captures → rearrange → return to the whole test**. Other tools remain available for questions, not as another compulsory tour. If time runs short, skip the optional tile comparison and close on the whole test; do not rush the branch explanation or hide adverse outcomes.

## Verification and preserved work

- All **588** app JavaScript tests passed after the interface changes.
- A separate browser workspace exercised the screenshot route, the branch calculator endpoints and restoration, capture selection, exact tile control, whole-study return, all seven tool questions and the draft-versus-completed warning.
- No horizontal overflow at 1600 and 1366 CSS-pixel desktop widths.
- This pass reused existing results: **161 Flower records + 14 Tomato records**, unchanged. No new training or model inference was requested.
- Original PowerPoint, previous guides, model weights, uploaded photos and saved responses remain unchanged. Existing user browser tabs were not operated.

Sources: `docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md`, `FLOWERS102_FINAL_TEST_METHODS.md`, `FLOWERS102_VIEW_TRANSFER_METHODS.md`, the canonical final-test analysis, and the exact saved request records reproduced in the Member 3 guide. The source deck's SHA256 is recorded above so a later revision cannot silently inherit this review.
