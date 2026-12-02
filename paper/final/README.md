# Per-View Knowledge Distillation for Compact Fine-Grained Visual Recognition

This is the editable LaTeX edition of the team's **final** thesis, not the earlier research-paper draft.

- **Read:** [Typeset thesis (PDF)](LeafLab-Thesis.pdf)
- **Edit:** [main.tex](main.tex) assembles the [front matter](front-matter.tex), [six chapters](chapters/), and [references](references.tex).
- **Edit a figure:** open its [SVG source](figures/editable/) in a vector editor. The matching [PDF panels](figures/) are the print versions that LaTeX includes. The equations, captions and seven data tables are native LaTeX.

## Compile

From this folder, run `latexmk -pdf main.tex` with TeX Live 2024 or a compatible installation. The output is `main.pdf`. No Word file, private data, model weights, external image downloads or shell escape are needed. In Overleaf, import **the contents of this folder**, choose **pdfLaTeX**, and set **main.tex** as the main document.

After editing a panel, export the SVG to a single-page PDF with the same name in `figures/`, preserving its canvas and aspect ratio. For example, from this folder: `rsvg-convert --format=pdf --output=figures/figure-12-a.pdf figures/editable/figure-12-a.svg`. Keep the six panel pairs separate; their panel labels are set in the chapter source.

## Relation to the signed submission

The team edited and signed the final version in Word. This edition carries over the final manuscript text, model equations, figure and table values, and references. LaTeX recalculates line breaks, page numbers and lists; it is **not a facsimile or a newly signed declaration**. The author names and declaration text are included, but student identifiers and signature images are not published here. The [record of the signed files](../../docs/research/FINAL_THESIS_FILES.md) identifies the unchanged Word/PDF originals.
