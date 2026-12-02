# Desktop Bird of Paradise Opening Implementation Plan

**Goal:** Use the user's Desktop `bird-of-paradise.jpeg` as the fresh Flower Lab opening, without changing results, models, slides or active drafts.

**Architecture:** Reuse the existing exact-byte opening selector. The Desktop file is byte-identical to the registered `images-6.jpeg` upload: SHA256 `e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4`, 679 × 452 pixels, 61,907 bytes. Point the opening selector at this hash; load its existing completed whole-image receipt. No duplicate image copy or inference is needed.

**Tech Stack:** Existing native JavaScript frontend, Node tests and the running local Flower Lab service.

## Constraints

- Resume existing tab work normally; explicit `#opening` selects the new opening without deleting drafts.
- Keep unknown reference labels, pending-request protection and unavailable-result fallback unchanged.
- Do not change the native registry, journal, PPT or scripts; preserve all other code edits.

## Implementation and verification

- [x] Update opening fixtures in `flower-lab-model.test.mjs` and `flower-lab-lifecycle.test.mjs` to the Desktop image hash; add rejection of the former default and filename-independent identity coverage.
- [x] Run the two test files before production changes and confirm failures identify the old opening selection. Six opening-related tests failed as expected; 107 passed.
- [x] Change only `OPENING_SHA` in `flower-lab-model.mjs` to the new hash.
- [x] Run the focused tests and the full playground test suite. Both commands exited 0; `git diff --check` passed.
- [x] In the separate browser verification workspace, check a fresh opening and explicit `#opening`, exact whole-image answers, saved Zoom Ladder loading and reload continuity. Compare journal count/digest before and after; do not submit model runs.

Baseline live journal: 199 Flowers rows; 213 total saved attempts. Flowers `(id,status)` digest: `4b69f5f4e8622fc7365368af70a7693e65553a322fbd41a678682145f1d77ead`.

Browser result: fresh opening displays the requested 679 × 452 photo with saved whole-image receipt `46e60058f31d4757bf71a12132bd4d38`: A17 Bird of Paradise 70.46%, B17 Bird of Paradise 99.69%. The old tab's selection survived reload; explicit `#opening` selected the new default. All five centred Zoom Ladder positions loaded existing results, including 20% 136 × 90 pixels (A17 97.86%, B17 99.49%). Journal count, used count and digest remained identical. User-owned demo tabs were not touched. Browser verification page kept at the new whole-image opening; no training, duplicate upload, native inference, PPT or script edits.
