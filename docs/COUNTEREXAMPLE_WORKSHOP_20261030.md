# Challenge the answer — actual image experiments

30 October 2026 · additive local implementation, not a replacement demo.

**Open:** http://127.0.0.1:53800/workshop

**Later same-day update:** [Three additive instruments and current verification](WORKSHOP_INSTRUMENTS_20261030.md).
The current readback is 15 completed / 1 remaining. This supersedes the earlier
ten/six checkpoint below; the instrument pass made no new native request.

The preserved Decision Playground is available at the same service's `/studio`.
The previously requested v2 source/release was pushed separately: see
[published handoff](DECISION_PLAYGROUND_RELEASE.md). This new native workshop
is local and has not been pushed. Existing Tomato/Flowers workbenches, the
original v2 source, expert material and the fifty-slide PPT remain unchanged.

## Decision and purpose

Main combined the supplied expert's **Counterexample Workshop** and
**Evidence Microscope** ideas into one image-operated instrument. The user
explicitly allowed Main's own design decisions. No additional model, training,
GPU, teacher extraction or dataset download was used.

This answers a concrete question that slides cannot operate: *What happens to
the same two frozen students when I change the pixels they actually receive?*
It lets the presenter construct and retain a reproducible input-sensitivity
challenge, not merely change labels on a saved chart.

The Field Detective, new-photograph coach and interactive teaching ideas remain
possible research proposals. They require authenticated same-specimen views,
new evaluated mechanisms or actual learning; this implementation does not
pretend that crops are new viewpoints, or that a moving graphic trains a model.

## What works

- Draw a rectangle directly on either of the two admitted photographs; arrows
  move it and Shift+arrows resize it. Drawing does not run a model.
- **Test this region** submits exact source bytes, a lossless whole-image PNG
  control, the selected crop, and a grey cover over the same rectangle. Already
  tested conditions are reused. Both A17 and B17 receive identical bytes.
- **Try 3 positions** declares the current, left and right crops before running
  them. It retains every result, not only changed labels or favorable outcomes.
- Large paired cards show actual classes and uncalibrated scores. The pinned
  control's leading class is also tracked on a shared 0–100% rail, so a changed
  top score is not confused with the change in the *same* class's score.
- **Unfold actual inputs** reveals the ten real captures from that submitted
  image. **All 102 scores** retains complete A/B and control vectors.
- The trial ledger retains exact source, input, geometry and request identities.
  A result belonging to another photograph or earlier draft is labelled as such.
- Export includes every accepted condition, full results and the declared plan.
  Interrupted responses recover by reading the same ID, never repeating POST.
- Flowers typography, ivory/forest/lilac/terracotta palette, large photography,
  purpose-linked reveal motion, visible focus and reduced motion are preserved.

## Actual verification, not just code checks

Main operated the real browser in owned space37. User-owned demo spaces and
unsaved work were not claimed, refreshed or closed.

| Check | Actual outcome |
|---|---|
| Source photographs | Exactly Flowers74 and4; existing hash-bound originals |
| Completed input pairs | 10; six on74 and four on4 |
| Native work | 20 student forwards; zero teacher/controller forwards; CPU only |
| Original/PNG controls | Both sources' RGB pixels, ten captured pixel sets and all A/B prediction vectors match exactly |
| Main interaction | Real pointer crop → both models → actual results → ten captures →102 scores |
| Declared sweep | Three crops of74; original/control/first crop reused; two new pairs only |
| Unfavorable example |4's whole-image A match/B miss remains visible; crop/cover do not hide it |
| Lost response | Browser deliberately dropped the reply **after** real acceptance; GET-only recovery; one POST for that ID |
| Known rejection | Generated413 before network admission; pending clears only for explicit same-ID nonadmission; later explicit cached review works |
| Reload/navigation |10 trials, selected result and remaining6 attempts restored; `/studio` detour and browser return preserve workshop state |
| Keyboard/motion | Move/resize works; Escape returns focus from dialogs; reduced motion had zero active animations |
| Desktop visuals |1440×1000 and1920×1080 actual screenshots inspected; large labels34/42px and scores44/54px |
| Narrow equivalent |960×540 has no horizontal document overflow; not a physical-projector or native-zoom certification |
| Final automated checks |53 Node and68 Python, including20 new Python and9 new Node checks |
| Export readback | Strict JSON; all10 records identical to native receipts; submitted SHA256 and closed native identity/output validators pass |

Both admitted originals are667×500. Photo74's tested cover changed A from
hard-leaved pocket orchid to foxglove while B retained passion flower. Photo4's
cover changed A from passion flower to love in the mist and B from great
masterwort to gaura. These are observed sensitivities, **not verified crop
corrections or botanical explanations**. Photo74's three declared crops all
changed at least one top label; that does not estimate a population rate.

