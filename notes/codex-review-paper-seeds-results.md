**PASS WITH NITS.** The sweep supports the main descriptive findings. Independent recomputation from all 896 score rows reproduced six of the seven requested paired deltas at the published precision. The seventh differs by `0.0001` under exact decimal rounding. All requested sign counts and sign-test p-values agree. I also verified that all 128 matched rerun PNGs are byte-identical. The review was read-only.

## Independent recomputation

Each arm had 112 unique `(scenario, seed)` pairs on the same complete grid of 16 scenarios and seven seeds. The arm summaries below are medians except for placement, which is the share of successful two-shots. Paired deltas average scenario differences within each seed and then give each seed equal weight.

| Comparison, first minus second | Metric | Arm summaries, first / second | Paired delta | + / − / tie | Exact sign p |
|---|---|---:|---:|---:|---:|
| A5-refs − A4-refs | Duo Dragon margin | 0.3058 / 0.3302 | −0.0341 | 0 / 7 / 0 | 0.015625 |
| A5-norefs − A4-norefs | Single margin | 0.33695 / 0.2995¹ | +0.0349 | 7 / 0 / 0 | 0.015625 |
| A6-refs − A5-refs | Duo Dragon margin | 0.2626 / 0.3058 | −0.0496 | 0 / 7 / 0 | 0.015625 |
| A6-refs − A5-refs | Duo placement | 65/70 vs 70/70 | −0.0714 | 0 / 4 / 3 | 0.125 |
| A5-refs − nolora-short3-refs | Dragon single margin | 0.4001 / 0.3334 | +0.0742 | 7 / 0 / 0 | 0.015625 |
| nolora-short3-refs − nolora-long-refs | Duo placement | 70/70 vs 52/70 | +0.2571 | 7 / 0 / 0 | 0.015625 |
| nolora-short3-refs − nolora-long-refs | Tone distance | 0.5013 / 0.8088 | −0.24455 exact² | 0 / 7 / 0 | 0.015625 |

Per-seed mean deltas, in the same row order:

| Comparison and metric | 1 | 2 | 3 | 4 | 5 | 7 | 42 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A5 − A4 refs, duo Dragon | −0.033410 | −0.007590 | −0.024390 | −0.090080 | −0.033510 | −0.009810 | −0.039840 |
| A5 − A4 norefs, singles | +0.043450 | +0.029250 | +0.036917 | +0.041100 | +0.032483 | +0.027783 | +0.033650 |
| A6 − A5 refs, duo Dragon | −0.071890 | −0.025030 | −0.066290 | −0.108260 | −0.025900 | −0.028470 | −0.021170 |
| A6 − A5 refs, placement | −0.100000 | −0.100000 | 0 | −0.200000 | −0.100000 | 0 | 0 |
| A5 refs − short refs-only, single Dragon | +0.028533 | +0.044600 | +0.140967 | +0.090467 | +0.074700 | +0.029300 | +0.110667 |
| Short − long refs-only, placement | +0.200000 | +0.300000 | +0.300000 | +0.200000 | +0.300000 | +0.200000 | +0.300000 |
| Short − long refs-only, tone | −0.312987 | −0.188175 | −0.188206 | −0.194819 | −0.295344 | −0.256837 | −0.275481 |

¹ The exact A5-norefs single median rounds to `0.3370` with decimal half-even rounding. The artifacts give `0.3369`. The other arm-summary differences were also one digit at a decimal midpoint. Exact decimal half-even versus published gives A4-refs duo Panda `0.2668` vs `0.2669`, A6-norefs tone `0.7119` vs `0.7120`, and nolora-long-refs duo Dragon `0.2567` vs `0.2568`.

² The exact tone delta rounds to `−0.2446` with decimal half-even rounding. The artifacts give `−0.2445`. These differences arise from binary floating-point arithmetic at rounding boundaries. The script’s read-only rerun reproduced the published Markdown. [Markdown output](../notes/figures/paper-seeds.md) · [JSON output](../notes/figures/paper-seeds.json)

## Method review

- **Pairing and averaging are correct for this sweep.** The script pairs on `(scenario, seed)` and averages within seed before pooling. The loader would silently overwrite duplicate keys, and the comparison would silently drop unmatched rows or missing metric values. It also checks the character subset only on the first arm. The complete grid and consistent character labels make these safeguards prospective issues here. [Pairing and loader](../scripts/paper_analysis.py:45)
- **The bootstrap resamples the right unit.** The 10,000-draw percentile interval resamples seed means, keeping the scenario set fixed. With seven seeds, treat these as exploratory, pointwise intervals. For A6-refs placement, all observed deltas are zero or negative, so the bootstrap interval excludes zero even though the sign test has only four non-tied seeds and gives `p = 0.125`. [Bootstrap and sign test](../scripts/paper_analysis.py:65)
- **Tone, ties, and placement are handled correctly.** Lower tone distance counts as better, so the short-prompt arm improves on 7/7 seeds. Ties count in the displayed denominator and are excluded from the exact sign test. Thus `0/7 better` can describe four losses plus three ties or seven ties. Report wins, losses, and ties explicitly. For future score files, exact `> 0` comparisons on float sums can misclassify a decimal zero after cancellation. Mean binary placement is the correct success rate. [Better counts and arm summaries](../scripts/paper_analysis.py:83)

## Claims

- **(a) Supported for the tested prompt formats.** With refs and no LoRA, the short format raised two-shot placement from **52/70 (74.3%) to 70/70 (100%)** and lowered median Lab distance to the style refs from **0.8088 to 0.5013**. Both improved on every seed. Phrase “tone” as closeness to the style refs.
- **(b) Supported for A5 at the same short prompt.** Relative to refs-only, A5’s clearest identity-margin gain was Dragon singles (**+0.0742**, 7/7). Duo Dragon rose **+0.0238** on average (6/7). Panda point estimates shifted slightly downward (**−0.0054** singles, **−0.0079** duos), with intervals spanning zero. “Small observed Panda shifts” fits the data. Equivalence would require a defined margin and an equivalence analysis.
- **(c) Supported as an identity-margin trade-off.** A5’s pooled single-shot margin was higher with refs (**+0.0195**, 5/7) and without refs (**+0.0349**, 7/7). A4 had higher average two-shot identity margins for both characters in both settings, with the Dragon direction holding on all seven seeds. Both arms placed **70/70** correctly in each setting.
- **(d) Supported descriptively, with stronger seed agreement for Dragon identity.** A6’s two-shot Dragon margin was lower than both A5’s and A4’s on all seven seeds, with and without refs. With refs, placement was **65/70 vs 70/70** for either comparator, with four worse seeds and three ties. Without refs it was **66/70 vs 70/70**, with three worse seeds and four ties.
- **(e) Supported for the tested reruns.** “Under the tested configuration, all **128/128 matched rerun PNGs were byte-identical**.” This covers A5 and A6, with and without refs, across 16 scenarios at seeds 7 and 42. The four reports and direct file comparisons agree. [Determinism reports](../notes/figures/paper-determinism)

Treat the comparisons as **exploratory**. Across 70 full-sweep comparisons, the smallest attainable two-sided sign-test p-value is `0.015625`, while the Bonferroni threshold at family-wise `α = 0.05` is about `0.000714`. Emphasize effect sizes and seed agreement. The seeds 1–5 sensitivity check preserves the direction of all seven requested deltas, and its smallest attainable two-sided sign-test p-value is `0.0625`.