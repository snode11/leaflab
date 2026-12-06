# Figures

## `method_overview.tex`

One-column overview of the main method `replay_region_rank`. It shows structure only and contains
no result numbers.

- **Training, teacher side.** The frozen teacher scores the zoomed crops $R_1,\dots,R_9$ once and
  gives region logits $t_j$. They yield the region targets $q_j=\mathrm{softmax}(t_j/T)$ and the
  labels $b_{jk}$ on the 12 adjacent edges of the 3×3 grid (6 rightward, 6 downward).
- **Training, student side.** Crop replay: the student reads the nine real crops and matches
  $q_j$ (`single_region.replay_loss`). Region ranking: from one forward pass on the whole image,
  the final feature map $F$ is area-pooled over each $R_j$ and passed through the deployment head
  $h$; $\kappa[m(h(f_j))-m(h(f_k))]$ is fitted to $b_{jk}$ with BCE
  (`single_ranking.ranking_loss`, `region_rank` branch; pooling in `single_region.pool_regions`).
  The whole-image term $\mathcal L_G$ is label cross-entropy plus KD. The total is
  $\mathcal L_G+a\,\mathcal L_{\mathrm{replay}}+b\,\mathcal L_{\mathrm{rank}}$
  (`single_training._regional_objective`, `coef_a` and `coef_b`).
- **Inference.** The student runs once on the whole image and outputs $h(g)$, with no crops,
  teacher or region readout.

The ranking readout drawn here is direct region pooling (`region_rank`). The deletion readout of
`edge_rank` is not part of the main method and is not drawn.

### Build

```sh
cd paper/ijcai2027/figures
pdflatex method_overview.tex   # writes method_overview.pdf, 8.40 cm wide
```

Needs TikZ (`texlive-pictures`), `standalone` (`texlive-latex-extra`) and `mathptmx`
(`texlive-fonts-recommended`). The IJCAI column is 3.375 in (8.57 cm), so the figure is placed
at its natural size. `method_overview.pdf` is not tracked; build it before compiling `main.tex`.

### Insert into `main.tex`

1. Load `graphicx` in the preamble if it is not already loaded:

   ```latex
   \usepackage{graphicx}
   ```

2. Place the figure before `\input{sections/method}` (or at the top of `sections/method.tex`):

   ```latex
   \begin{figure}[t]
     \centering
     \includegraphics[width=\columnwidth]{figures/method_overview}
     \caption{\pending{Caption written by the authors.}}
     \label{fig:method-overview}
   \end{figure}
   ```

3. Refer to it with `Figure~\ref{fig:method-overview}`.

Include the compiled PDF rather than `\input` the TikZ source: the figure uses Times text and math
(`mathptmx`) at 6–6.5 pt, and inlined TikZ takes its math fonts from the main document, which
changes the label widths.
