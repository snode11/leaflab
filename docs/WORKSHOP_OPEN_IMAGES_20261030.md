# Open-image Workshop: beyond two fixed photographs

30 October 2026 · additive extension · existing frozen models · local CPU only

**Open:** http://127.0.0.1:53800/workshop

The two reviewed photographs were the initial controlled examples, not a
model limitation. They remain available, but no longer define the image chooser.
The liked Flowers theme, previous `/studio` tools, Tomato demos, PPT and
user-owned browser tabs have not been replaced.

## What is now operable

- **Browse 204 photos:** two existing training references for each of all 102
  Flowers classes. Search by name or identity, never by model outcome.
- **Surprise me:** uniform selection from the full library, independent of
  search filters and scores. Choosing a photo performs no inference.
- **Your photo:** local JPEG/PNG upload, up to 8 MiB / 20 million pixels,
  at least 32 × 32, one frame; at most 16 unique uploads / 128 MiB. Files remain
  on the local machine. Their reference label stays unknown.
- **Analyse whole photograph:** original bytes and a separate lossless PNG
  control, each evaluated by the same frozen A17/B17 pair.
- **Blur & black-and-white:** actual radius-4-pixel Gaussian blur and grayscale
  inputs compared with that photograph's control. These are real completed
  CPU responses, not score animations or substituted study figures.
- Existing free crop, grey cover, three-position sweep, pixel wipe/crop zoom,
  102-score table, ten captured inputs and four-trial tray remain connected.
  The tray can compare different photographs, each with its own control.

Drawing, choosing, viewing, pinning and restoring never run models. Only an
explicit Test action does. Repeated identical completed inputs are reused.
Drafts and previous-photograph responses are labelled separately.

## Scientific boundaries

The library contains **training references, not genuinely unseen examples**.
Neither random selection nor this QA is a representative benchmark. A whole
photograph's reference label does not establish crop-level truth. The Flowers
model must choose among 102 classes, even for unrelated uploads; its raw scores
are uncalibrated. No healthy/background/unknown-rejection capability is claimed.

Input challenges illustrate sensitivity, not attention, causal explanation,
robustness certification or a new accuracy gain. The separate completed
Flowers test study remains available with its original gains and harms.
No Tomato improvement is inferred. No new training is needed for these tools.

## Actual verification

Final generated checks: **147 Python tests passed in 11.32 s; 81 Node tests
passed; module syntax and `git diff --check` passed.** New behavior and the
scoped fixes followed failing-then-passing tests.

Main used owned browser space 39 only. Actual operation covered:

| Area | Observed result |
|---|---|
| Library | 204 entries / 102 classes; search with no matches and two matching photos; loaded thumbnail grid |
| Random | Selected reference-5634 without a model request; no score-based selection |
| Source integrity | Exact source byte hash and dimensions checked before enabling tests |
| Upload | Existing canonical 5091 JPEG exercised local intake; 500 × 791 portrait; reference remained null |
| Failure/repeat | Invalid PNG rejected; duplicate upload deduplicated; source-read 503 disabled testing and preserved the previous named result |
| Native challenges | Eight new paired CPU tests on two additional photos; all outcomes retained |
| Inspectors | Black-and-white wipe, keyboard divider, exact ten inputs, all 102 scores and real class references |
| Tray | Mixed-photo comparison, exact upload trial/bounds restoration and reload persistence |
| Keyboard/motion | Draft movement/resizing, Escape focus return, reduced-motion mode with zero active animations |
| Layout | Portrait fitting repaired without stretching geometry; no horizontal overflow; settled 1600 × 1000 screenshots visually inspected, plus actual 1294 × 853 operation |
| Export | All 24 native JSON receipts, submitted inputs and 480 captured images verified; no filtered attempts |

The browser task finished exactly once with p1 kept for the user, the populated
204-photo library open, and final state 24 completed / 40 remaining / zero
nonterminal requests. No protected user tab was claimed, refreshed or closed.

