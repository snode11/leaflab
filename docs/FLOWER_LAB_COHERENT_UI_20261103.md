# LeafLab Flower Lab — coherent UI handoff

3 November 2026. Implementation contract: `docs/superpowers/specs/2026-11-03-flowers-coherent-release.md` and its approved implementation plan.

Status: static UI ready for Main's final browser acceptance. The focused suite passes **93/93**; the complete frontend suite passes **711/711**. This report covers implementation and generated/local checks, not an independent human scientific review or a projector rehearsal.

## What changed

The existing image workspace now follows one story: same compact architecture, different teaching, complete-test result, change an image, inspect both answers. It remains the existing full-page Flower Lab, not a new wrapper or a mandatory sequence.

The title and header are **LeafLab Flower Lab**. `/flower-lab` is the canonical presentation route. The header's older `/workshop` link says **Earlier workbench**. Main owns the separate `/demo` entry change; this implementation does not edit that route or the backend.

All seven existing tools remain visible, organized by the input question they ask:

| Question group | Existing tools |
| --- | --- |
| Information available | Crop; Keep / Remove; Pixel Reveal |
| Position and scale | Region Scanner; Zoom Ladder |
| Arrangement and degradation | Tile Lab; Stress test |

Stable guide labels are **Keep / Remove**, **Load saved result**, fresh actions beginning with **Run**, **Pull apart**, **Response Reel**, and **Whole study**. A cached plan reports zero new inputs. Mixed plans count saved inputs rather than incorrectly calling every reused result a control.

The existing layout is retained with an ivory/forest Instrument Serif/Sans treatment: ivory `#F4F1E8`, forest ink and B `#214C3D`, lilac A `#71518A`, restrained terracotta actions `#A84D34`. Tool groups have visible legends; critical score caveats and action state text are 13 px in the desktop/compact rules. Actual projector readability remains a human verification boundary.

The model explanation now distinguishes A's historical centre-crop global teacher target from B's matching-source-rectangle targets, separately resized for teacher and student. It does not claim identical training input bytes. A17 and B17 retain their own learned weights; the frozen DINO teacher is training-only.

## Reproduced defects and corrections

| Defect | Correction and source | Regression evidence |
| --- | --- | --- |
| A global Tomato request could finish, but its copied pending ID permanently locked Flower Lab recovery. | `flower-lab-service.mjs:47`: a fresh authoritative terminal `completed`/`failed` Tomato status releases only the local Flower Lab guard. An unresolved owner still belongs to its original tool; a second active owner is retained. No Tomato receipt is reinterpreted. | `flower-lab-service.test.mjs:26` and `:40`: terminal statuses, all unresolved statuses, replacement active owner, zero submissions. |
| Selecting a failed attempt announced that both measured answers had loaded. Restoring that selection on source/reload could overwrite its failure announcement too. | `flower-lab.mjs:109` shares status-aware announcements; `:129` keeps restored failure status. `flower-lab-view.mjs:7` shows the recorded error safely, no substituted answer, no automatic retry. | `flower-lab-lifecycle.test.mjs:289` and `:300`: failure/error remains visible, including restored selection; no POST. |
| Mixed batches described already-measured edited inputs as saved controls. | `flower-lab.mjs:66` says “saved inputs reused.” Scientific request accounting is unchanged. | `flower-lab-lifecycle.test.mjs:310`: scanner plan with two controls and one saved edit reports eight new paired inputs and three saved inputs. |
| Small-source Scanner looked like an unfinished edit; Zoom could promise five scales and a 20% crop even when minimum geometry deduplicated/clamped them. | `flower-lab.mjs:25` gives Scanner's explicit 96 × 96 source minimum. `flower-lab-model.mjs:135` derives Zoom labels/count from existing protocol geometry. The page and canvas use those labels. No request geometry is changed. | `flower-lab-lifecycle.test.mjs:318`; `flower-lab-model.test.mjs:78`: a 64 × 64 source shows four unique scales ending at 32 × 32, or 50%, and exactly preserves the canonical request plan. |
| The followed class reset while reopening/restoring a source. | `flower-lab.mjs:20`, `:119`, `:209` bind the saved class to that source's ID/hash, validate 0–101, and accept the legacy top-level value only with matching source bytes. Existing session keys remain unchanged. | `flower-lab-lifecycle.test.mjs:329` and `:339`: source reopen, reload, valid legacy value, changed hash and invalid class. |
| Main's browser check found Whole study scrolling to an empty section before its asynchronous content increased the page height. | `flower-lab.mjs:178` renders before destination focus/scroll. It uses no delay. A request version, scroll/input changes, source/record changes, close and page visibility prevent a late response from taking navigation away from the user. The focusable labelled section is in `flower-lab.html:42`. | `flower-lab-lifecycle.test.mjs:348`, `:362`, `:377`: delayed render, reduced motion, preserved record/class/draft, later user navigation, closed section and stale response ordering. |

