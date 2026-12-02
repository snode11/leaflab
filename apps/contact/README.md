# CONTACT — LeafLab's local research instrument

26 October A-086: Tomato is the default. The Claim Test compares the two saved
examples, with optional Predict first and separate Compare / Explain panels.
Evidence Trace follows exact retained pixels; it does not explain a biological
cause or improve a prediction. Flowers remains a separate teaching study with
an explicitly enlarged pairing control and four parallel adaptive requirements.
This finish uses existing results only: no new inference, training or research
outcome is implied by the interface or its generated tests.

React/TypeScript frontend for the existing authenticated, loopback-only Python
application. Source is here; the production build lives in
`src/leaflab/web/contact/`. The Python server serves only files admitted by its
bounded size/hash/MIME manifest. No separate frontend server is needed for use.

## Teammate setup: source plus private evidence first

Use a full repository checkout, not a copy of this directory. Follow the
[team demo setup](../../docs/guides/TEAM_DEMO.md) to prepare Python and install the
verified **private saved-evidence pack** before building or running the full
tests. The pack restores exact original paths and hashes; it is not a model or
training-data bundle. In particular, `src/walk/data/retained-flowers.txt` and
`retained-tomato.txt` are private retained assets, not Git source. Other tests
read source-pinned research metadata and native readbacks under the repository's
`outputs/`; the complete prerequisite list belongs to the team guide/manifest.
Missing or mismatched evidence is an error, never a skipped test, generated
substitute result or borrowed neighbouring record. Do not regenerate it.

Supported command surface: macOS or Linux with Bash; use WSL for Windows.
Native Windows launchers/symlink tests are not verified. Use Python 3.11+ and
the team's tested Node/npm pair. The current Vite/rolldown lock entries require
Node `^20.19.0 || >=22.12.0`. The lock pins package versions, not your operating
system or Python installation. See `FONTS.md` for local fonts and their retained
licences; no font download is needed at runtime.

## Build, test and launch a fresh teammate checkout

Start at the repository root, **after** the team guide's environment and private
pack setup. The 512 MiB preflight below is the allowance for npm cache/modules
and build intermediates, not admission for an unknown private-pack transfer.
Inventory that pack separately as directed by the team guide. Do not reduce
storage thresholds or stage private payloads to make a check pass.

```sh
export LEAF_PYTHON="${LEAF_PYTHON:-$PWD/.venv/bin/python}"
"$LEAF_PYTHON" tools/storage_guard.py --preflight --incoming-bytes 536870912
cd apps/contact
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm test
cd ../..
bash "./apps/contact/Launch CONTACT.command"
```

These are fresh-checkout instructions: do not reinstall dependencies or replace
a build being used by someone else's running session. Reuse an admitted existing
dependency tree and normal shared npm cache when appropriate. Do not create a
second repository-local download cache for convenience. Do not copy
datasets, weights or private scientific payloads into Git or UI source.

The launcher uses `LEAF_PYTHON` when supplied, otherwise the repository's
`.venv/bin/python`; it reports an unavailable interpreter rather than installing
anything. Fixture tests also honour `LEAF_PYTHON`, then an executable repository
`.venv/bin/python`, then normal `python3` on `PATH`. An explicit bad override
fails rather than silently switching runtimes. Their `PYTHONPATH` and working
directory still point to this checkout, so they read its genuine saved evidence.

The default build root is `src/leaflab/web/contact/` in this repository, matching
the npm build. `LEAFLAB_CONTACT_BUILD_ROOT` may name a different absolute,
manifested build; its build and manifest must agree. The default distinct
teammate workspace is `$HOME/.local/share/leaflab/contact-team-demo`.
`CONTACT_WORKSPACE` preserves your explicit workspace choice. Existing owner
runtimes, tabs and results are not stopped, overwritten or migrated by choosing
this new workspace. CONTACT is `/`; the previous frontend is `/legacy`.

Use the authenticated loopback Python service for the complete app. `npm run dev`
is a frontend development server with no configured API proxy; it is not a
standalone replacement for the saved-evidence APIs or an inference service.

An older Python process does not automatically load changed backend code.
Before replacing any existing session, preserve its original inputs and needed
completed receipts: jobs can exist only in memory, and idle status is not proof
of backup. Do not stop an unknown process or discard unenumerated results. The
22 October refresh preserves the original session and two known receipts rather
than claiming a complete migration. Model assets remain in their canonical
locations; the separate workspace does not copy them.

## Routes and boundaries

Routes use the URL hash, so the single existing local HTTP service handles both
the app and its APIs. CONTACT opens with the Tomato question; Compare saved
views enters the saved Claim Test. Tomato is the primary/default study; Flowers
is a separate specialist-improvement extension with a vision-only DINOv2 teacher.
Each study has its own Research and Tools contents. Open study always reaches
its overview; a distinct Resume action restores known same-study work. Explicit
result, case, method and evidence links retain their source-owned task identity.

The workspaces cover distinct Tomato and Flowers benches, captured Flowers
inputs, Casebook, Tomato Compare, task-specific Evidence, Teaching and its
control mode, Adaptive gates, Bridge, Method, Atlas, Receipt and Readiness.
Tomato's three final scores do not imply captured crops or branch outputs.
Its audit register contains 138 saved label records. Only ten supplied historical
originals are available, joined by full record ID and original hash; the 14 A43
Compact-only records have no supplied originals. The public-photo diagnostic is
a separate ten-photo cohort with reference-quality and reuse limits, not a
replacement field-accuracy claim. No missing original is generated or substituted.
Evidence is read from source-pinned services, never from generated
concept graphics. A receipt is an inspectable presentation, not an independent
scientific certification. Full exports retain their declared scope even when
the displayed view is filtered.

Saved browsing and frontend tests need no model worker or GPU. Local inference
is a separate deliberate action using separately admitted runtimes/checkpoints;
on a teammate machine it may honestly be unavailable. A compatible Mac's live
description path is not a cross-platform test prerequisite. Local recognition
uses existing admitted CPU models when available.
There is no training, teacher inference, remote inference, cloud fallback,
model acquisition, progress percentage or invented cancellation endpoint.
Known jobs and upload bytes are session context, not a durable image library.

## Verification

After the private evidence pack is provisioned, frontend tests are `npm test`.
Type checking alone is `npm run typecheck`; `npm run build` also checks types.
The isolated manifest test handles either an absent canonical build or existing
bytes, and preserves that state; it does not create a fake canonical manifest.
Generated launcher/manifest tests validate configuration and file handling,
not real inference or new scientific results. A passing canonical checkout is
not proof that a new clone is complete: the published team setup requires its
own clean-checkout verification.

From the repository root, the main static/session checks are:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src "$LEAF_PYTHON" -B -m pytest tests/leaflab/presenter/test_contact_static.py tests/leaflab/app/test_app_server.py tests/leaflab/app/test_app_server_launcher.py -q -p no:cacheprovider
```

Those Python checks require the team's development-test dependencies. Optional
synthetic geometry QA additionally requires Pillow; it is not a model run and
is not part of the Node unit runner. No model or provider dependency is installed
by the launch command.

The A-086 implementation/review record is
`outputs/advanced_polish/20261026/assignment-and-plan.md`; earlier joint-workspace,
CONTACT and visual-upgrade records remain historical, not deleted or migrated.
Passing source tests is not visual acceptance: compare the running pages and
their interactions with the supplied CONTACT concepts, including narrow/zoomed
layouts, keyboard access and reduced motion. Human rehearsal/projector checks
and the previously disclosed strict-logit exception remain separate.
