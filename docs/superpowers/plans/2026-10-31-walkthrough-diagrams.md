# Illustrated team walkthrough implementation plan

Goal: add eight readable explanatory diagrams to the existing complete guide, delivering an illustrated Word document and matching PDF without rewriting the research narrative.

Architecture: edit a separate copy of the delivered Word guide. Insert inline, high-resolution schematics and native captions beside the relevant explanations. Retain small SVG sources, captions and graph identities for regeneration. All original paragraphs and eight native tables must remain unchanged and in their original order.

Constraints: no demo/PPT/model/result changes, inference, training, paid work, network upload or Git publication. Work alone. Preserve the earlier delivered files. Use the bundled document renderer, not the user's installed LibreOffice. Do not add model-performance claims, new numerical analyses or invented biological annotations.

## Design decisions

- Integrate diagrams into the chapters rather than adding a disconnected slide-style appendix.
- Use large labels, a white background, muted forest/lilac accents and labelled arrows; colour alone never carries meaning.
- Distinguish training from prediction; show one shared encoder and correct class-specific detail pooling before softmax.
- Derive both C and D from B. D retains all correctly matched view guidance and disrupts only the extra relative pairing.
- Map observations to decisions. Main official-test evidence, adaptive validation, the Bridge supplement and feature-transfer findings stay separate.
- Give each figure a native caption and meaningful alternative text. Existing text/tables remain editable; schematics are embedded images with retained SVG sources.

## Execution checklist

- [x] Inspect the original guide, model methods and result interpretation.
- [x] Generate eight schematics: training/use, early decisions, model, recipes, fair comparison, main-result decisions, follow-up decisions and closed-set Tomato limitation.
- [x] Insert them by exact paragraph identities; check original paragraph/table preservation, all eight captions, graph endpoints and key scientific boundaries.
- [x] Render the entire illustrated document, inspect every page and repair any orphan, cramped label or broken table.
- [x] Verify final Word/PDF readback, source identities, page bounds, figure count and accessibility; remove only this task's regenerable duplicates.
- [x] Deliver both illustrated files and leave the demo/PPT untouched.

Main is executing inline under the user's existing instruction to proceed without approval questions. No commit or agent wake is required for this documentation edit.
