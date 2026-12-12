# IJCAI 2027 draft

LaTeX source of the IJCAI-27 main-track submission. Sections marked `\pending{}` wait for text or
results; every number in the paper comes from a returned file in the repository, cited next to it.

## Format

`main.tex` follows the preamble of `ijcai27.tex` from the official IJCAI-27 author kit
(<https://ijcai.org/sites/default/files/Guidelines/FormattingGuidelines-IJCAI-27.zip>).
`ijcai27.sty` and `named.bst` are unmodified copies from that kit; do not edit them.

The document is in anonymous submission mode: `\author{Anonymous Submission}`, line numbers on,
the required `\pdfinfo` block without title or author, no acknowledgements or contribution
statement. Main track limits: 7 pages of body (including figures, tables and appendices) plus at
most 2 pages of references.

## Evidence and layout

The abstract, introduction and Figure 3 summarize the two questions. Figure 2 and the main
table compare the same regional student against a mismatch and the global baseline. The student
sees the entire image and the global teacher receives a center crop after short-side resizing.
The supplementary document contains the complete paired comparisons, the BN controls,
teacher and target summaries, joint temperature and weight changes, deployment measurements,
arm means and the Cars split sensitivity analysis.

The [anonymous evidence package](evidence/README.md) contains relative-path table inputs,
paired data, anonymized correctness matrices and standalone table generation instructions.

The table generator reads the formal test reports, frozen configurations and supporting
artifacts listed in its source. It writes the numerical commands in
`tables/generated_test/paper_numbers.tex` and the tables alongside them. The figure generator
uses the same signed contrasts and checks the regional coefficients against the archived
run configurations. Treat generated TeX and vector PDFs as outputs. The original return
artifacts must be present locally when regenerating them.

## Build and check

Run these commands from the repository root with the project Python environment active.

```sh
python tools/paper_analysis_tables.py
python tools/paper_analysis_figures.py
python tools/paper_analysis_tables.py --check
cd paper/ijcai2027
mkdir -p build
tectonic --keep-logs --keep-intermediates --outdir build main.tex
tectonic --keep-logs --keep-intermediates --outdir build supplementary.tex
python ../../tools/paper_check.py --pdf build/main.pdf --aux build/main.aux --log build/main.log
```

The PDF check requires Poppler. The label `paper-check:body-end` marks the end of the body.
Check for floats after this label, anonymity findings, unresolved references and any
`\pending` fields before submission.
