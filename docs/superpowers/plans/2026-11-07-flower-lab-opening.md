# Flower Lab: clearer opening example

User request: replace the recurring pink-flower opening with a better photograph and a more useful existing comparison.

## Decision and boundaries

Use the user's already-registered Bird of Paradise photograph when its exact bytes and a completed whole-image comparison are available. Its saved A17/B17 outputs differ clearly and it has five existing zoom levels. Label it as a selected demonstration example with an unknown reference label, not a representative benchmark or a verified improvement claim. Preserve the Flowers theme and every existing tool, photograph, result and draft. Do not change models, journals, capacity, presentation files or training.

Normal reopening resumes the saved workspace. A fresh workspace prefers this example. An explicit `#opening` link selects its saved whole-image result without deleting other drafts; consume the fragment so later reloads resume normally. A pending request takes precedence. Without this exact private upload and saved comparison, keep the existing safe fallback.

## Implementation and verification

This is one tightly coupled initialization/UI change, implemented in place in the existing isolated worktree.

1. Add failing unit/lifecycle tests for exact-byte selection, whole-image receipt availability, fresh opening, saved workspace priority, explicit opening, pending-work protection and honest labels.
2. Add a small pure opening-selection helper and integrate it into initialization, the photograph heading and photo chooser. No probabilities are hard-coded; fetch and validate existing receipts through the current path.
3. Run the complete Flower Lab and workshop frontend tests. Check syntax and review the diff.
4. In a new browser workspace, verify the new opening, both actual model answers, saved Zoom Ladder loading, resume behaviour, draft preservation and no new model requests. Leave the updated opening available for the user.

Status: complete. The fresh opening, explicit opening, safe fallback, resume priority and pending/loading guards are implemented. All 569 playground tests pass. Browser verification confirmed the exact whole-image A17/B17 answers, five saved zoom comparisons, preserved alternate-photo draft and selection after reload, explicit opening without losing that draft, and unchanged native record count/allowance.
