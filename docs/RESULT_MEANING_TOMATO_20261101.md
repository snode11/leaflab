# Tomato result meaning — Task 1 handoff

Date: 1 November 2026 (Asia/Shanghai). Owner: [Member B] — Vision-Language
Models and Prompting. **DONE: focused software candidate frozen for Main's
combined review and browser acceptance.** No new empirical result is claimed.

## Authority and rubric impact

Implemented only Task 1 of the approved
[plan](superpowers/plans/2026-11-01-result-meaning-spatial-evidence.md), against
the [design](superpowers/specs/2026-11-01-result-meaning-spatial-evidence-design.md).
Main/CV own the context and spatial-evidence slices. The PPT, native service,
scientific protocol and shared project records are outside this delivery.

Rubric relevance: usable Prototype Demo, Implementation Efforts, reproducible
result identity, and clear method communication. A score ranking is separated
from explanation quality, diagnostic confidence and representative accuracy.
No grade, institutional approval or new scientific finding is implied.

## Delivered behavior

- Each retained whole/crop result shows its native winner, runner-up and raw
  top-two gap. The incoming class ID remains authoritative, including an exact
  tie. Equal runner-up scores use the existing class order deterministically.
- Derivation uses the unrounded incoming three-score vector. Existing cards,
  all three score rows and their four-decimal 0–1 formatting are unchanged.
  A compact labelled table shows four-decimal percentages and pp gaps. One
  closed **Exact score gaps** disclosure retains each full raw 0–1 subtraction,
  including its operands; this is not a difference of rounded screen values.
  No softmax, vector edit or confidence cutoff is added.
- The generated near-tie example 50.0079% / 49.8230% visibly shows a **0.1849
  percentage-point** gap. Exact ties explicitly retain the native winner.
- One short factual takeaway states native-label and runner-up changes plus
  formatted pp values (whole → crop), without IEEE decimal tails, only
  when both completed inputs are current under the existing session predicate,
  have matching captured photo versions, and have the same captured original
  SHA-256. It never claims that a wider gap or changed label improved accuracy.
- Missing/nonfinite rankings remain unavailable. Changed drafts, failed later
  attempts and new photo selections cannot acquire the older pair's takeaway.
  Previous completed rankings, captured bounds and scores remain retained and
  explicitly labelled previous; there is no new result for a draft.
- The short heading is **How close was the top choice?** The visible table
  labels Input, Native winner, Runner-up and Gap (pp). Exact ties remain explicit.
- One marked CSS block scopes the interpretation to native Tomato presentation.
  It uses readable 16px text, normal wrapping and existing colors, with no new
  scrollport, fixed height, animation, module or dependency.

## Evidence and verification

All examples are generated score/receipt objects. Tests call the real rendering
functions and existing PresenterSession predicates/setDraft; no image decoding,
real input, browser, model or native job is involved in this assignment.

Focused TDD command:

    node --test apps/presenter/tests/presenter-view.test.mjs

- Existing baseline: **6 passed**.
- Attributable RED before production: **13 failed / 6 passed**.
- Initial GREEN: **19 passed**.
- Coverage includes near tie, exact tie with a non-first native winner,
  same-label changed runner-up, changed label, missing original/crop, NaN and
  Infinity refusal, changed draft/photo, failed later crop and wrong source hash.
  Input objects and the old completion/bounds stay unchanged. A transport trap
  confirms rendering does not fetch. The previous no-result, saved/unavailable,
  crop-overlay and Flowers rendering checks remain green.
- A test expression initially matched the suffix of a valid 80.0000% score in
  the other, present result. It was narrowed to the unavailable-result paragraph;
  this corrects test scope without relaxing production behavior.

## Compact default follow-up (same Task 1)

Main's browser QA reported the initial interpretation was 399px tall at
1440×1000, with correct scientific values but excessive default text and IEEE
tails. Main also reported its actual crop gap as 0.1850pp; the generated near-tie
fixture is independently 0.1849pp. Those are distinct inputs, not a discrepancy
to normalize. B did not open the private screenshot, real records or browser.

The revised default uses two labelled input rows, short four-decimal pp contrast,
and one native closed disclosure for exact equations. No native winner,
top-two derivation, strict current/same-source pairing predicate, three-score
table, card, state or transport behavior changed. The compact CSS preserves
16px labels/numbers and natural wrapping rather than shrinking or hiding text.