The reviewer’s tile-control wording issue is also corrected: without a matching Tile Lab baseline, the answer says **No matching intact-grid control**, not whole-image control (`flower-lab-view.mjs:14`; regression `flower-lab-model.test.mjs:107`).

## Source-backed Whole study disclosure

The existing `/study-lens.json` projection remains unchanged and still computes the A/B headline and per-seed macro recall from class counts. The page already reads `/presenter/data/demo-data.json` at initialization. Its `flowers.study` contains all four retained teaching contrasts, arm means, intervals and paired gains/harms; no new runtime module, backend route or extra initialization request was required.

`flower-lab.mjs:204` retains only the needed summary plus its source binding. `flower-lab-view.mjs:59` verifies the summary's source path/hash, population/seeds, A/B means against the count projection, all four arm means and differences, interval method/confidence/point/bounds, gain/harm/net arithmetic and B−A count agreement. Missing or incompatible full data produces an explicit A/B-only fallback; it does not substitute hardcoded results.

The optional disclosure is **Four teaching contrasts · gains and harms**. It gives all four contrasts, not just the live A/B pair:

| Contrast | Mean macro recall change | 98.75% individual interval | Corrections / regressions |
| --- | ---: | --- | ---: |
| B − A | +4.3956 pp | [3.6805, 5.1030] pp | 1,182 / 417 |
| C − A | +4.8712 pp | [4.1566, 5.5825] pp | 1,215 / 367 |
| C − B | +0.4756 pp | [0.1001, 0.8439] pp | 341 / 258 |
| C − D | +0.1764 pp | [−0.0692, 0.4194] pp | 125 / 116 |

These displayed values were checked against the retained packet, not generated by the UI. The explanatory note names individual basic-bootstrap intervals with the four-contrast Bonferroni adjustment, conditional on these fixed fits/classes. The family target is 95%, not 98.75% family coverage. Counts refer to 18,447 paired seed–photo outcomes on 6,149 photographs, not unique corrected photographs. They do not directly equal class-balanced macro-recall change. The C−D interval includes zero; the intended relative-pairing explanation remains unresolved.

Read-only source check:

- Archive: `/Users/virayatta/Downloads/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip`.
- Read in place: `LeafLab_Open_Demo_Expert_Commission_2026-10-30/preview/presenter/data/demo-data.json` and `LeafLab_Open_Demo_Expert_Commission_2026-10-30/evidence/frozen-source-data/flowers/canonical_test_analysis.json`.
- Canonical SHA256: `2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2`.
- The local smoke check hashed the canonical member, rebuilt the A/B projection from its integer counts, rendered the study with the served summary, and asserted all four displayed differences, bounds, counts, headline values, source hash and interval caveats. It passed without the unavailable-data fallback. No network, service request, extraction, journal access or native execution was used.

## Preserved boundaries

All seven protocols, exact recorded pixels, source picker/uploads, Response Reel and all-outcome history, 102-class scores, common-class comparison, ten actual captures, geometry, stored-score branch calculator and deployed 50/50 reset remain. Failures stay visible; no automatic retry was introduced. The tile comparator remains the intact grid. The common lens does not subtract unrelated sources or controls. A selected photo is not represented as whole-study evidence, an edited input does not gain verified truth, and captures are not claimed as per-tile predictions or causal attention explanations.

No model assets, weights, backend routes/FILES allowlist, server startup, native owner/journal, allowance, real browser storage, old demo/workshop routes, PPT, generated guides or package files were edited by this implementation. There was no browser operation, model execution, server restart, commit or push. Local tests use synthetic receipts and mocked device/transport boundaries, not the live service. Main independently owns the live acceptance checks and preserved runtime-state verification.