Measured internal paired native times were1.60–2.48s. These exclude worker
startup, HTTP, UI and validation and are **not** an end-to-end latency claim.

## Independent review and failure-path repair

Existing CV/PyTorch owner `019fcd54-41c4-7b50-b92d-5dd3b0c8cf07`, requested
6.1 Sol Max/default tier, supplied one combined source review:
**REVISE C0/I2/M0**, turn `01a18cc1-241e-7072-ab89-17e261123144`.
The reviewer accepted the bounded transform/scientific approach for these two
trusted photographs, not arbitrary uploads or native runtime certification.

Main closed both Important findings with failing-then-passing regressions:

1. An exception after native acceptance no longer converts the job into a
   false terminal refusal. The same ID remains owned and queryable; uncertain
   admission blocks new work and never repeats or refunds the attempt.
2. A proven rejection before the intent/admission boundary now carries exact
   same-ID nonadmission metadata. Only that outcome releases UI pending state.
   Generic errors, lost transport and404 lookups never imply safe resubmission.

Main also added explicit closed-journal maintenance resume. The first owned
server closed with `native_closed:true, commands:10`; all input hashes and
terminal receipts were admitted into the new server with **10 preserved /6
remaining**, no replay or limit reset. Missing closure, unfinished custody,
changed input bytes and a second concurrent resume are refused. No production
model source was changed. This is Main's verified closure of the findings,
**not a second reviewer ACCEPT or human scientific approval**.

## Storage and runtime handoff

One canonical private journal:

`/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030`

It contains one immutable intent, exact submitted input and terminal receipt
per accepted command. The active service is loopback-only on53800; no native
child remains active at handoff. A fresh model request occurs only after the
user explicitly tests a new condition. The bounded owner has six paired tests
left. Cached reviews, scores, captures and export consume none. Do not reset or
create another owner just to evade this limit.

The browser export was22,653,522 bytes, SHA256
`e87df44a523c7748406bd56b215e326ea4f9c256b707cda36dfec492df39e949`.
It was independently read back, then its redundant QA copy removed; the exact
original receipts remain and the app can export them again. Models and evidence
ZIPs were reused in place; nothing bulky enters Git. Initial256MiB storage
admission passed. Final unique private workspace is under30MiB.

For a teammate, the published retained `/studio` needs no ML environment.
This **optional native workshop** additionally needs the already-authorized
canonical pinned A17/B17 assets and matching local Python3.11/torch2.11 runtime.
It is not made portable by copying private weights into Git. Launch interface:

```sh
python -B tools/serve_counterexample_workshop.py \
  --archive /path/to/existing/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --assets-root /path/to/existing/verified/project-assets \
  --workspace /path/to/new/private/session --port 8769
```

The owner may be explicitly resumed with `--resume-closed` **only after a
verified native closure and complete journal**; its cumulative cap remains.
Never point a new launch at the active workspace. No model acquisition,
environment installation or repeated asset extraction is part of this handoff.

## A meaningful presenter route

1. Start with74's full image: A misses the source reference while B matches.
   Explain that the training differs, but the architecture and current pixels
   are held fixed.
2. Draw around the center and test. Keep and cover are different interventions;
   show the actual submitted input beside the returned classes.
3. Move the region and run the declared three-position sweep. Compare the whole
   trail, including unchanged or failed conditions if present.
4. Unfold one result's actual ten inputs. Explain what pixels were processed,
   without claiming a tile-level answer or attention explanation.
5. Switch to4, the recorded regression. Show that better average teaching is
   not a guarantee for an individual photograph.
6. Open the retained Decision Playground's class lens and full-study anchor:
   **86.82%→91.21% mean macro recall**, with **1,182 corrections and417
   regressions** across three fits. Keep the exploratory two-photo challenges
   distinct from the6,149-photo official test.

This supplies multiple meaningful operations; no measured five/ten-minute
human rehearsal is claimed. The visible model loop is not training.

## Limits and next handoff

No new training is needed for these tools. General robustness, unknown/healthy
rejection, lesion detection, multi-photo aggregation, view-budget efficiency
or interactive learning remain separate evaluated research questions. New
photos and labeled crop judgments would be needed before broader conclusions.

Main owns implementation, actual browser/native verification and documentation.
The external expert retains concept credit; existing team retains model,
adapter, study and data credit; photographers retain original attribution.
Affected rubric: meaningful demo operation, experimental reasoning,
reproducibility and accurate interpretation—not a new accuracy contribution.
Human rehearsal, projector readability and aesthetic acceptance remain open.
The current demo/PPT are preserved; no automatic training, GPU or promotion.