Revision TDD: baseline **19 passed**; revised assertions **8 failed / 12 passed**
before production; GREEN **20 passed**. The added compact contract verifies
one four-column/two-input table, one closed Exact score gaps disclosure, all raw
operands/differences retained there, and no long raw gaps in default prose.
The factual generated contrast is 3.0246 → 0.1849pp. Existing tie, runner-up,
missing, nonfinite and stale/failed binding tests remain green.

Final focused command after this follow-up:

    node --test apps/presenter/tests/presenter-view.test.mjs apps/presenter/tests/presentation-bundle.test.mjs

**24 passed, 0 failed, skipped or cancelled.** The existing bundle tests rebuild
in memory twice, compare exact served bytes, verify all 12 authored-source
hashes and seven exports, and allow only the existing /demo.mjs external import.

Three JavaScript syntax checks passed for renderer, rendering test and generated
entry. Static reconstruction of the pre-existing renderer (remove only the new
private interpretation helpers and their single call) reproduces its exact
prior SHA-256: 5e65f010f7ade98c9b763caf635b5d39d8690f90d70f57ffc1b63dacad00e02f.
Thus pre-existing image/card/matrix/Flowers rendering code is unchanged.
CSS outside the marked block is byte-identical to the task-entry snapshot.
Whitespace/line endings are clean; no build temporary remains.

No broad suite was rerun: Main owns the one combined verification. The supplied
471-pass baseline and service generation 12 / 77 used / 51 remaining are
historical context from Main, not B-queried runtime authority or current counts.

## Frozen files and bundle

Only these five paths belong to this milestone:

| Path | SHA-256 |
| --- | --- |
| apps/presenter/presenter-view.mjs | 2f20f84a2ef8ac68531a850cfaa8d27ae81e63061c06cb64a96b9b6a4f14276d |
| apps/presenter/tests/presenter-view.test.mjs | c0b7760b4d9d4e2e177e19da188f8d28a00b6c15ac91b87a37c13099d9631b3c |
| apps/decision-playground/demo.css | d921c07df6b9a2b57e99856ca0f2a208a9a24b74c10f68e254bbaafb98150611 |
| apps/presenter/presentation-mode.mjs | 2b616b82cd0a6f46d0d42fbdd4e76f55357ef6878939e5a3dc18fa225b8da007 |
| docs/RESULT_MEANING_TOMATO_20261101.md | This handoff |

The served entry is **230,736 bytes**. This compact follow-up was rebuilt once
on disk with the unchanged existing builder (the preceding implementation had
its own single build):

    node tools/build_presenter_entry.mjs

Its 12-source embedded manifest is preserved. Only presenter-view.mjs differs
from the preceding 230,270-byte cd8e593b… entry; the other 11 source hashes are
unchanged. Native transport, session, restoration, bootstrap, model pins and
score arithmetic therefore retain their prior compiled bytes. No separate
served file or dependency is required. The current CSS hash covers this exact
snapshot; future separately owned CSS changes need their own provenance.

Storage preflight passed with a bounded 2 MiB additional-write estimate. There
was no archive/package, data/model/cache copy, installation or bulk operation.

## Assumptions, limitations and self-review

Incoming records have already passed the unchanged native admission/identity
contract; this pure display is not a replacement ingestion validator. The
nonfinite fixtures prove the new interpretation refuses malformed scores, not
that another invalid record should bypass upstream validation. Existing class
labels and their order remain authoritative.

Raw gaps reflect the supplied JavaScript numbers; IEEE-754 tails remain available
only in the opened exact-gap disclosure, not the default takeaway. Percentage
labels and pp contrasts are display formatting only,
not calibrated probabilities, significance, diagnosis or recovered higher-precision
model values. Crop truth and own-photo truth remain unknown under the existing
limitations. No new accuracy/performance or explanation claim was introduced.

Self-review checked scope, source/draft/result identity, exact ties, runner-up
ties, missing/failed separation, HTML escaping, unchanged values, explicit
uncalibrated wording and reproducible bundling. No transport, session/state,
model/math implementation, Python, other owner's source, PPT or shared record
was edited. No browser/native/model/real-image/network/SSH operation, staging,
commit or push was performed. Mixed worktree changes were preserved.

Next handoff: Main Supervisor integrates the three owned slices and arranges
the existing C's single combined review. Main alone preserves the current
display and verifies actual native whole/crop meaning, stale-draft return,
keyboard/readability and both desktop sizes before final acceptance. Browser
layout/height of the compact revision, physical projection and human rehearsal
remain unverified by B. This is the only late B delta; it is frozen for Main/C.