## Verification

Test-first progression: the initial 11 new checks failed for the reproduced issues/grouping/theme; the two four-contrast checks failed before their renderer existed. The final four announcement/navigation checks also failed against the previous implementation before correction. All 17 added checks now pass alongside the original 76 focused checks.

Focused command:

```sh
node --test --test-reporter=spec apps/decision-playground/flower-lab*.test.mjs
```

Result: **93 tests, 93 passed, 0 failed** (158.670 ms in the recorded final focused run).

Complete frontend command:

```sh
node --test --test-reporter=spec apps/decision-playground/*.test.mjs apps/presenter/tests/*.test.mjs
```

Result: **711 tests, 711 passed, 0 failed** (6,006.015 ms in the recorded final run). This includes the older workbench/presenter regressions. All five Flower Lab runtime JavaScript modules also passed `node --check` after the final code change.

The data readback above passed independently of the synthetic regression fixtures. These checks do not replace Main's actual browser acceptance, screen captures, reduced-motion/keyboard check, human timing rehearsal or a real projector/PowerPoint run.

## Operator path

Open `/flower-lab` on the existing service. Start from a saved whole-image result and name A17/B17. Choose **Keep / Remove**, restore the intended saved region/input if needed, and use **Load saved result** when the exact plan is already recorded. Read both answers, then select one common class. Use **Pull apart** to inspect the actual captures and their source geometry; change the labelled stored-score branch balance and reset to 50/50. Return to the image, show the all-outcome **Response Reel**, then open **Whole study** and optionally its four-contrast disclosure. Return controls retain the selected record/class. Other tools are optional questions, not a mandatory tour, and fresh **Run** remains explicit.

## Changed-file inventory and final code bindings

All paths below are within `apps/decision-playground/`. The seven production files existed before this assignment; only three focused test files were edited. The editor's existing test file was exercised but not changed. This Markdown report is the sole new report owned by this assignment. Pre-existing untracked/dirty files elsewhere remain untouched, so repository status alone is not an assignment-specific diff.

| File | Purpose | SHA256 at static handoff |
| --- | --- | --- |
| `flower-lab.html` | Shared naming, tool groups, scientific identity, study destination semantics | `02ad48d633ded222ad2a5a953c336400f077ee37b00cd7431f9ddb50a6645163` |
| `flower-lab.css` | Shared palette, type, grouped controls and readable states | `07bcc1d4a93d39634ef108332c368431316e14f772733ccf114f924040d52b88` |
| `flower-lab.mjs` | Accurate state/copy, class persistence, full-study binding, guarded study navigation | `0aa6ff5c4679fed916f09acf9bbf10272aaf0aa260c3417cf1beedb0b2f48309` |
| `flower-lab-service.mjs` | Terminal external-owner guard recovery only | `bd6d43209ea87f92f6c0dc86baee22713cc669eeaa276326c903f3b9f61d3fb5` |
| `flower-lab-model.mjs` | Canonical actual-geometry Zoom presentation labels | `4edfac50fcd0eeb4fcf79d6578e79083e87fa150d3f79b4208624880e62ad211` |
| `flower-lab-view.mjs` | Failure/intact-grid wording and validated optional four-contrast table | `1ef4697c3a3bf3a7906b698eb27b93210d3178a3529cb25ed67f478d40cbd46d` |
| `flower-lab-editor.mjs` | Actual Zoom geometry labels on the existing canvas | `31a2b51595cc156d0e181b1f5853a85d37da4edd2a92d750615fbfd789395d00` |
| `flower-lab-service.test.mjs` | Recovery regressions | `6f2232e0c4fc231d840f58ba93c84bee7734e7a8ff472c84d43659b7fd7b9528` |
| `flower-lab-lifecycle.test.mjs` | Announcements, reuse, tiny-source, class restoration and navigation regressions | `7c4ed54eedc6ee829b1e8d976b6c04abd1c7680821e3f178c08487d45399e19e` |
| `flower-lab-model.test.mjs` | Geometry, labels/theme, control copy and four-contrast regressions | `fc6c9173f33393cd818d494a2fb53b2e0924dbb50447de2b8a14490e5ff8a414` |

The approved plan and TDD/verification skills guided the scoped implementation and explicit red/green/source checks. Main's final cross-material/browser review remains the release gate.