The eight new pairs were declared before observing their results:

1. Training reference-6736: original, PNG control, blur, grayscale.
2. Existing canonical reference 5091 submitted through upload intake: original,
   PNG control, crop and cover at `[135, 198, 385, 603]`.

The upload is a known training photograph **for this QA provenance**, not an
unseen test. The upload interface correctly does not infer its label. The
grayscale reference retained both labels; the covered upload changed both to
gaura. Neither is promoted as a correction or benchmark improvement.
Eight pairs mean 16 student forwards, zero teacher/controller forwards.

## History, capacity and storage

The actual pre-maintenance baseline was **16 completed**, including the user's
latest cover; this supersedes the historical 15/1 handoff. All sixteen raw
receipts remain byte-identical. A once-only immutable closed-resume extension
raised the **cumulative** allowance from 16 to 64: no count reset, replay or
refund. At final verification there were **24 completed / 40 remaining**.

The first closed maintenance deployed the extension; a second closed maintenance
deployed the save-failure fix below. `resume-3.json` preserves all 24 commands
and states `native_replay:false`. Current local owner is PID 16201, started
30 October 23:29:10 local time, session 87516, bound only to 127.0.0.1:53800.
No native child was active at final verification. The local service waits for
explicit user actions; there is no rental or background training.

Private canonical results remain at:
`/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030`.
The archive and models are reused in place, not copied. Workspace admission is
1 GiB with a 25 GiB free-space reserve; source/next-result writes are bounded.

The verified browser export contained 24 complete records, 5 source records,
2 kept IDs, 48 full 102-score vectors, 192 branch vectors and 480 exact captured
images. Four original/PNG control pairs matched predictions and branch outputs
exactly. All 24 actual submitted transformations and hashes matched.
Export size **45,913,260 bytes**, SHA256
`51b87592d1b062193d346111ad8466788ee11a1922c717625e377556ff7faa54`.
Strict JSON rejected duplicate keys/non-finite constants. Readback proof is
`open-image-export-proof.json`; the redundant export and temporary QA copies
were removed after verification, reclaiming over 46 MB. Canonical inputs,
receipts and the sole admitted upload remain. No checkpoint deserialization
was used for export verification.

## Existing-team review and attribution

Existing CV owner `019fcd54-41c4-7b50-b92d-5dd3b0c8cf07` implemented intake,
transformations and bounded continuation. Existing Presentation owner
`019fcd54-4c7b-7da1-acb1-08202b3e8f60` implemented chooser/upload integration.
Both used the requested 6.1 Sol Max and are frozen. Main integrated pure
contracts, operated actual native/browser checks, and fixed portrait fitting
and long upload display identities without changing immutable source IDs.

One independent existing C review (`019fd56a-5ddb-7562-9ddc-51accdb4b410`, turn
`01a18d55-6f36-7b70-ab51-7c2b9e11ac94`) returned **REVISE C0/I1/M0**. Its I1
identified a durable-intent/input-write failure that could escape live attempt
accounting. Main added two failing regressions, then changed admission so such
an attempt stays counted as `custody_failed`, starts no native model, and blocks
new work. The affected suites passed; the fix was deployed by closed resume.
C's frozen verdict is not relabelled ACCEPT; no second review cycle is claimed.

Internal AI review is not human scientific or visual approval. Prior expert,
team, dataset and photographer attribution is retained. Human presentation
timing and physical-projector rehearsal remain unverified. This source is local,
not newly pushed; no models, results, cache or evidence archive belongs in Git.

## Try it

Browse a class or use your own flower photo → analyse the whole photo → draw a
crop/cover or run blur/black-and-white → slide the Difference lens → compare the
competing classes → keep two contrasting trials → inspect the full experiment
trail and the separate completed study. Do not select only favorable outcomes.

The 50-slide editable PPT and earlier demos are unchanged. These additions
do not require new training, GPU rental, model downloads or a new dataset.
