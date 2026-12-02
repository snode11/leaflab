# Exact expert-slide fidelity implementation plan

> **For agentic workers:** Execute inline using superpowers:executing-plans. This is a bounded correction to the existing presentation, not a new design, deck or application change.

**Goal:** Make the saved 40-slide presentation match the user's original expert-generated visual pages.

**Architecture:** The complete `LeafLab_Image_Review-2.pdf` contains the original forty full-page images missing from the incomplete ZIP. Verify that reference, reuse its artwork, and replace only the visible composition of the existing saved slides. Retain slide IDs, notes, ordering and six hidden backups. Store essential reference assets outside Git.

**Tech Stack:** Existing pypdf/Pillow for exact image extraction, existing Artifact Session for the same saved Spaces presentation, local SHA/pixel comparison and individual render review.

## Global constraints

- Reuse Page `page_46316f3b9d8c819193df74874139f705`. After the old session expired, reconnecting that same Page returned current artifact `artifact_external_414717ce-9d51-435c-8327-93310afa5f93` (unchanged sequence12 and forty slide IDs). Do not use the expired reference or create another deck.
- Forty slides, thirty-four main pages and six hidden backups; retain all current speaker notes including the operated demo guide on page32.
- Match original artwork, rather than introducing another layout or substituting photographs.
- Be explicit that original generated artwork is image-based and not freshly verified scientific photography. Keep exact source bindings/limitations available in notes.
- Preserve accepted demo, user browser spaces, model results and unrelated dirty files. No training, inference, rentals, publishing or Git mutation.
- Use one essential reference-asset set. No full ZIP extraction or redundant final presentation.

## Task1 Reference verification

- [x] Check PDF identity, all forty page sizes and single embedded artwork per page.
- [x] Extract original images losslessly to a private directory with page-number/SHA manifest, without altering the source. PDF SHA256 `e43b194a8d9c75e7d6f53405acfcab8e3d8705a5236d44ac72c572360f800840`; forty lossless WebP artworks total40,745,622bytes, every decoded RGB pixel matched. Page36 is1672×940; other pages1672×941; preserve the exact PDF placement of each.
- [x] Review all forty original pages, checking source numbers, generated insert limitations and page mapping. Primary and backup result figures checked against canonical findings/methods. Page32's original saved-example artwork is retained; its editable notes carry the extended current operated native route and explicit replay fallback.

## Task2 Saved deck correction

- [x] Snapshot current slide IDs and notes for preservation checks before editing. Private `pre-fidelity-slides.json`, forty IDs/notes and backups35–40 retained; all selected files and all current slide identities/contents must validate before each batch.
- [x] Correct the same saved slides in bounded batches using full-frame original artwork. Forty original IDs, forty notes,34 visible pages and backups35–40 verified. Saved content sequence23; confirmed title edit/readback24.
- [x] Keep complete factual/scope notes and disclose image-based visual editing. Do not claim native-editable slide contents after a raster fidelity conversion. Current439-word operated guide is in page32; source32 artwork retains the saved-example introduction, explicitly bridged in notes.

## Task3 Verification and delivery

- [x] Render every final slide. All forty final1280×720 PNGs individually inspected against all forty originals. Frame mismatch≤0.0002pixels; original extraction RGBs identical. Independent preview resampling MAE max2.076535/255, RMS max5.304269/255, with no crop, missing image or draft overlay.
- [x] Verify forty slide IDs/notes, thirty-four visible slides, six hidden backups and current demo guide survived. Original23-minute/three-member budget retained; source/narration/export limitations recorded.
- [x] Record the correction and limitations, then deliver the same updated deck. [Final handoff](../../EXACT_EXPERT_PRESENTATION_QA_20261029.md). No PowerPoint/projector or human rehearsal verification claimed; no unrequested PPTX export or new deck.
