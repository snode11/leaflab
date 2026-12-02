# Flowers102 final manuscript implementation plan

> **For agentic workers:** when manuscript construction is separately requested, use superpowers:executing-plans for inline execution, or superpowers:subagent-driven-development only if authorized and compatible with the project's existing-team routing. The boxes below record future work, not work done by preparing this plan.

**Goal:** Turn the existing official-test experiment into a focused empirical research manuscript and reproducible supplement fit for human submission review.

**Architecture:** Follow the [nine-part editorial plan](../../research/FLOWERS102_FINAL_PAPER_PLAN_20261119.md). Generate all primary exhibits from the retained test results, keep published reference scores and development studies separate, and preserve the historical October manuscript.

**Tech stack:** Editable LaTeX and textual references; standard-library Python for JSON/CSV arithmetic; vector figures with their data; a local TeX engine and PDF text/render checks. Publication does not depend on the demo, GPU, weights or a running server.

## Global constraints

No fitting, inference, new dataset, test-based tuning, paid work, remote push, deposit or submission is part of this plan. The historical manuscript is a read-only donor. Propose a separate working directory under the original project: `output/pdf/leaflab_flowers102_submission_v1/`. Keep portable editable sources in authorized project locations; do not put raw assets or model archives in Git. Run the project storage preflight before material writes. Human sign-off is not an automated test.

## Task 1: Lock the claim and the numbers

- [ ] Inputs: [scope and sources](../../research/FLOWERS102_PUBLICATION_COMPARISON_20261119.md), [statistical specifications](../../research/FLOWERS102_FINAL_TEST_METHODS.md) and the retained `canonical.json`, `exact_sensitivity.json`, `candidate_sensitivity.json`, `predictions/seal.json` and `decisions.json`. Find these under the original project's `outputs/preservation/flowers102_final_test_56274021_20261017/retained/test/run/`.
- [ ] Create `evidence/claims.csv`: claim, population, arm(s), metric, unit, point, interval type, source and field, limitation, checker. Use fractional source values times 100; round only for the final table. The following command reads **one** small summary; run it from the retained test/run directory:

~~~sh
python3 -B -c 'import json; j=json.load(open("canonical.json")); print([(k,round(100*v["mean_macro_difference"],4)) for k,v in j["metrics"]["contrasts"].items()]); print(j["metrics"]["contrasts"]["B-A"]["seed_photo_totals"]); print(j["uncertainty"]["contrasts"]["C-D"]["macro_recall"]["bounds"])'
~~~

Expect B-A 4.3956, C-A 4.8712, C-B 0.4756, C-D 0.1764 pp; 1,182 corrected / 417 regressed; the stored C-D bounds are fractions with opposite signs. Report all four intervals at 98.75%, not an unadjusted 95%.

- [ ] Create `evidence/arms.csv`, `contrasts.csv` and `classes.csv` from the same inputs. Cross-check that 102 supports sum to 6,149 for each arm/seed. For each class, sum its three B correct counts minus its three A correct counts: positive/zero/negative classes must total 86/11/5. Their net correct count sums to 765, not the macro difference.
- [ ] Exit: have a second reader reproduce the counts from saved prediction IDs or the independent all-class appendix, and one reported interval from stored resamples using the specified basic-interval formula. Record what they actually checked; mismatches block prose using that value.

## Task 2: Build Methods and the primary exhibits

- [ ] Create `main.tex`, `supplement.tex`, `figures/fig1-method.pdf`, `figures/fig2-paired.pdf` and `figures/fig3-classes.pdf` with editable vector sources and the input data or generating commands. Reuse content, not the entire October folder or any weights.
- [ ] Figure 1 test: the same ten student inputs feed the same probability fusion for every arm. The two softmax axes are distinguished; the historical global target differs from the aligned overview; no deployment arrow originates at the teacher. In D only the R teacher-detail edge is permuted.
- [ ] Figure 2 and Table 2 test: reproduce four arm means, both metrics, three paired seed gains and all four canonical intervals. The zero line is visible for C-D. Figure 3 includes each class once and does not convert seed-photo events to unique photos.
- [ ] Supplement: attach 12 selected checkpoints' ID/epoch/hash table, both predeclared overlap sensitivities, all-class summaries, configuration, and clearly separated development-only adaptive/bridge/feature results. Use [all-class appendix](../../research/FLOWERS102_FINAL_TEST_CLASSES.md) and [feature study](../../research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md).

## Task 3: Write the contribution and make it portable

- [ ] Write the Results before the Abstract; use the section budgets and reviewer objections in the editorial plan. Keep the 2022 Beyer Flowers102 result and differences in schedule/student visible. Use [existing reference shortlist](../../research/FLOWERS102_PUBLICATION_REFERENCES_20261119.bib); merge rather than duplicate existing entries. Cite primary sources at the borrowed method or reported number.
- [ ] Create `README.md` with split acquisition, figure/table regeneration and compile commands (pin actual versions). Create `availability.md` mapping reproducibility materials to permissions and access routes. Separate code, benchmark images, pretraining weights, user photographs and project-generated predictions. Missing public permission is not cleared by a private Git link.
- [ ] In the manuscript directory run `latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex` and the same command for `supplement.tex` once those files are authored. Check undefined bibliography or cross-reference warnings, render every page, and inspect figure labels at print size. Provide a compiled PDF alongside editable sources, not images of text.

## Task 4: Human decision

- [ ] Assemble one internal review copy with the manuscript, supplement, data and code statement, ledger, proposed cover letter and the list of unresolved reviewer objections. The cover letter should say what this comparison establishes beyond same-view distillation prior art; it must not advertise a new algorithm.
- [ ] Ask the methods reader to check A-D and the statistics reader to reproduce the primary result. Ask all prospective human authors to agree on contributions, order, disclosures, permitted sharing and the candidate venue. No fees, release or submission without the relevant approval.
- [ ] If a reviewer needs causal evidence about matching in B, offer the separate within-image permutation control from the editorial plan; the present test is already exposed. If a second dataset is necessary for the selected venue or the intended claim, write a prospective protocol before acquiring data. Neither branch changes the current official-test record.

**Handoff:** this checklist and the companion editorial plan concern planning only. No new manuscript version, clean-room reproduction, independent sign-off, author assignments or publication approval is claimed.
