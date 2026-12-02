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
