# Team Demo & Light Table Iteration Logs (26–27 October 2026)

Consolidated QA, review, verification, trace-fix, restoration, and clarity logs from the 26–27 October 2026 Team Demo and Light Table iterations.

Merged from **11** original documents (full text preserved losslessly).

## Contents

- [TEAM_DEMO_ADAPTIVE_WORKBENCH_20261026.md — Adaptive experiment workbench: delivered change](#team_demo_adaptive_workbench_20261026md-adaptive-experiment-workbench-delivered-change)
- [TEAM_DEMO_POLISH_TRACE_FIX_20261026.md — Focused polish: native pixel-trace fix](#team_demo_polish_trace_fix_20261026md-focused-polish-native-pixel-trace-fix)
- [TEAM_DEMO_REVIEW.md — A-087 — Combined teammate-demo review](#team_demo_reviewmd-a-087-combined-teammate-demo-review)
- [TEAM_DEMO_VERIFICATION.md — A-087 — clean teammate delivery verification](#team_demo_verificationmd-a-087-clean-teammate-delivery-verification)
- [TEAM_DEMO_PUBLICATION.json](#team_demo_publicationjson)
- [TEAM_DEMO_RESTORATION_20261027.md — Previous Flowers version restored — 27 October 2026](#team_demo_restoration_20261027md-previous-flowers-version-restored-27-october-2026)
- [LIGHT_TABLE_DEMO.md — LeafLab — the seeing & teaching lab](#light_table_demomd-leaflab-the-seeing-teaching-lab)
- [LIGHT_TABLE_QA_20261027.md — Connected desktop light table — implementation acceptance](#light_table_qa_20261027md-connected-desktop-light-table-implementation-acceptance)
- [LIGHT_TABLE_REVIEW_20261027.md — Botanical light table — combined source, evidence and presentation review](#light_table_review_20261027md-botanical-light-table-combined-source-evidence-and-presentation-review)
- [LIGHT_TABLE_CLARITY_QA_20261027.md — Desktop demo clarity — verified correction pass](#light_table_clarity_qa_20261027md-desktop-demo-clarity-verified-correction-pass)
- [LIGHT_TABLE_CLARITY_REVIEW_20261027.md — Light Table final clarity review — 27 October 2026](#light_table_clarity_review_20261027md-light-table-final-clarity-review-27-october-2026)

---

## TEAM_DEMO_ADAPTIVE_WORKBENCH_20261026.md — Adaptive experiment workbench: delivered change

> Original path: `docs/TEAM_DEMO_ADAPTIVE_WORKBENCH_20261026.md`

## Adaptive experiment workbench: delivered change

26 October 2026. Baseline `d9c3363f9f0416b17b4b1472c6905948cf8cea70`.
This is a functional addition to the same full app, not another standalone
prototype or a claim that an experiment became positive.

### What is now different

Flowers → Adaptive opens an inspectable comparison before the old criteria panel:

- All twelve saved R/A/N/C × seed 17/29/43 endpoints on a common labelled ruler.
- Endpoint scores or descriptive same-seed differences against Random.
- Separate accuracy/macro-recall fields, individual seed/all-three selection,
  pinned recipe details and exact paired table values.
- Clicking a plotted run or pressing Enter/Space pins that exact method and seed.
  Hover/focus preview is separate from committed URL selection.
- Receipt/Back preserves all four `bench_*` selectors. Missing, duplicate,
  wrong-identity and nonfinite values remain unavailable, never zero/partial means.
- A source-bound “Why nearly zero?” disclosure separates feedback qualification
  from recognition accuracy and explains the newly checked assay limitations.

Tomato remains the default. The Flowers theme, existing tools, separate study
populations, 12 endpoints, continuations, nine time brackets, original criteria,
uncertainty and four negative requirements remain intact. No dataset, dependency,
model, inference or training setup was added.

### Verification actually performed

Main's final complete frontend run: **796 passed, 0 failed/skipped/cancelled**,
4.010 seconds. Typecheck and build exited 0. The new workbench has 16 focused
tests, with test-first failures for missing functionality and subsequent fixes.
Main's selector integration was RED 2/22 → GREEN 24/24; scene integration,
compact copy and source-bound diagnostic also had observed RED/GREEN checks.

Actual Python-backed Chromium browser checks on the served build:

- Endpoint → paired switches real values and axis; all 12 run identities remain.
- Additive hover previews without changing pinned Nested; click commits.
- Metric/seed selectors change the exact displayed source pair.
- Clicking Cubic seed 43 pins `flowers_adaptive:C:43` against Random seed 43;
  Space on Nested seed 43 pins its exact point and retains keyboard focus.
- Receipt URL and Return restore paired/accuracy/seed43/N, not a default view.
- The assay diagnosis opens with its training-probe explanation.
- Fresh `/contact/` starts `#/tomato/live`, with no inference action.
- At 390 and 320 CSS px, body width equals viewport width; reduced-motion
  readback is true. The plot and wide tables use labelled local horizontal
  scrolling, not whole-page overflow. Selected source points and table rows stay.

Main inspected actual desktop and narrow screenshots. Proof is outside Git in
the canonical project's `outputs/adaptive_workbench/20261026/acceptance/`.
Human/projector/native Safari/full assistive-technology acceptance is not claimed.
Unchanged export/other-surface checks from earlier versions are historical, not
newly claimed complete end-to-end repetitions.

Member C's final code/scientific review: internal **ACCEPT C0/I0/M0**; no files
changed by that review. This is not independent human scientific approval.

### The result investigation

The [saved-data diagnosis](../../research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md)
records the new audit. Main independently reran the 2,796-episode recomputation
and verified exact agreement with its frozen JSON and original assessment.
No saved-data arithmetic/denominator repair was found. Training-probe saturation
and the small, one-update auxiliary intervention are measurement-design limits.
Any different probe/objective pilot is a new experiment, not an improved result
that can be reconstructed from these logs. No pilot or GPU rental was started.

### Delivery/storage boundary

Useful preview: port 64994, separate `LeafLab-Adaptive-Workbench-20261026`
application-support build/workspace; original 64993/58815/51599 sessions untouched.
Entry `index-Cdb3DXLq.js`, style `style-CVTMJ3Dz.css`. All 16 served assets,
10,286,891 bytes, matched manifest size and SHA-256 over actual HTTP requests.
Existing Vite large-chunk/runtime-font warnings remain; successful delivery is
not a bundle-optimization claim.

Only source/tests and small Markdown records belong in Git. Temporary 76 private
fixture copies, the dependency symlink and duplicate checkout build are cleaned
after verification, with archive recoverability checked. The useful preview,
canonical evidence/dependencies, reproducible audit and existing user work stay.
The same private teammate sidecar suffices; the deeper raw audit is explicitly
separate retained evidence, not a newly required app dependency.

---

## TEAM_DEMO_POLISH_TRACE_FIX_20261026.md — Focused polish: native pixel-trace fix

> Original path: `docs/TEAM_DEMO_POLISH_TRACE_FIX_20261026.md`

## Focused polish: native pixel-trace fix

Date: 26 October 2026. Source baseline: `1add6269ca9d4f83fe2959650a3c6dff26932a64`.
This is a bounded repair of the existing Claim Test / Flowers-themed demo, not
a new design or experiment. Tomato remains the default. Saved predictions,
scientific values, populations, unavailable-asset states and provenance are unchanged.

### What was actually wrong

The exact-input inspector's captured-pixel animation could appear below the
tool instead of travelling between its two image panes. A real browser exposed
the cause: native `DOMRect` dimensions are inherited accessors, not enumerable
own properties. Spreading a rect silently omitted the target's box. The ghost
therefore received no `left`, `top`, `width` or `height` CSS values.

The production repair copies those four measured fields explicitly. It keeps
the same selected capture, exact pixels, 240 ms motion, cancellation rules and
stationary destination. No CSS theme, recognition result or crop geometry was changed.

Two regression cases now use prototype-backed, non-enumerable DOMRect getters,
covering both capture and crop paths. The capture case failed before the fix
(1 failed / 24 passed), then the file passed all 25 tests. Focused preservation
checks passed all 55 tests.

A separate test-only CSS hook also needed repair: its synchronous pass-through
load hook could reject a legitimate null CommonJS source from the JSX runtime.
The test now resolves only `.css` imports to an empty module, leaving other
module loading untouched. All rendering, zero-native-call and cleanup assertions
remain. This was not established as a Node-26-only defect or cache corruption.

### Fresh verification

- Main's final complete frontend run: **776 passed, 0 failed/skipped/cancelled**,
  Node 26.4.0, 5.217 seconds. Typecheck and production build both exited 0.
- Member C independently ran the final suite on Node 23.8.0, 24.19.0 and 26.4.0:
  **776 passed** on each. Existing locked dependencies were reused, not installed again.
- Member B reviewed the final three-file patch: internal **ACCEPT C0/I0/M0**.
  This is an AI code review, not independent human/scientific approval.
- The deployed build's 16 assets, **10,262,750 bytes**, were fetched from the
  actual server and matched their allowlisted sizes and SHA-256 values.
  Build warnings about runtime font resolution and large chunks remain;
  successful asset delivery is not a claim of bundle optimization.

Browser checks used a clean, separately owned Chromium workspace against the
actual Python-backed app, without touching the user's original tabs or workspace:

1. Tomato saved comparison: actual crop hover stays transparent; hover does not
   commit selection. The earlier-region center overlaps the selected region,
   so its exposed area was used for the hover check.
2. Explain / capture 8: native DOMRect has no enumerable keys, yet the fixed
   ghost receives a 118 × 118 px box and appears between the correct panes.
   Selected output pixels match capture 8. Before/after screenshots were retained.
3. Thumbnail error/retry, rapid 9 → 2 selection and Home/End keyboard checks:
   selected capture, branch, focus and all nine raw score strings remain coherent.
   The thumbnail error was deliberately injected as a test, not a real corrupt asset.
4. Historical graph → 14 Compact-only cases → T002 facts → close: the exact
   14-record filter survives. Hovering Qwen-only's two cases does not change the
   committed group. Missing original T002 stays explicitly unavailable; no
   generated photograph is substituted.
5. Flowers control lens: common −1 to +6 pp and detail −0.5 to +0.5 pp rulers
   show the same C−D estimate and interval. The interval crosses zero; unresolved
   pairing benefit is not equivalence. Returning restores the caller's C−B selection.
6. All four adaptive interpretations retain their separate requirements,
   observations and consequences. The Bridge stays a separate 1,020-photo
   validation supplement: six new fits / twelve reused endpoints, not equal cost
   or a repair of the failed adaptive criteria.
7. Narrow emulation: 390 px with reduced motion enabled and 320 px with normal
   motion both had body width equal to viewport width, no lingering ghost and
   unchanged selected capture/scores. These were actual readbacks, not assumed
   device settings. Desktop interaction screenshots used the browser's actual
   1294 × 853 viewport.
8. Research index: all 38 records remain separated into 18 Tomato, 15 Flowers
   and 5 historical records. Finish opens the bounded conclusion; Resume returns
   to the originating research-index view.

Earlier A-086 checks of exports and other untouched surfaces remain historical
evidence, not newly rerun checks. Native Safari/WebKit, physical phones/projectors,
full assistive-technology review and a new viewer's five-second comprehension
test remain open human/platform acceptance gates.

### Delivery and storage

The updated local preview uses a separate application-support build and workspace:
`LeafLab-Polish-Trace-Fix-20261026`, port 64993. Its entry bundle is
`index-CVel-R8C.js`; existing `style-BIiqhrks.css` is unchanged. The original
58815 and 51599 previews and their saved work were preserved.

Private browser proof is kept outside Git under the canonical project's
`outputs/advanced_polish/20261026/trace-fix/`. Only the three small source/test
changes and this report belong in the commit. After verification, 76 temporary
private inputs (17,204,195 bytes), the dependency symlink and the duplicate
checkout build (17 files, 10,266,125 bytes including its manifest) were removed;
the single useful application-support preview remains available. Canonical
evidence, installed dependencies and existing release archives are not removed.
All removed input bytes were first checked against the existing expert archive;
the 30 corresponding files present in the canonical checkout were also verified
and left intact. The initial cleanup refused before mutation when generated
caches were absent from that checkout, then proceeded only after archive-based
recoverability was verified. Screenshots and receipts were moved, not duplicated.

No new inference, training, model download, GPU rental, dataset upload or provider
action was performed. This repair needs no new training and does not claim to
improve late-blight recognition or turn a negative research result positive.

---

## TEAM_DEMO_REVIEW.md — A-087 — Combined teammate-demo review

> Original path: `docs/TEAM_DEMO_REVIEW.md`

## A-087 — Combined teammate-demo review

26 October 2026 · `[Member C] — Evaluation and Reproducibility`

**ACCEPT — Critical 0 / Important 0 / Minor 1 (nonblocking preserved-source formatting).** Final disposition: 26 October 2026, for the reviewed teammate-demo publishing candidate. The genuine clean-publisher startup defect is closed; no material code, private-payload or reproducibility issue remains in the assigned scope. This is the one combined A-087 review, not an A-086 replay or another approval loop. Commit/push, private release upload and remote/readback verification remain Main-owned actions and are **not claimed performed** by this review.

### Authority and boundaries

Authority: [team-demo handoff plan](../design_specs_and_plans_202610.md#2026-10-26-team-demo-git-handoffmd--a-087--teammate-ready-demo-and-github-handoff), Main's scoped assignment and the existing role/result/handoff/storage rules. The user authorized teammate reproducibility and a normal commit/push to the existing **private `oba00/leaflab`** repository. Main owns Git, private release publication, clean setup and runtime/browser evidence. C does not independently certify repository membership, photographer permissions or institutional approval.

Canonical source remains separate from the native publisher at `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`, based on `origin/main` rather than merging unrelated canonical history. C performed source/descriptor/document inspection only and changed **only this report**. No Git, browser, runtime startup, native/model execution, dependency installation, upload, new archive, private payload copy or new agent was operated by C.

### Inspected source and contracts

#### Main installer and generated tests

`tools/team_demo_assets.py:33–64` validates the descriptor shape, exact built-in count/size types, member names, lowercase SHA-256 fields, duplicate paths and bounded file/total/archive sizes. Member names are portable relative paths in the admitted evidence locations, not arbitrary source destinations. The committed descriptor is the trust anchor; a user-supplied replacement descriptor is not an independently approved evidence source.

`tools/team_demo_assets.py:113–140` verifies archive identity, exact ZIP member-set/cardinality, non-directory/non-symlink headers, supported unencrypted compression, member sizes and payload hashes before creating payload directories. All existing destination conflicts are checked first. Static parent/final symlink or nonregular destinations refuse; existing identical bytes are reused. Storage admission uses the missing payload bytes plus a bounded temporary-file allowance before payload writes.

`tools/team_demo_assets.py:145–160` uses an owned temporary file, flush/fsync and an exclusive hard link rather than replacing a user file, then verifies the installed set. Installation is per-file and retryable, not an all-files transaction. No malicious same-user concurrent filesystem-substitution or power-loss durability certification is claimed. The normal local setup contract is not a new research-state owner.

`tests/leaflab/test_team_demo_assets.py` contains generated fixtures for identical/idempotent install, unchanged existing modification time, archive/member hash and size failures, duplicate/unlisted/traversal/source/model/symlink members, existing conflicts/parent symlinks and storage refusal before payload directories. Main reports **12 attributable RED failures → 12 GREEN passes**. C inspected the tests and source; C did not rerun them or confuse generated transport success with real saved-evidence availability.

#### A's exact optional readbacks

- `src/leaflab/app/tomato_review.py:155–183`: optional loose historical JPEGs remain bound to the existing pinned selection/coverage join, original byte count and SHA. Only genuine absence falls back to the old archive. A present corrupt/symlink/nonregular input is not silently substituted. No whole 60 MB TAR is necessary for the ten exact sidecar photographs.
- `src/leaflab/app/context_demo.py:126–168`: optional cached PNGs are authenticated with the frozen scored `input_sha256`, PNG/IHDR dimensions and 256×256 authority. Only genuine absence enters the existing original/mask reconstruction. A present invalid cache refuses; it does not manufacture another input. Pinned cohort/outlines/scores/summary, label order, outcomes and existing reconstruction checks remain intact.
- The new generated endpoint cases exercise valid exact readback and corrupt/oversized/symlink/dangling/directory/FIFO refusal. Source inspection shows no change to scientific pins, prediction values, trained checkpoints, parser/metric rules or population definitions.

#### B's teammate command surface

The current [guide](../../guides/TEAM_DEMO.md) provisions the private sidecar before tests and uses **build → typecheck → full frontend tests**. Its explicit local `.venv`/`LEAF_PYTHON`, CONTACT build root and separate teammate workspace avoid requiring an owner Downloads/design ZIP/private runtime path. The CONTACT wrapper forwards that Python path to the existing LeafLab launcher; no implicit model/runtime installation is introduced. C checked the root-entry seam: `contact.py` includes `/` in `ENTRY_PATHS`, and the server admits the built CONTACT asset before the legacy static page, so the launcher's root URL is not inherently the old upload-first UI. A manual loopback server path and unverified native-Windows/WSL limits remain explicit. `npm run dev` is not misrepresented as the complete Python-backed demo.

`pyproject.toml` pins the demo-test extra to pytest 8.4.1/Pillow 12.2.0 and includes emitted TXT assets as package data. The actual current manifest, not an old exact-three-glob assertion or speculative raster globs, determines wheel membership: Main confirms botanical PNGs are inlined in JS. Actual wheel-byte verification is required below; an artifact filename or glob alone is insufficient.

### Private asset and Git boundary

C parsed [the descriptor](../../team_demo_assets.json) without reading/copying the raw payloads: **76 unique and casefold-unique paths, 17,204,195 payload bytes**, each within the declared file/hash bounds. Included are **10 historical photographs / 717,276 bytes** and **36 scored Context PNGs / 2,769,018 bytes**. The declared ZIP is **11,709,350 bytes**, SHA-256 `d79cd86743b98766e543f77a77c715698a8cd694ef36d2c1e11a572e661f1a07`. These descriptor-coherence checks are not a second archive checksum or a fresh scientific recalculation.

The private set includes native-session raw JSON, retained Flowers/readback payloads, scored input images and the two raw retained TXT files. These are **not Git-admissible simply because some are small**. They belong only in the explicitly authorized bounded asset on the same private repository's release. No weights, model/dataset archives, full training corpus, rental tree, optimizer, credential, environment or build cache is admitted.

The current `.gitignore` excludes the generated CONTACT build, both raw retained TXT files, transport downloads and working outputs; it opens exact reviewed compact catalog/Bridge receipts rather than whole output trees. Actual final index/ignore proof remains Main's gate. C has not run Git commands or assumed a text rule proves the real index.

Rights distinction: the sidecar intentionally contains **selected source/demo photographs and derived inputs**. “No datasets” must mean no full source/training datasets or dataset archives, not literally no dataset-origin photographs. Private membership is access control, not a new public redistribution licence. Preserve the source/publisher/reference-tier/rights notices; do not infer public-release, institutional or new model/data-acquisition authority from this technical review.

### Clean-publisher evidence and open blocker

Main-reported evidence so far:

- Main corrected the interpreter provenance: the fresh publisher venv is **Homebrew Python 3.11.10**, while the prior canonical runtime is **3.11.15**. Both meet Python 3.11+, but they must not be conflated. Its editable import points only to publisher `src`; Torch/transformers are absent. The pinned demo-test extra and locked Node dependencies were installed in the isolated publisher, not substituted from the canonical environment. C read the updated guide and confirmed that it now retains this distinction.
- Actual sidecar installation/verification: 76 files, 17,204,195 bytes. Main reports every private member remains ignored. The single ZIP is outside Git and has not yet been uploaded.
- Build/typecheck and **774 frontend passes, zero failures/skips**, 5.062 s, with publisher `LEAF_PYTHON`; actual j6 manifest has 16 assets/10,262,703 bytes. These are clean-publisher results, not the canonical A-086 764 claim. Expected large-chunk/runtime-font warnings remain qualified.
- Pre-DNS-correction wheel: 7,323,422 bytes, SHA-256 `0a28fafd9a15b3473089183fb274c0e85329c38b8adf5639ed4e9de49d62bc56`; this is historical, not the final artifact. The rebuilt final wheel is **7,323,559 bytes**, SHA-256 **`13ddb861a709d8bb1192ac922e2183877530af14cc02093c3f4172e168f13dcd`**. Main's final verification record confirms **all 16 emitted manifest rows, including six TXT assets, byte-match the build**, and the packaged backend bytes match the final no-DNS source. No speculative raster glob was needed: the actual botanical PNGs are inlined in JS. The wheel stays outside Git and is not the private release asset.
- Source-copy inventory: 1,014 files/20,567,205 bytes; that is a working-source snapshot, **not the final changed staged aggregate**. The planned 512 MiB admission and actual pre-stage limits remain separate gates.

#### I1 — Clean-startup failure: corrected and closed

Main's actual selected backend/launcher run produced **227 passed / 1 failed in 65.82 s**. The failure is `tests/leaflab/test_app_server_launcher.py::test_background_launch_reopen_and_owned_shutdown`, timing out after 15 s. A separate fresh manual `--serve` also stalled before instance publication, after SQLite and `.app-server.lock` creation. Main owns diagnosis; C has not inferred a cause or started another app. The existing user runtimes are not this failing clean instance.

Main subsequently established the cause by profiling a fresh Store + `make_server`: **35.022 s total, 35.003 s in `HTTPServer.server_bind → socket.getfqdn('127.0.0.1') → gethostbyaddr`**; the old isolated launcher failure reproduced in 15.12 s. C inspected the narrow correction at `src/leaflab/app/server.py:83–93`: `LoopbackHTTPServer` still inherits the threaded server, calls `TCPServer.server_bind`, and takes numeric server name/actual port from the bound address. The service remains bound to 127.0.0.1; existing daemon-thread, Host, Origin and session-cookie checks remain intact. This removes unnecessary reverse DNS, not a security or startup gate. The new generated test at `tests/leaflab/test_app_server.py:43–57` forbids `getfqdn`, checks numeric identity and the actual ephemeral port, and closes the server descriptor. Main reports its attributable RED failure. C also inspected `src/leaflab/app/launcher.py:105`: the startup deadline remains 15 s; the existing background-launch test exercises that production deadline, rather than containing a newly enlarged test wait.

**Observed closure:** Main's fresh Homebrew 3.11.10 literal-identity regression plus the previously failing real background launch/reopen/owned-shutdown test pass **2/2 in 0.75 s**. The corrected source was copied to the publisher. Main's final 14-file backend/study/catalog/guard set then passed **414/414, zero failures/skips, 46.80 s**, including real startup, shutdown, authentication, saved images/studies and catalog checks. No timeout increase, failure skip, native-result mock or canonical-running-app substitution was used. This closes I1. The publisher browser saved-flow work and final staging evidence are separate remaining gates, not a continuation of the DNS defect.

#### Final staged, packaging and connected evidence inspected

C read canonical `outputs/team_handoff/20261026/staged-scope.json` and the actual publisher's [verification record](2026-10-26_27_team_demo_and_light_table.md#team_demo_verificationmd--a-087--clean-teammate-delivery-verification), then the updated canonical verification record. The machine packet reports **601 changed files / 16,911,608 bytes**, largest changed blob **2,503,336 bytes**; complete index **1,246 files / 27,267,901 bytes**; common Git **199,570,602 bytes**. These are below the 5 MiB changed-blob, 20 MiB changed-aggregate, 100 MiB index-tree and 1 GiB Git limits. Main reports normal staged/preflight admission passed before and after staging, including the required reserve/incoming allowance. C did not run Git or the guard.

The packet records **76 private paths excluded**, generated build excluded, zero credential-pattern files, no force-add and no hook bypass. Main separately confirms wheel/ZIP/caches excluded and all 76 private members checked with Git's ignore rules. The bounded credential scan covered the 1,014-source-file union, not all account/history content; the packet's 1,017 reviewed stage paths is a different inventory scope. The normal 210-byte pre-commit hook matches its tracked template. Main additionally verified all **1,246 working-file Git blob identities equal the actual index**, with zero EOL/LFS normalization mismatch. These are attributed index/custody proofs, not C pretending to have independently executed forbidden Git operations. Starting remote base remains `b62ffd6e66a412a9c6aa6ce18096a8816a0f2653`; no force-push/reset or unrelated-history merge is part of this candidate.

The final verification record binds the real clean setup, rebuilt wheel, exact sidecar identity and guide. Main's actual browser workspace 4 used the publisher backend/build: Tomato default, saved E02 Compare/transparent hover, Explain/detail 8/Trace with 15 rendered images and none broken, ten public diagnostic photos, cached Context original→light score change with the same saved label, historical 119/14/2/3 groups with two-record Qwen-only activation, separate Flowers 6,149/B−A and C−D common/detail evidence, four overall negative adaptive gates and the sparse 1/756 measurement, Research 38/38, separate exposed-validation Bridge and four bounded conclusion claims. The final browser closure reports loaded local fonts and no visible broken image; workspace 4 was finished with no kept pages. Existing user A-086 workspace/runtimes were not replaced. C inspected the records, not a browser or model. This is real saved-flow smoke, not exhaustive device, assistive-technology, projection or scientific acceptance.

#### M1 — Preserved-source whitespace qualification (nonblocking)

The initial unstaged `git diff --check` pass did not cover new files. Main's actual staged check reported upstream OFL licence CRLF/trailing whitespace, pinned historical-report final blank lines and an existing `App.tsx` whitespace item. It must **not** be described as a clean full-index whitespace result. Preserve exact upstream notices and source-pinned report bytes rather than normalize them, change hashes or filter the check. This is a known formatting/provenance limitation, not a code, test, packaging or storage failure, and no correction cycle is requested. Functional clean-publisher tests and the storage guard pass independently.

**Publishing-readiness conclusion:** all assigned clean-setup and final scope gates are closed on the inspected/attributed evidence. Main must copy/restage this final report and any final compact wording deltas, rerun the ordinary final-index storage gate/hooks, then perform and verify the user-authorized normal commit/push and same-private-repository asset release. This review does not claim those later operations, a final remote commit ID or successful teammate download. No new C test, browser/runtime action or review cycle is requested.

### Rubric, assumptions, limitations and self-review

Rubric: implementation, reproducibility and demo/viva only. This milestone adds no new recognition accuracy, novelty score, causal/statistical conclusion, native-model admission, public rights or institutional approval. The saved Tomato/public/Context/Flowers/adaptive/Bridge populations and fitted-seed limits remain separate.

Assumes the inspected frozen code and committed descriptor are what Main copies/stages; the final inventory must establish that. Source checks do not prove a clean installation, screenshot, delivered private download, runtime safety against malicious same-user mutation, full platform/assistive-technology coverage or human comprehension. Main's reported tests/hashes remain attributed rather than presented as C execution. This review is internal AI technical review, not independent human/scientific approval.

Files changed by C: **`docs/TEAM_DEMO_REVIEW.md` only**. Self-review: no private raw copy, forged evidence, silent source/pin weakening, Git action, archive/install/runtime operation or empirical claim; source/descriptor inspection is separated from generated tests, real publisher evidence and still-unperformed publication. The real startup failure/root cause/correction is retained honestly; old wheel and unstaged-whitespace claims are not relabelled as final proof. The accepted M1 formatting qualification does not mask a test or guard failure.

**Next handoff: C → Main Supervisor — ACCEPT C0/I0/M1.** Copy/restage this report, complete normal guarded commit/push and the exact private sidecar release, verify remote/source/asset readback and private visibility, and have the existing Coordinator record delivery. Preserve user services and canonical custody; remove only verified redundant task-created copies with no active consumers. No routine Initiator approval, new team, extra review cycle or scientific rerun is requested. Internal AI technical review is not human/scientific/publication-rights approval.

---

## TEAM_DEMO_VERIFICATION.md — A-087 — clean teammate delivery verification

> Original path: `docs/TEAM_DEMO_VERIFICATION.md`

## A-087 — clean teammate delivery verification

26 October 2026. Main Supervisor integration; existing A/B owners and C's one
combined internal technical review. This record covers software/reproducibility
and demo/viva readiness, not new science or independent human approval.

### Source and delivery boundary

The destination is the **existing private `oba00/leaflab` repository**, default
branch `main`. Its retained starting commit is
`b62ffd6e66a412a9c6aa6ce18096a8816a0f2653`. The separate canonical research
checkout has unrelated history; the publisher was created from that remote
main and does not replace/reset/force-push canonical history. The final source
version is the commit containing this record; the named private release must
target that published version. Do not treat earlier October handoff manifests
as current test receipts.

Source scope: the current app/frontend/backend, tests, frozen scientific helper
source, authored UI illustrations/fonts/licences, compact source-bound reports,
catalog, project operating records and setup/storage tools. The initial reviewed
source union had1,014 files/20,567,205 bytes; the actual staged changed aggregate
is checked independently against the stricter storage gate. The narrow startup
fix and final guides/review are explicit later source deltas.

No weights, model arrays, source/training dataset archive, full photo archive,
raw native result/capture payload, environment, cache, credential, generated
build, ZIP or wheel belongs in Git. Exactly76 private evidence paths are ignored,
including both retained raw TXT files. They are installed separately through
the reviewed hash-bound descriptor, not made small/renamed to bypass policy.

### Independent clean setup actually exercised

Main used a new publishing checkout and a new venv, not the owner's ignored
environment or existing node_modules. Actual clean Python: **Homebrew3.11.10**;
the owner's earlier canonical Python was3.11.15. Node **23.8.0**; locked npm
installation added29 packages. `pip install -e '.[demo-test]'` installed the
pinned pytest8.4.1/Pillow12.2.0 extra. Imports pointed only to publisher `src`;
Torch and transformers were absent. No model/native worker, training,
teacher/controller prediction, new dataset acquisition or GPU/provider action
was used to establish the saved-results setup.

Actual outcomes:

- `npm ci --ignore-scripts --no-audit --no-fund`: pass from the lockfile.
- `npm run build` and separate `npm run typecheck`: pass. Expected large-chunk
  and absolute-font-URL resolution warnings were retained, not hidden. The
  authenticated server must serve the actual fonts; build warnings alone are
  neither failure nor visual acceptance.
- Full frontend `npm test`, with `LEAF_PYTHON` selecting this fresh venv:
  **774 passed,0 failed/cancelled/skipped**,5.062s.
- The14-file proportional saved/static/server/launcher/studies/catalog/storage
  suite: **414 passed,0 failed/skipped**,46.80s. This is not the whole research/ML
  suite and not a new native scientific run.
- New private evidence installer tests: attributable missing-implementation
  RED12 → GREEN12. A's exact readback preference tests: generated RED18/2P →
  GREEN20. B's focused portability checks:74P plus3 real retained fixture reads;
  synthetic tests are never counted as new performance or source results.
- Every76 private payload path remained ignored. All1,246 index entries were
  compared to working bytes with the Git blob algorithm:0 differences, so
  cloning cannot silently normalize the pinned source receipts. The final
  staged whitespace check reports retained upstream OFL CRLF/trailing spaces,
  historical pinned-report final blank lines and benign existing source
  whitespace. These are disclosed formatting warnings, not a false clean-check
  claim or a reason to mutate source/licence hashes.
  A1,014-file source credential-pattern scan found no high-confidence PAT/API
  key/private-key block. This is a bounded source scan, not an account audit.

#### Real startup defect found and fixed

The first clean backend run failed the actual15s launch/reopen/shutdown test;
the isolated failure reproduced. Profiling established **35.003s** spent in
`HTTPServer.server_bind → socket.getfqdn('127.0.0.1') → gethostbyaddr` of35.022s
construction, not model loading or a scientific bottleneck.

The local-only server now calls the normal TCP bind and takes its name/actual
port from the literal bound address. It does not perform reverse DNS. Threading,
numeric loopback binding, exact Host, write Origin and private session cookies
remain unchanged. The new generated no-DNS test failed against old behavior;
after the fix that test **and the actual launch/reopen/owned-shutdown test passed
2/2 in0.75s**, then the combined414 checks passed. The15s launcher limit was not
enlarged, the failure was not skipped, and existing user services were untouched.

### Exact small private evidence delivery

Descriptor: [team_demo_assets.json](../../team_demo_assets.json).

- Release: `team-demo-evidence-2026-10-26` on the same private repository.
- Asset: `leaflab-team-demo-evidence-2026-10-26.zip`.
- Archive: **11,709,350 bytes**, SHA-256
  `d79cd86743b98766e543f77a77c715698a8cd694ef36d2c1e11a572e661f1a07`.
- Payload: **76 files,17,204,195 bytes**; exact installation and verification
  passed in the publishing checkout with0 pre-existing sidecar files.
- Historical10 exact JPEGs:717,276 bytes. The unnecessary60,282,880-byte TAR was
  not copied. All36 Context PNGs:2,769,018 bytes, matching frozen scored input
  SHA values; not a new prediction or revised crop.
- Includes selected public/historical photographs, scored derived inputs,
  saved readbacks/captures and required metadata. It excludes full source/
  training datasets and model archives, not literally every dataset-origin
  image. Publisher/source/reference-tier/rights notices remain authoritative.

The installer checks archive/member counts, sizes and SHA values, rejects
traversal/symlinks/nonregular/unlisted members, validates existing conflicts
before payload writes, runs storage admission and publishes without overwrite.
It is idempotent per file, not an all-files transaction or a malicious same-user
filesystem-race certification. Private membership is not public redistribution
permission. Publication/remote/readback receipts are separate Main operations;
they must be verified before claiming the release delivered, not inferred from
this local archive proof.

### Actual build and wheel completeness

Production j6 manifest: **16 assets,10,262,703 bytes**. Every emitted manifest
asset, including6 TXT assets and local fonts, was read back byte-for-byte from
the final wheel and checked against the build's SHA. The wheel's backend bytes
also matched the final no-DNS source. Botanical PNGs are inlined in JS, not
missing external raster files.

Final test wheel:7,323,559 bytes, SHA-256
`13ddb861a709d8bb1192ac922e2183877530af14cc02093c3f4172e168f13dcd`.
This generated wheel is outside Git and is not the private release asset. A
plain wheel alone does not include private research-source files or optional
models; follow [the complete setup guide](../../guides/TEAM_DEMO.md).

### Browser and scientific limits

Main used a separate Ego workspace4 and the genuine publisher backend/build,
not a static prototype or a source-only rendering harness. The earlier user's
open A-086/A-084 runtimes/results were not replaced or migrated.

Checked the Tomato default opening, saved E02 crop comparison and hover,
Explain, exact detail8 selection/trace, the all-ten public diagnostic, Context
original→light replay (late-blight score99.9978%→98.1690%, same saved label),
and historical119/14/2/3 outcomes with the2-record Qwen-only group selection.
The explanation had15 rendered images and0 broken images; the exact cached
Context PNG loaded without reconstruction. Flowers showed the separate6,149
official-test population, +4.40pp B−A and the same C−D interval on labelled
common/detail scales. This is replayed evidence; no trained model changed.

The same clean browser also loaded all four adaptive Not met gates, selected
Measurement and its1/756 sparse observation, Research38/38 records, the separate
Bridge's exposed-validation comparison and the final four bounded conclusions.
The final page's local fonts were loaded and no visible image was broken. The
QA workspace was closed; the original user's demo workspace was preserved.
These are an actual saved-flow smoke, not exhaustive human/device/projector
acceptance. Unit/browser-generated fixtures
are not inference. Tomato remains three closed-set diseases with unresolved
late-blight/generalization weakness. Missing original photographs remain
explicitly unavailable. Flowers fitted-seed/control conclusions, adaptive
negative gates and supplementary Bridge scope remain unchanged and separate.

### Handoff and self-review

Affected rubric: implementation, reproducibility, provenance and demo/viva.
Files changed: reviewed app/helper/test sources, package/static inclusion,
portable launcher/fixtures, exact image readers, storage/installer/guides,
compact source records and this verification. No new scientific claim or
recognition/training fix. Assumes authorized private team access and preserved
image notices. Full Windows/Linux device, assistive-technology, physical
projection, comprehension and institutional/scientific review remain open.

One independent internal code review is [TEAM_DEMO_REVIEW.md](2026-10-26_27_team_demo_and_light_table.md#team_demo_reviewmd--a-087--combined-teammate-demo-review);
it attributes Main's execution separately from C's source review. Main must run
the staged/preflight guard with normal hooks, preserve all old GitHub history,
verify the remote commit/private release/readback, then remove only verified
task-created redundant copies with no active consumers. The canonical research
checkout stays history-preserving; it is not silently reset to the team export.

Pre-commit staged scope:601 changed files,16,911,608 bytes; largest changed
blob2,503,336 bytes; total index1,246 files/27,267,901 bytes; common Git storage
199,570,602 bytes. Final report-wording deltas can change these small counts;
the guard is rerun on the actual final index. Both pre/post-staging admission
passed with normal hooks and exact paths, no force-add/hook override. The code,
report and private delivery checks are distinct from the later push receipt.

Next: teammates follow [TEAM_DEMO.md](../../guides/TEAM_DEMO.md), not the historical default.

### Publication closed — actual remote readback

The code was normally committed as
`e35e2eddbf42e151d57338178c28709188fd1750` and fast-forward pushed to existing
private `oba00/leaflab` main. Git and the GitHub API independently returned that
commit. The private release was created once at that code commit; its tag and
single named asset were independently checked. One in-memory remote download
matched11,709,350 bytes and the declared archive SHA; all76 member byte counts/
SHA values,15 strict JSON files and46 JSONL rows passed. No second local ZIP
or expanded readback tree was created. Publication receipt:
[TEAM_DEMO_PUBLICATION.json](TEAM_DEMO_PUBLICATION.json). Later metadata-only
record commits do not change that tested code or its release asset.

---

## TEAM_DEMO_PUBLICATION.json

> Original path: `docs/TEAM_DEMO_PUBLICATION.json`

```json
{
  "schema": "leaflab_team_demo_publication_v1",
  "verified_utc": "2026-10-26T07:13:06Z",
  "repository": "https://github.com/oba00/leaflab",
  "private_at_verification": true,
  "code_commit": "e35e2eddbf42e151d57338178c28709188fd1750",
  "remote_main_at_asset_readback": "e35e2eddbf42e151d57338178c28709188fd1750",
  "release": "https://github.com/oba00/leaflab/releases/tag/team-demo-evidence-2026-10-26",
  "release_tag_commit": "e35e2eddbf42e151d57338178c28709188fd1750",
  "asset": {
    "name": "leaflab-team-demo-evidence-2026-10-26.zip",
    "bytes": 11709350,
    "sha256": "d79cd86743b98766e543f77a77c715698a8cd694ef36d2c1e11a572e661f1a07"
  },
  "payload_files": 76,
  "payload_bytes": 17204195,
  "all_remote_payload_sizes_and_hashes_verified": true,
  "strict_json_files": 15,
  "strict_jsonl_rows": 46,
  "extra_local_download_copy_created": false,
  "frontend_pass": 774,
  "scoped_backend_pass": 414,
  "new_training_or_model_execution": false,
  "internal_technical_review": "ACCEPT C0/I0/M1",
  "human_scientific_approval": false,
  "source_evidence_boundary": "Source/tests/compact reviewed records in Git; private raw saved-demo evidence in this same private repository release only. No models/full datasets/caches/builds in Git.",
  "limits": "Saved-results deployment; optional new live inference requires separately admitted assets/runtime. Human projection, comprehension, full platform/assistive-technology and scientific/institutional acceptance are not inferred."
}
```

---

## TEAM_DEMO_RESTORATION_20261027.md — Previous Flowers version restored — 27 October 2026

> Original path: `docs/TEAM_DEMO_RESTORATION_20261027.md`

## Previous Flowers version restored — 27 October 2026

The user rejected the comparison-first replacement and asked to use the previous
version. The replacement changed too much of the accepted appearance and did not
make the pages meaningfully better to use. Further redesign work is stopped.

### Exact restoration

- Reverted only our `ed0f70f15398839a0a35e4361093c1264fc81642` change.
- `apps/contact` is byte-for-byte the tracked tree from
  `ef4c1ae815a57aa4d1824a3d8e590d297deef4c3`, checked with Git's diff.
- The rejected implementation remains recoverable in Git history; no history
  rewrite, forced push, or removal of user research files was used.
- Restored the warm-paper Flowers theme, Tomato-first opening, saved crop and
  input tools, teaching comparisons, and adaptive saved-run workbench.
- No research result, photograph, model, private fixture, or saved workspace was
  modified. No new inference, training, model download, or GPU rental was run.

### Verification

- Frontend production build and TypeScript check passed.
- All 796 tests from the restored frontend passed, with no skipped tests.
- All 107 scoped backend/static/evidence checks passed.
- Rebuilt static bundle: 16 assets, 10,286,891 bytes. Existing runtime-font and
  large-chunk build warnings remain; these are not new failures.
- The existing preview at `http://127.0.0.1:64995/contact/#/tomato/live` serves
  the restored version. Browser checking used a separate clean browser workspace
  and did not clear or navigate existing user tabs or unsaved results.

### Boundary for subsequent design work

This restoration is not another redesign. The existing version is the baseline.
Any proposed improvement must first be shown as a focused, reversible visual and
interaction preview against that baseline, rather than replacing the entire
demo again. Do not reintroduce the rejected dark comparison-stage theme by
calling it polish. Research values must remain unchanged.

---

## LIGHT_TABLE_DEMO.md — LeafLab — the seeing & teaching lab

> Original path: `docs/LIGHT_TABLE_DEMO.md`

## LeafLab — the seeing & teaching lab

One connected **desktop** demonstration, using the existing Flowers visual identity and saved evidence. Tomato opens first. No model runs, training, GPU rental or extra experiment is required for these three instruments.

The [28 October teaching-connections repair](2026-10-28_teaching_and_field_guide.md#teaching_connections_qa_20261028md--a-090--teaching-connections-qa-and-handoff)
connects **Inspect / Tomato → Teach / Flowers → Compare / Flowers**. Current
preview: <http://127.0.0.1:51776/contact/>. One real historical input stays beside
the method graph: A keeps global guidance, B adds all ten corresponding view
connections. The switch does not train or change weights/results. The previous
[A-089 integration](../../TEACHING_TRIAL_QA_20261028.md) on port62610 remains available
to its existing user session, but its duplicate-photo composition is superseded.

The [28 October result-clarity update](2026-10-28_teaching_and_field_guide.md#clear_results_qa_20261028md--a-088--clear-result-summaries-in-the-connected-desktop-demo) adds large
paired Flowers figures, all four recipe means and active reference/candidate
highlights. Tomato's recorded table now compares Original / Selected input /
Δ score pp for the same three classes; hypothetical weighting never changes it.
The earlier A-088 preview remains at <http://127.0.0.1:60514/contact/> for its
existing user session. The current sequence is below; scientific boundaries remain.

### A short presentation

1. **Inspect / Tomato — an illustration, not an accuracy claim.** Start with E02 / Close crop. Optionally predict whether the label changes, or choose **Reveal without guessing**. Show the saved original/selected scores and Keep observation directly from the result. Then compare E01 and the complete six-response table. Change recorded crops to see original pixels dock into the saved input; unfold ten authentic captures to inspect geometry. Hypothetical branch weighting stays optional and cannot change the saved answer. E01's stable answer still disagrees with the whole-photograph reference. The separate **all 10 public-photo outcomes** detour retains diagnostic failures.
2. **Teach / Flowers — see what B adds.** Choose **Try the Flowers teaching switch**. A and B retain supervised learning H. Both keep global teacher guidance K at the fused answer. Switch to B: ten indexed teacher-target symbols and supervision arrows appear beside the same ten student-output symbols, including overview0. Click a row or use the region picker to select its one actual historical B/17 student capture; the other nine connections remain. There is no duplicate teacher photo or invented teacher score. The secondary filmstrip retains all ten inputs/bounds. Keep the teaching observation and choose **Continue to measured A/B results**; this explicitly opens B−A rather than an unrelated held contrast. No checkpoint changes or training occur.
3. **Compare / Flowers — inspect the completed study.** Ordinary versus view-matched teaching for the same compact architecture shows **86.82% → 91.21%**, a **+4.40 pp** mean macro-recall difference, not pooled image accuracy. All four recipe means and all four contrasts remain visible. The test uses the same 6,149 photographs and three fitted seeds. Show **1,182 corrections and 417 regressions** across 18,447 seed–photograph outcomes, not independent photographs. All 102 classes remain: **86 positive, 11 zero and 5 negative** effects. Start in ID order; optionally sort by signed change and scrub the visual recall meters. Numbers do not interpolate, and the midpoint is not a result. Class 2 shows a loss; class 20 contains one correction and one regression despite zero net change. Inspect the unresolved C−D control and an exact retained record. Keep an observation.
4. **Collect your findings.** Reopen each slip to its exact selection, including recipe/region, class/record, order and visual position. Export source-bound presentation notes. View-matched teaching helped this comparison, not every class; the pairing-control interval crosses zero, and adaptive benefit criteria were not met.
5. **Optional Background check.** Source-order specimen 01 / Dark is the first default, not the largest change. Original appears once as a reference. All 24 Light/Dark comparisons across twelve photographs remain available, including tiny changes and increases. Zero label flips in this exposed-data check is not field robustness. The preserved outline is approximate, not a lesion mask.

Showing every retained row does not make the original sample unbiased. Name the scope before showing an example: two selected Tomato illustrations, twelve exposed background-check photographs, or the complete Flowers test comparison. Never pool these populations. Use **Explore** for fixed/adaptive/bridge studies, the 38-stage atlas, methods and the older research routes; the return control rejoins the same table selection.

### Controls

- `1` Inspect / Tomato, `2` Teach / Flowers, `3` Compare / Flowers, `4` optional Background; `R` replay; `P` presenter mode. Editable controls retain their own keys.
- Native radio/select/slider controls and capture/class arrow navigation provide keyboard alternatives.
- System reduced-motion preference and the manual reduced-motion setting retain the same final information, without spatial travel.
- The small observation notebook persists in this tab's session storage. A storage failure is disclosed. Exported notes are presentation observations, not new scientific records.

### Scope that stays visible

Surroundings uses twelve exposed development photographs and 36 saved inputs. The microscope uses two exposed illustrative cases and six saved responses; crop truth and individual-tile predictions are unavailable. Weighting is hypothetical. Teach uses a historical B/17 student-input example, not paired A/B image results, actual teacher pixels or an official-test photograph. Compare uses the completed 6,149-photo / three-fitted-seed official-test study; class effects are descriptive and seed–photograph records are not independent photographs. No substitute test pictures are invented. Adaptive and other negative findings remain separate in Explore.

### Run and verify

The existing [teammate guide](../../guides/TEAM_DEMO.md) governs runtime/private-asset setup. Build from `apps/contact`, then open `/contact/` for Tomato; `/contact/#/flowers/light-table?tool=teaching` for the method illustration; `/contact/#/flowers/light-table?tool=flowers` for the comparison. Backgrounds remain at `tool=surroundings`. Existing deep links and saved selections remain valid. Never overwrite a build serving another user's unsaved session; use `LEAFLAB_CONTACT_BUILD_ROOT` with an isolated build directory during parallel QA. The temporary dependency link used for this verification was removed, not its canonical dependency installation.

Current integration/browser findings are in [TEACHING_CONNECTIONS_QA_20261028.md](2026-10-28_teaching_and_field_guide.md#teaching_connections_qa_20261028md--a-090--teaching-connections-qa-and-handoff). [A-089](../../TEACHING_TRIAL_QA_20261028.md), [A-088](2026-10-28_teaching_and_field_guide.md#clear_results_qa_20261028md--a-088--clear-result-summaries-in-the-connected-desktop-demo), [earlier clarity QA](2026-10-26_27_team_demo_and_light_table.md#light_table_clarity_qa_20261027md--desktop-demo-clarity--verified-correction-pass) and [original tool QA](2026-10-26_27_team_demo_and_light_table.md#light_table_qa_20261027md--connected-desktop-light-table--implementation-acceptance) remain history. Code tests alone are not visual acceptance. Physical projection, full assistive-technology use, native zoom, other browser engines and human rehearsal remain unverified human/device checks, not model evaluation.

---

## LIGHT_TABLE_QA_20261027.md — Connected desktop light table — implementation acceptance

> Original path: `docs/LIGHT_TABLE_QA_20261027.md`

## Connected desktop light table — implementation acceptance

**Later 27 October clarity pass:** [current acceptance](2026-10-26_27_team_demo_and_light_table.md#light_table_clarity_qa_20261027md--desktop-demo-clarity--verified-correction-pass) supersedes the opening order, panel copy and active preview below. The original milestone remains preserved as history.

27 October 2026. Main integration and actual-browser verification; existing A/B/C and Presentation owners used Sol 6.1 Max. This is a local UI milestone, not a new scientific result, independent human review or a GitHub publication.

### Delivered

Tomato opens first in one connected Flowers-themed workspace: **Surroundings → Decision microscope → Who benefits? → observation notebook**. Existing research pages remain available through Explore, with an exact return. The presenter guide is [LIGHT_TABLE_DEMO.md](2026-10-26_27_team_demo_and_light_table.md#light_table_demomd--leaflab--the-seeing--teaching-lab).

- Surroundings uses all 12 exposed photographs and 36 saved inputs. A finite background wipe preserves the same approximate outline; recorded original/current scores stay separate.
- The microscope connects original/crop/ten authentic captures with finite pixel correspondence and geometry selection. Hypothetical aggregate-branch weights have a full range and precision lens; the actual response remains pinned.
- Flowers holds 102 classes in a fixed-order map across four completed contrasts, with signed effects, three seed rows and exact correction/regression record IDs. No missing official-test photographs are fabricated.
- Four test observations survived tool changes, research detours and refresh, and the browser downloaded a valid notebook containing all three tools. Its export declares `new_inference: false` and `scientific_record: false`.

### Fresh verification

**889 frontend tests passed, zero failed; TypeScript passed.** **106 affected backend tests passed** (saved Tomato trials, Tomato review, context data/outline projection, teaching cases and static serving). Whitespace checks passed. Regression tests were written before their implementation, including the failure paths found during review.

Main operated the actual application through Ego Browser TaskSpace 5, page p1, against the isolated local runtime at `http://127.0.0.1:63643/contact/`. No prior user tab, served build or unsaved result was replaced.

| Actual-browser check | Observed result |
|---|---|
| All 36 Surroundings selections | Loaded the matching 256px image; all three raw score values matched the read-only source. Outline stayed attached; no new model request. |
| Ten microscope captures | All ten loaded at 224px; selecting each updated its recorded bounds. |
| Precision | E02 calculated crossover 50.016781506% overview; 50% and 50.02% selected different hypothetical leaders. Recorded scores did not change. E01 retained its explicitly stable disagreement. |
| Motion | Replay produced 11 actual-image copies in flight; settled to zero copies and zero running animations. Rapid replacement did not accumulate a queue. System/manual reduced motion produced the same information without running spatial effects. |
| Flowers | All four contrasts retained 102 cells with positive/zero/negative counts 86/11/5, 86/10/6, 41/33/28 and 30/49/23. Class 2 showed the loss and three seed rows; class 20 showed one correction plus one regression despite zero net change. C−D retained its interval across zero. |
| Keyboard/state | Class Home/End/Down followed the new 12-column geometry. Editable controls kept their own keys; global tool shortcuts worked outside them. Modal Escape returned focus to the notebook opener. Slip restore recovered capture 8, weight 50.02%, precision and tray state. |
| Research return | Fixed, adaptive, bridge and atlas routes returned the held class/record and Explore focus. Nonzero 200px scroll was restored after exact record readiness. Other Explore destinations were checked separately. |
| Failure recovery | Blocked exact metadata/summary/record reads showed explicit unavailable states. Enter on Retry moved focus to the stable instrument, preserved selection, and never stole focus back after the user moved away. Injected original/capture image decode failures recovered the exact image without changing comparison/capture/weight. |
| Desktop composition | No horizontal overflow at 1280×800, 1440×1000 or 1920×1080 across all three tools. Short-desktop Keep button bottom 678.78px stays above the tray at 709px. Presenter mode measurably enlarges questions and class cells. |

The initial original-image hit test ran while its button was offscreen; the corrected visible-pointer check hit Retry at z-index 3 and preserved selection. An initial return-position read preceded record readiness; waiting for the actual selected record verified 200→200px. A test-harness log was unavailable after a new browser automation session; the affected checks were rerun with correctly scoped logging. These were not hidden application passes.

### Corrections and review

Browser inspection prompted a compact masthead, the short-desktop layout, a denser complete Flowers map and an immediately accessible microscope mixture. Review found two microscope recovery hit-target issues and a Retry focus-continuity issue; all were corrected and exercised in the browser. See the [combined review](2026-10-26_27_team_demo_and_light_table.md#light_table_review_20261027md--botanical-light-table--combined-source-evidence-and-presentation-review) for reviewer scope and attribution. This is internal AI review, not human/scientific approval.

### Runtime, files and storage

The isolated final build has **16 assets / 10,400,775 bytes**, served with `index-CFQrAEKa.js`. One preview, its workspace and a few useful QA images live under `~/Library/Application Support/LeafLab-LightTable-20261027/`; no model/dataset/result copy or dependency installation was made. The temporary dependency link is removed after verification. Superseded diagnostic screenshots are removed; final screenshots and the small notebook export remain outside Git.

Final handback: TaskSpace 5 finished once and closed its QA page. The isolated server remains available; a fresh result tab was queued in Codex. Final clean interaction round had zero non-GET requests, zero uncaught errors and no horizontal overflow. Tomato 05/original, E02/crop/50% with folded captures and precision, and Flowers B−A/class 43 were restored as the presentation starting states. Cleanup removed only the temporary dependency symlink and three task-owned pre-fix screenshots (989,322 bytes); canonical dependencies, scientific evidence, previous builds/runtimes and user work were not deleted. The current preview/workspace/useful QA material occupies approximately 12 MiB.

Changed implementation: `apps/contact/src/light-table/`, App/main/navigation integration, the additive context outline projection/typing, focused tests and these documentation records. No scientific source values, model weights, training protocols or evaluation populations changed. No new training, inference, GPU/provider action or push was performed.

### Limits and next handoff

The three scopes are not pooled: exposed Tomato sensitivity, illustrative saved branch mixtures, and completed Flowers official-test comparisons. Scores remain uncalibrated; crop truth and per-tile predictions are unavailable; class effects are descriptive; the pairing control remains unresolved and adaptive benefit criteria remain unmet. The demo makes these findings inspectable—it does not repair the model's unseen late-blight weakness.

No new training is needed to run this demo. Human presenter rehearsal, physical projection, native browser zoom and full assistive-technology evaluation remain human/device checks. Next: user review of the connected desktop experience; any scientific successor is a separate task. Rubric contribution is implementation, explanation, reproducibility and honest interpretation, with AI-role work distinguished from student authorship.

---

## LIGHT_TABLE_REVIEW_20261027.md — Botanical light table — combined source, evidence and presentation review

> Original path: `docs/LIGHT_TABLE_REVIEW_20261027.md`

## Botanical light table — combined source, evidence and presentation review

27 October 2026 · [Support Supervisor] — Presentation, Demo and Viva

**FINAL SOURCE ACCEPT — C0 / I0 / M0.** Both early Important findings and M1 are closed by the inspected corrections, regression coverage and Main-attributed actual-browser verification. This freezes the same combined review, not a new review cycle. Final full-suite/typecheck execution and release handback remain Main-owned; this is not independent P-operated browser, human-usability or release approval.

### Scope and provenance

Reviewed the publisher checkout at `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`, against Main's declared base `bf5a857d`; no Git command or new commit was used. Read the [approved design](../superpowers/demo_and_teaching_workbench.md#docssuperpowersspecs2026-10-27-light-table-designmd), [implementation plan](../superpowers/demo_and_teaching_workbench.md#docssuperpowersplans2026-10-27-light-tablemd), complete newest pasted expert request, and [demo instructions](2026-10-26_27_team_demo_and_light_table.md#light_table_demomd--leaflab--the-seeing--teaching-lab). The implementation includes new/uncommitted files, inspected directly rather than inferred from a commit diff.

Read all three instrument components/helpers/CSS, shell/store/navigation integration, relevant source tests, the additive Context Trial outline projection, and bounded literal source fields from the existing saved Tomato session. Existing scientific records remain authoritative. This is a presentation/implementation binding review, not a new experiment, scientific audit, statistical review or recognition-improvement claim.

The project presentation/rubric checklists guided claim boundaries and handoff; existing-UI guidance guided keyboard, recovery, selection and motion checks. Its unrelated mobile/new-design-system recommendations were not applied. Main owns shell/state/App and browser integration; A owns Surroundings, B the microscope, C Flowers. No new speaking/contribution ownership is invented.

### M1 closed — keyboard Retry continuity

Previously, source Retry and Surroundings image Retry could remove their own focused button without a stable focus handoff. [focusRetrySurface](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/focus.ts:3) now checks that the Retry still owns focus and synchronously focuses its closest stable `#main-workspace` with `preventScroll:true`. There is no asynchronous completion focus. The [Surroundings image/source controls](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/Surroundings.tsx:17), [microscope source control](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/DecisionMicroscope.tsx:45) and [Flowers source controls](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/FlowersMap.tsx:61) call it before starting Retry. The handler regressions cover focus-before-loading, moved-focus preservation and unchanged selection; P read these tests, did not run them.

Main reports verification on the current16-asset/10,400,775-byte build: separately blocked Surroundings metadata, microscope saved-read, Flowers summary and Flowers records; each exposed an unavailable state, Enter-Retry immediately focused `main-workspace`, and selections stayed unchanged. Main deliberately moved to the notebook button before completion; completion retained that focus. This closes M1 using Main's actual-browser evidence, not a P browser reproduction. No finding remains open.

### Early Important findings resolved in source

- **I1 — thumbnail Retry had selection authority through nested buttons.** The original failed image rendered Retry inside a capture-selection button, allowing its click to choose a different capture. [MicroscopeContactSheet](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/DecisionMicroscope.tsx:30) now renders recovery as a separate sibling group with no selection callback. The [full-instrument regression](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/tests/decision-microscope.test.tsx:121) checks nonselected failure, no nested buttons, one roving entry, unchanged held choice/weight and exact retry identity. Main also reports an actual nonselected-capture Retry preserving state.
- **I2 — original-image recovery could sit below the full-frame region hit target.** The [recovery layer](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/microscope.css:81) now sits at z-index3 above region controls(1) and geometry(2). The [regression](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/tests/decision-microscope.test.tsx:139) retains comparison/capture/weight and verifies the layer contract. Main reports the visible original-image Retry receives the actual pointer hit at z3 and preserves the full selection.

These are source-confirmed corrections with test coverage present and Main-attributed browser closure. No test, build or browser execution was performed by P.

### Functional meaning and evidence coverage

- **Surroundings:** controlled case05/Original default, all12 specimens and36 saved inputs; immediate raw score readout with an independent pinned original. The additive polygon comes from the existing pinned/reviewed manual outline and original coordinate plane. The UI says approximate, not lesion/attention; it preserves exposed-development and uncalibrated-score limits. Unknown selection/source/image fails visibly rather than choosing substitute evidence.
- **Microscope:** strict saved-trials admission, exact E02 close crop/E01 contrast, authentic ten captures and input/original bounds. Recorded outputs remain separate from the broad/fine hypothetical mixture. The crossover value is supported by the existing saved-vector regression, not recomputed as a new result by this reviewer. E01's stable disagreement does not imply correctness; whole-photo reference is distinct from unavailable crop ground truth and individual-tile predictions.
- **Flowers:** canonical6,149 official-test photographs,102 fixed class IDs and four completed contrasts; the final12-column navigation follows the visible fixed map. Correct-count/class-n projections reconcile saved macro effects and per-seed changed-record totals. Class n and seeds17/29/43 remain distinct from repeated seed–photograph records. Zero net change can contain corrections and regressions; signs are not significance tests. C−D retains a common macro scale, zero-crossing interval and unresolved-not-equivalence wording. No official-test photograph is invented.
- **Shell/returns/exports:** bounded immutable presentation snapshots hold independent selections and source-bound observation slips; notebook export explicitly marks presentation origin, hypothetical weighting and `scientific_record:false`. Research detours retain the App-level store; deep links are not replaced by the fresh-entry rule. Main reports all four exercised research detours returned exact selections/focus, a nonzero200px return remained200px after record readiness, and notebook Escape/focus, JSON delivery and reload retained four slips. This is bounded Main evidence, not certification of every possible scroll/focus state.
- **Accessibility/motion:** native radios/selects/sliders, labelled buttons, roving capture/class navigation, notebook cancel/focus handling and manual/system reduced motion are present. Surroundings wipe is finite520ms; microscope uses finite authentic-pixel copies with replacement/unmount/input/error/reduced cleanup; Flowers uses finite440ms stationary emphasis. Scores/intervals are not tweened. Main reports eleven real-pixel copies settle to zero copies/running animations, and system reduced motion produces zero copies/animations. Source and the exercised Main checks support the bounded interaction; no all-device/assistive-technology certification follows.

### Verification status and limits

Main's earlier867 pass was followed by878 frontend tests/typecheck passing **before the final focus additions**; backend106 passed. Main reports the focus helper RED→2GREEN and current focused owner additions green. The final fresh integrated full test/typecheck run is running at this freeze and is not claimed complete. The initial16-asset/10,390,403-byte build is historical; Main identifies the current browser build as16 assets/10,400,775bytes.

Main reports browser coverage of all36 exact inputs, ten captures, crossover/tie/both sides with recorded values unchanged, E01, all four102-class maps, class2 loss and class20 cancellation, plus the closed recovery/return/export/reduced-motion checks above. The short1280×800 desktop check reports Keep bottom678.78 before trail top709 and no overflow. These are Main's reports, not P executions or independently inspected final screenshots/receipts. Final browser/release sign-off remains Main's responsibility.

Physical projection, full assistive-technology operation, human30-second discovery/rehearsal and institutional/rights/publication approvals are not claimed. Desktop scope only; no mobile acceptance is inferred.

Assumes the frozen canonical evidence and authenticated existing GET services remain authoritative. No new model/data/provider/native execution, training, downloads, source-result edits or scientific recalculation were undertaken by P. The three instruments must not be presented as equivalent Qwen interventions or pooled independent evaluations. For viva, distinguish input sensitivity from reliability, hypothetical weighting from recorded inference, and descriptive class change from significance/causal mechanism.

### Rubric, files, self-review and handoff

Rubric impact: implementation/demo coherence, evaluation communication, reproducibility/provenance, presentation and viva. The connected narrative improves access to retained evidence; it adds no model novelty, accuracy or grading/institutional claim.

**Files changed by P: this review only**, within Main's admitted128MiB milestone. No application code, test, build, browser, Git, native/model/provider action or new subteam was performed. Self-review re-read the actual focus helper/owner hookups and regression assertions, separated P source inspection from Main browser claims, kept pre-final test counts version-qualified, and preserved all study/population/uncertainty/approval boundaries.

**Next: P → Main.** Freeze this single SOURCE ACCEPT, finish the already-running final integrated verification and normal release/user handback records. No P finding, new source work, scientific work or additional review/approval loop is queued.

---

## LIGHT_TABLE_CLARITY_QA_20261027.md — Desktop demo clarity — verified correction pass

> Original path: `docs/LIGHT_TABLE_CLARITY_QA_20261027.md`

## Desktop demo clarity — verified correction pass

27 October 2026. This supersedes the navigation/defaults in the earlier
[light-table acceptance](2026-10-26_27_team_demo_and_light_table.md#light_table_qa_20261027md--connected-desktop-light-table--implementation-acceptance), without replacing its history.
Existing saved results only. No training, inference, model download or GPU action.

### What changed

- **Tomato crops → Flowers teaching → findings**, with Background check explicitly
  optional. Tomato remains the fresh-entry default. Existing deep links and notes
  are preserved.
- Both Tomato photographs name their immutable saved answers. The hypothetical
  weighting remains separate. All six responses from both selected illustrations
  remain visible below the instrument, with an accessible jump above it.
- Flowers leads with the whole-study **86.82% → 91.21%, +4.40 pp** macro-recall
  comparison. All four contrasts, all 102 classes, three seeds, corrections,
  regressions and the unresolved pairing control remain inspectable.
- Background starts at source-order specimen 01 / Dark, not the largest effect.
  Original alone is reference-only. All **24 comparisons / 12 photographs** share
  one symmetric scale, including exact zero, tiny changes and increases.
- Complete retained evidence is not claimed to be an unbiased sample. Tomato's
  ten-photo public diagnostic remains one click away, including all failures.

APERTURE was considered as inspiration, not a replacement specification. Its
prominent paired study result and training-versus-prediction explanation informed
this pass. The existing Flowers theme and Tomato default stay; the proposed
largest-background-effect opening was not adopted. No archive assets or model
files were duplicated.

### Fresh verification

**916 frontend tests passed, zero failed; full TypeScript and production build
passed.** New regressions were observed failing before the corresponding fixes.
Backend behavior did not change in this pass; the previous 106 backend passes
are historical evidence, not a newly rerun result.

Main used Ego Browser **TaskSpace 6**, p1, against
**http://127.0.0.1:49824/contact/**. Prior user runtimes, tabs and unsaved work were
not replaced. APERTURE was inspected separately in p2 within the same test space.

| Actual-browser check | Observed result |
|---|---|
| Fresh entry and progression | Tomato default; explicit Flowers navigation; Continue to Flowers; findings do not require the optional check. |
| Tomato | Both cases and all six responses; ten 224px captures; capture 8 exact geometry; translucent region hover; recorded answers unchanged by 50.02% hypothetical weighting. |
| Flowers | Four contrasts, each with 102 fixed-order cells. Positive/zero/negative counts: 86/11/5, 86/10/6, 41/33/28, 30/49/23. Loss at class 2; class 20 has one correction and one regression despite zero net change. C−D still crosses zero. |
| Background | All 24 Light/Dark selections decoded matching 256px images. Every displayed delta matched the authenticated source. Original renders one reference score, not a self-comparison. |
| Notes and export | Three notes preserved across tools and refresh. Actual JSON download has `new_inference:false`, `scientific_record:false`. Restore recovered E02/crop/capture8/50.02%/open precision and B−A/class2. |
| Detours | Public diagnostic, fixed, adaptive, bridge and atlas returned the held tool and selection. Waiting for saved-source readiness restored focus to the public-check opener. Modal Escape returned notebook-opener focus. |
| Interaction | Home/End class navigation; replay settles; manual and system reduced-motion retain results with zero running spatial effects; presenter mode stays within the desktop width. |
| Desktop | No horizontal overflow at 1280×800 and 1440×1000. At 1280 both original photographs and Unfold actions fit above the 709px observation trail; E01/E02 action bottoms 693.04/694.77px. |

The instrumented connected interaction round recorded zero uncaught application
errors and zero non-GET requests. A QA logger was initially lost after navigation;
the replacement was scoped to the actual loaded document. A later hash-only
navigation retained the prior bundle; a full reload and explicit JS/CSS identity
check corrected that verification step. Neither was counted as an application pass.

Browser inspection found and corrected the all-results table burying Tomato's
photographs, short-window clipping, and the real answer pair appearing below the
hypothetical panel. Review also corrected the 12-photo / 24-comparison wording.
See [the combined internal review](2026-10-26_27_team_demo_and_light_table.md#light_table_clarity_review_20261027md--light-table-final-clarity-review--27-october-2026).

### Build and handoff

Final isolated build: **16 assets / 10,422,604 bytes**, below the unchanged 10 MiB
allowance. Entry `index-dMt3vwvV.js`; stylesheet `style-B6_gSj8y.css`. Existing
absolute-font and large-chunk build notices remain visible; fonts are included in
the manifest and render in the browser. No dependency installation was needed.

The preview/build/workspace and four useful screenshots plus the small notebook
export are under `~/Library/Application Support/LeafLab-LightTable-20261027/`.
Earlier preview 63643 remains intact. This pass is local; no commit or push of
mixed prior work was authorized or performed. TaskSpace 6 finished exactly once,
keeping only p1 at the Tomato opening with three QA observations preserved;
the reference tab closed. Final page identity matched the JS/CSS above and its
instrumented log had no application errors or writes. Final entry HTML and CSS
HTTP bytes matched the local build. Removed only the task-created dependency
symlink; canonical installed dependencies and all older user runtimes remain.

The subsequently supplied Flowers feature-transfer proposal is assessed
[separately](../../research/archive/FLOWERS_FEATURE_TRANSFER_OPS_AND_REVIEW.md#docsresearchflowers_feature_repair_review_20261027md). It does require
new training to test a new result; none was started. It does not change the demo
acceptance, saved study outcomes or original adaptive criteria.

### Remaining limits

No new training is needed for this demo. It does not repair the observed public
late-blight weakness or establish field accuracy. Crop reference labels and
official-test case photographs remain unavailable rather than invented. The
adaptive result remains negative and the pairing control unresolved. Physical
projection, native zoom, full assistive-technology testing and human rehearsal
remain human/device checks. Internal AI review is not independent scientific or
human acceptance.

---

## LIGHT_TABLE_CLARITY_REVIEW_20261027.md — Light Table final clarity review — 27 October 2026

> Original path: `docs/LIGHT_TABLE_CLARITY_REVIEW_20261027.md`

## Light Table final clarity review — 27 October 2026

**Verdict: ACCEPT. No actionable blocker or remaining revision request.**

Owner: [Support Supervisor] — Presentation, Demo and Viva. One combined internal AI presentation/usability review, including the corrections made during this pass; not independent scientific review, human approval or institutional acceptance.

### Evidence and reviewed scope

Read `LightTable.tsx`, `DecisionMicroscope.tsx`, `FlowersMap.tsx`, `Surroundings.tsx` under `apps/contact/src/light-table/` and `docs/LIGHT_TABLE_DEMO.md`; checked the relevant state, surroundings overview, microscope CSS and focused regression source. Visually inspected these supplied PNGs under `/Users/virayatta/Library/Application Support/LeafLab-LightTable-20261027/qa/`:

- `clarity-tomato.png`, `clarity-flowers.png`, `clarity-background.png`: 1440 × 1000.
- Re-inspected the final frozen `clarity-tomato.png`, `clarity-flowers.png` and `clarity-1280.png` (1280 × 800), saved at 14:14. Tomato includes the image-adjacent saved answers and final short-desktop correction; the unchanged Background screenshot was reviewed earlier in this pass.

P did not control TaskSpace 6 or the preview, run tests/builds/models, recalculate results or modify implementation/scientific evidence. Main reports the final frozen build passed **916/916 frontend tests, TypeScript and build**, with 16 assets / 10,422,604 bytes (`index-dMt3vwvV.js`, `style-B6_gSj8y.css`). These are attributed results, not P reruns or independently measured build inventory.

### Findings

- **Flowers is understandable before class exploration.** Whole-study A/B endpoints, +4.40 pp and its 98.75% interval precede class detail. Macro recall is defined across all 102 classes and three fitted seeds, not pooled image accuracy or the selected class. The 1,182 corrections / 417 regressions use 18,447 seed–photograph outcomes, not independent photographs. Same student architecture, separately trained checkpoints and the vision-only DINOv2 teacher's training-only role are explicit (`FlowersMap.tsx:57`, `:61–78`, `:91–108`). The C−D control remains unresolved; class effects are descriptive.
- **Coverage does not masquerade as unbiased selection.** Tomato retains both selected illustrations and all six recorded responses, with unavailable combinations marked “Not recorded” (`DecisionMicroscope.tsx:48–61`). Flowers exposes all four contrasts and a complete fixed-ID 102-class map for the selected contrast; losses and zeroes are visible. Background retains all 12 photographs in source order, both Light/Dark comparisons per photograph, a common symmetric scale, tiny changes and increases (`surroundings-data.ts:38–54`; `Surroundings.tsx:58–67`). The guide explicitly says complete retained coverage does not remove selection bias. These populations are not pooled; the public-photo failures, missing crop truth, uncalibrated scores, unresolved pairing control and unmet adaptive criteria remain disclosed.
- **The route is coherent.** Tomato is the fresh default; Continue to Flowers leads to the study, then Collect your findings leads to the notebook. Background is optional, not an implied prerequisite. The Flowers-derived visual identity remains consistent; APERTURE has not replaced the theme (`state.ts:15–23`; `LightTable.tsx:52–69`; demo guide:7–12).
- **Corrections close the initial hierarchy/count concerns.** The refreshed screenshots show the actual Original and selected saved labels above their photographs, before optional hypothetical weighting. Source binds them to the immutable recorded responses, not the slider (`DecisionMicroscope.tsx:97`, `:102`, `:109`). Short-desktop CSS bounds image widths without overriding recorded aspect ratios (`microscope.css:109–124`). Background region naming and the guide now distinguish 12 photographs from 24 comparisons (`Surroundings.tsx:60–62`; guide:10).

### Same-pass closure

The initial short-screen button-clearance suggestion is closed. In the final `clarity-1280.png`, the complete original photograph, selected input, saved labels and Unfold ten actual captures button are visible above the notebook tray. Main additionally reports both E01/E02 button bottoms at 693.04/694.77 px, above the 709 px tray; P's supplied final frame shows E02, not an independently exercised E01 interaction. No further source change or review cycle is requested.

### Limits, rubric and handoff

Static screenshots do not establish every interaction or every below-fold row's rendered appearance. Complete retained-set coverage was checked in source; browser/test outcomes are Main's attributed evidence. Accepted result provenance is assumed, not scientifically re-audited. Physical projection, native zoom, screen-reader use and human rehearsal remain unverified human/device checks.

Rubric impact: clearer Results/Discussion communication, Demo/Viva reading order and denominator explanations, and reproducibility through source-bound saved states. No grade, new result or generalization claim is implied.

Files changed by P: this review only. Self-review: claims are bounded to the inspected source/PNGs; reported checks are attributed; negative findings and sample limitations remain visible; no new execution, publication or scientific authority is implied. Next handoff: P → Main Supervisor to integrate this single combined review with the frozen QA record and final handback. No further source change is requested.
