# Flowers feature transfer — preparation handoff

27 October 2026 · Main · **preparation complete; native GPU validation and training not started**.

**Later 27 October — supplied host checked read-only:** [instance 57958775](FLOWERS_FEATURE_TRANSFER_HOST_57958775_20261027.md)
has the requested RTX 4090, sufficient container RAM/CPU and 100 GB disk. Its
exact current compute-plus-storage rate is US$0.44363/hour, about US$0.89–1.33
for the estimated 2–3 hours before transfers. The checked default environments
need the isolated pinned Python 3.11/PyTorch setup. No project upload, installation
or training has occurred; the original preparation evidence below is unchanged.

## What this experiment will answer

Can a small Flowers recognizer learn more from the stronger teacher's saved,
view-matched features while keeping its deployed architecture unchanged?
This is a new recognition experiment, not a repair of the old adaptive statistic.
No improvement is assumed, and the current demo and historical results stay intact.

The supplied Flowers Repair primary protocol is implemented as a bounded
comparison of four recipes, with three matched seeds each:

| Recipe | What changes | Why it is included |
| --- | --- | --- |
| B | Existing view-matched logit teaching | Isolates the added feature signal |
| C | B plus the existing relative-view objective | Stronger current fixed control; primary comparator |
| F | B plus view-matched feature transfer | Proposed candidate; replaces C's relative objective |
| F_shuffle | F with same-class, different-photo feature targets | Checks whether matching each photo matters |

All 12 fits use the original 20-epoch, 1,700-update recipe. B/C must be freshly
matched within this experiment; their historical results are references, not
substitutes. The longer R/A/N/C and Bridge studies are not rerun. No coefficient
sweep, replacement seed, official-test development or teacher extraction is planned.

## Existing assets and new files

Reuse the original authenticated source, initializer, 2,040 train/validation
photographs and 1,020 per-photo teacher-feature shards. Scoped byte verification
matched **3,111 files / 155,823,307 bytes**. Required assets remain
in their existing canonical locations; none is duplicated into Git or this
worktree. See the [asset report](FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md) for
exact locations, pins, byte-only verification and numerical checks still pending.

The additive experiment lives in
[`experiments/flowers_feature_transfer/`](../../experiments/flowers_feature_transfer/README.md),
with generated tests under `tests/flowers_feature_transfer/`. It contains the
training-only projection/loss, frozen source binding, finite queue, endpoint
export checks and paired analysis. The [preparation contract](../superpowers/specs/2026-10-27-flowers-feature-transfer.md)
records scientific choices; the [implementation plan](../superpowers/plans/2026-10-27-flowers-feature-transfer.md)
tracks verification. The optional adaptive successor is not included.

## Machine and cost before starting

**One RTX 4090 / 24 GB VRAM, at least 32 GB RAM, 6–8 available CPU threads,
50 GB SSD.** A 64 GB host is fine if bundled; 128 GB RAM and a larger GPU are
unnecessary for this design. CPU allocation and image loading matter more than
buying excess RAM. These are engineering recommendations, not measured minima.

Plan **2–3 paid hours**, with a **4-hour allowance** including setup, native
checks and preservation. The prior original twelve fits took 53.79 minutes;
the new fits are estimated at 1–1.5 hours, not yet benchmarked.

Current advertised RTX 4090 rates inspected on 27 October: Runpod Community
$0.34/hour, Vast market median $0.51/hour, Runpod Secure $0.89/hour. Target
approximately **US$1–3 on Community/Vast**; a proposed **US$5 planning envelope**
allows incidental storage/transfer, not an automatic spending authorization.
Deposits, tax, availability and the exact host quote are separate. See the
[compute note and official sources](FLOWERS_FEATURE_TRANSFER_COMPUTE_20261027.md).

## Completion gates

- Source and generated mechanics: **77 tests passed in 22.62 seconds** in Main's
  fresh post-fix combined run (session 95584, exit 0). Fixtures are generated,
  including mocked training/export orchestration, not real fits. Eleven Python
  files also passed AST/in-memory compilation, whitespace and conflict checks;
  the standalone plan command reports training unauthorized and native unverified.
- The [same combined internal CV review](FLOWERS_FEATURE_TRANSFER_REVIEW_20261027.md#same-review-bounded-closure--27-october-2026)
  accepted preparation with **C0/I0/M0 remaining**. Its original findings remain
  in the history: exact paired-count arithmetic now preserves genuine ties,
  and the worker's single GPU-identity query has a five-second/remaining-time
  bound before source/native loading. Neither correction relaxes the study rule.
  Owner test counts overlap the 77 and are not additional independent tests.
- Byte/metadata asset admission: see the scoped asset report; this never means
  real arrays, images or model weights were deserialized on the Mac.
- Native CUDA/numerical/export gates: **not run**. They require a later authorized
  Linux GPU host and must pass before the twelve fits.
- Actual recognition gain, measured new runtime and deployment parity:
  **not established**. No new model or score is presented as a result.

The primary decision is selected F minus C macro recall: mean gain at least
0.5 percentage points, every seed nonnegative, paired 95% interval lower bound
above zero, and authenticated native export parity. Report selected **and** last
endpoints, all seeds, classes, corrections, regressions, NLL and measured cost.
The interval is conditional on three fitted seeds and exposed validation;
it is not independent test confirmation or proof of a true gain above 0.5 pp.

After a later start instruction, bind the actual portable input inventory/config,
all six implementation hashes, exact host/quote and research/preservation windows.
Perform native admission, run the finite queue, verify one off-instance useful
result copy, notify the user and release idle compute under the existing stop policy.
Do not leave a rental running for app work or paper writing. No instance,
transfer, fresh teacher computation, training or provider action occurred here.

## Attribution and limits

External expert: primary proposal. Existing Member A: method/runner/tests.
Existing Member C: asset admission/paired analysis/tests. Existing CV support:
one combined review and bounded finding closure. Main: scope, integration,
fresh combined verification, current-price estimate and handoff. Main removed
the approximately 1.3 MB of reproducible generated-test scratch after verification;
no research assets were deleted. No large assets, model downloads or duplicate
archives were added. Internal AI
work supports methodology, implementation and
reproducibility; it is not student-authorship evidence, human scientific approval,
novelty, improved recognition or an institutional acceptance claim.
