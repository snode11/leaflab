# Complete project walkthrough for the LeafLab team

31 October 2026. This handbook answers the request for a clear, step-by-step explanation of the whole project. It supplements the presentation and member scripts; it does not change the demo, deck, models or results.

## Simplified Chinese illustrated edition

[简体中文 PDF](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_Chinese_2026-10-31.pdf>) — 26 pages, 2,767,765 bytes; SHA256 `5271ad37d94b248bd7061867792c72bb8de6c7d2383e708c1e595a738a713939`.

[可编辑中文 Word](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_Chinese_2026-10-31.docx>) — 1,482,129 bytes; SHA256 `b65687e17921d27fca33fa1c52e40b4821b07030a6c9093e18e08ed0dace6dea`.

The complete Simplified Chinese edition translates the prose, all eight tables, eight diagram labels/captions/alternative descriptions, 40 glossary terms, 15 practice questions and all 38 catalogue entries. All 18 chapters, four appendices, research values, interpretation boundaries and 28 exact source paths are retained. Proper model names, recipe identifiers and source identities remain traceable. Text and tables are native editable Word content; the diagram images retain small editable SVG sources.

All 26 pages were visually inspected. Final pages 1, 13, 16, 17 and 20 were inspected after numeric-line and pagination refinements; the other 21 pages match the inspected revision byte-for-byte. The PDF embeds its Chinese fonts and permits text search/copy. Complete paragraph/table coverage, numeric-literal readback, figure/caption placement, unchanged diagram topology and final-copy hashes pass. The accessibility audit reports zero findings. Native Word editing and independent teammate comprehension remain human checks, not claimed acceptance.

Private records are `chinese/translation-map-and-check.json`, `chinese/verification.json`, `chinese/a11y.json` and `chinese/cleanup.json` under the guide workspace. Helpers are `tools/walkthrough_zh_text_20261031.py`, `tools/build_chinese_walkthrough_20261031.py` and `tools/verify_chinese_walkthrough_20261031.py`. Regenerate temporary renders with the retained task-local `chinese/fontconfig.conf`; the bundled converter needs that explicit font configuration to read the Mac Chinese fonts.

158 regenerable task files / 78,760,635 bytes were removed after final copy verification: temporary page and embedded-asset PNGs, preview PDFs, duplicate build Word and task-local font caches/aliases. Final Chinese Word/PDF, small SVGs and proof records remain. All English editions, user fonts, research evidence, demo and PPT are unchanged. No training, inference, browser/GPU/provider operation, agent wake, commit or publication occurred.

## Current illustrated team edition

[Shareable illustrated PDF](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31.pdf>) — 26 pages, 1,804,622 bytes; SHA256 `c33adff2817406ca824e0824e47923fe8566c45581043dbc5726b2d9a5a76704`.

[Illustrated Word guide](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31.docx>) — 1,345,277 bytes; SHA256 `ad21bfb2c7ded86c87f449cfee894f0e075d318929935578a9e7b866cc0b3e3d`.

Eight diagrams explain training versus prediction, the early decisions, the ten-view model, A/B/C/D inheritance, fair evaluation, the main-result conclusions, follow-up decisions and Tomato's forced three-category answer. All 366 original paragraphs and eight native tables are retained unchanged. The text and tables remain editable. The schematics are high-resolution inline images with meaningful alternative text; their small editable SVG sources remain in the private guide workspace.

All 26 pages were inspected. After the final graphic polish, pages 3 and 13 were inspected again; the other 24 pages are byte-identical to the fully inspected revision. Diagram endpoints, no unrelated-node crossings, one shared encoder, attention-from-features, pooling-before-softmax and both C/D inheriting B pass checks. All captions stay with their figures, the data table is whole, final file readback passes, and the accessibility audit reports zero findings. These checks are not independent scientific or human acceptance.

Private proof: `illustrated/build-verification.json`, `illustrated/verification.json` and `illustrated/cleanup.json` under the existing guide workspace. Source helpers: `tools/illustrate_project_walkthrough_20261031.py` and `tools/verify_illustrated_walkthrough_20261031.py`. Re-render temporary pages before repeating the full visual verification.

91 regenerable task files / 39,909,757 bytes were removed after verification: temporary page and asset PNGs, three render PDFs and the duplicate build Word file. The two illustrated deliverables, eight small SVGs and compact verification records remain. The earlier delivered text-only Word/PDF, all research sources, demo and PPT are unchanged. No inference, training, GPU work, agent wake or publication occurred.

## Original text only edition

[Editable team handbook](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_2026-10-31.docx>)

[Shareable PDF](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_2026-10-31.pdf>) — the same 22-page rendered layout, with selectable text. 344,205 bytes; SHA256 `48deae8726fa212567118d225a43fcff2980f5e61fd9e8970912c736d5f64a08`. The already-inspected final PDF was moved into the delivery folder without changing its bytes, so no duplicate copy or second conversion was needed. The editable original is unchanged.

22 rendered pages, 18 main chapters and four appendices. The file is 63,595 bytes; SHA256 `6b0a5baec40b423e6283f3ff3bdb1d529dfb691b86c88b5f215c1bcfe14e773c`. Text and all eight tables are native and editable.

The walkthrough connects the practical Tomato problem, historical negative findings, the move to Flowers, data roles, ten-view processing, the compact architecture, teacher guidance, A/B/C/D controls, fair evaluation, gains and harms, adaptive/Bridge/feature-transfer follow-ups, Tomato failure boundaries, engineering recovery and the current demo. It explains what changed, why a decision followed, and what remains unresolved. Its appendices contain 40 glossary terms, 15 practice questions, all 38 retained catalogue stages and 28 source references. Later work is listed separately rather than silently inflating the catalogue.

Start with chapters 1–4 for the project story. Work through chapters 5–12 together to understand the main experiment. Use chapters 13–17 to explain the follow-ups, failures and demo, then chapter 18 and Appendix B for a team teach-back. Nobody should learn only their own presentation segment.

## Verification and scope

The Documents workflow kept the guide readable and editable. Source values and critical interpretation boundaries were checked against retained reports and code without loading models. Every rendered page was visually inspected; the final changed pages were inspected again, and unchanged pages were byte-compared to the inspected draft. The four-recipe table fits on one page. Chapter/catalogue coverage, native tables, repeated table headers, PDF text/bounds and final file readback pass; the accessibility audit reports no findings.

Private compact proof: `/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/verification.json` and `source-and-content-check.json`. The source identities describe the captured authoring snapshot, not a promise that project status files can never change. The source helper and verifier are `tools/leaflab_project_walkthrough_20261031.py` and `tools/verify_project_walkthrough_20261031.py`. To repeat the full visual check, regenerate temporary page images first.

46 regenerable task files / 16,798,607 bytes were removed after verification: draft/final page PNGs, a superseded preview PDF and the duplicate build DOCX. The final handbook, its shareable PDF and verification/source/cleanup receipts remain. No user originals, research evidence, model assets, demo or PPT files were removed. Temporary proofs can be regenerated.

No agent was woken, and no browser, service, inference, training, GPU/provider action, commit or publication occurred. Native Microsoft Word editing and teammate comprehension still need human use; the handbook does not claim those acceptance checks have happened.
