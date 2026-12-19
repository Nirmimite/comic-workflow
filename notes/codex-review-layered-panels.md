## Verdict: AGREE WITH CHANGES

The plan targets a real failure mode: the experiment reports only **4/12 visually good blend moves**, and its labels were “claude-visual” on close-up sheets, **not human audited**. The judge also passed many bad candidates. Keep two-shot moves held for human review until a replacement is validated.

### Reviewer questions

1. **Is border flood-fill matting sound here? What breaks first?**

   Not reliably. It depends on the character outline enclosing a region and on a usable distinction between paper and character. Graphite shading, hatching, and open strokes can let the fill leak into the figure; border-touching marks can also skew the border-median color estimate. A leak can remove background that belongs in the plate, while a too-tight matte can bite into light character details. White face against white wall is already a documented failure for the difference matte in [move-exp.md](../notes/figures/move-exp.md); that is not the same algorithm, but it illustrates how little contrast the plan’s assumptions can tolerate.

   Treat flood-fill as a proposal and inspect mattes against contrasting backgrounds. Measure failures by character and by feature, including pale face, ears, pencil shading, and boundary-touching hatching. Don’t advance based only on a count of “clean” mattes without a second labeler or a defined, repeatable acceptance rubric.

2. **Is Phase 1 the right go/no-go? Are four seeds enough?**

   Coherence is the right central question: a layered composite that looks pasted is not useful. But “≥2 of 4” is too weak for a go/no-go, especially when the plan also varies harmonization. The plan does not specify blind/randomized presentation, how disagreements are resolved, or whether “coherent” means both versions with and without harmonization pass.

   Four seeds are a cheap screen, not a reliable decision sample. Use them to find obvious problems, then add seeds only for promising conditions and test more than one scene or character arrangement before adopting the method. Include the original P3 and a normal generated P3 as controls, and make labels blind to method. Phase 1’s plate route is also not production-matched: `make_panel.py` uses 4B+A5 with reference crops for single characters, while the proposed plate is text-only. Keep the model family, conditioning, tone handling, and scene specification as close as possible to the production route so the comparison answers the intended question.

3. **Will a 4-step editor create shadows and line continuity in a thin band, or smudge?**

   There’s no evidence in the cited files that it will reliably do either. `iterate.py` uses four-step edits and restores pixels outside selected regions, but its existing move path blends over the **whole panel** before restore; the removal path uses a bounded band only at its final seam pass. Prior smokes report that narrow seam/background checks missed visible stubs, while the move experiment still had line breaks and duplicated props. That makes “thin band plus harmonize” an unvalidated bet. A band may not contain enough context for the editor to continue a desk edge, and a band-only pass cannot fix shadows or lines that need to extend beyond it.

   Compare no-harmonize against harmonize, and include a wider contextual edit region with final restoration outside a controlled mask. Inspect shadows and line continuity separately. Don’t assume that restoring to a feathered band makes everything outside it exact: feathering changes the boundary pixels, and the proposed ~0.03 band needs a precise definition in pixels and alpha.

4. **Is the Phase 2 comparison fair with different start images? What’s better within the constraints?**

   Not as a direct method comparison. The plan correctly discloses that the starts differ, but that means Phase 2 mixes the move method with Phase 1’s reconstruction quality. Comparing a layered result to `blend 4/12` is useful as an end-to-end benchmark, but it cannot show whether layering itself improved moves.

   A cleaner, cheaper test is to use **the same locked starting panel** and compare candidate methods on it: current blend, a deterministic layer translation/recomposition, and—if matte quality passes—a matte-based layer translation. Score both the untouched source and the altered result, with blinded visual labels. Then separately report end-to-end performance starting from generated layered panels. Keep displacements and scale changes matched, as proposed, but record the realized pixel transforms rather than relying on an assumption that `candidates()` values and layer placement align.

5. **What should be reused from the scripts?**

   Reuse the existing four-step editor and `tone_to` for controlled experiments, `restore` for pixel preservation outside a region, and `judge.LOOP_JUDGE` plus the current guards for comparable telemetry. Reuse the loop’s JSONL logging patterns and adapt `seam_sheet.py` to show the same locked start, method, and candidate crops side by side.

   Don’t describe the existing guards as proof of correctness. The journal records false passes for seams, doubled props, and no-op edits; `move-exp.md` records count guards catching only one doubled laptop and one lost chair while missing four doubled laptops. The plan’s “exact pixel diff” can establish that layer pixels changed (or that pixels outside an allowed region stayed identical). It cannot establish that the requested edit happened, that the result is coherent, or that the change is not a no-op in the user’s intended sense.

### Other flaws and controls to add

- **Define the layer model before testing it.** The plan says one background plate plus one layer per character, but does not define alpha conventions, layer bounds, occlusion order, clipping, or what happens when characters overlap. The existing judge’s boxes are approximate whole-character boxes; they are not exact segmentation masks. Anchoring and z-order inferred from those boxes can produce incorrect occlusion.
- **Resolve props explicitly.** The experiment documents the laptop, chair, desk slice, and whiteboard/frame as entangled with character boxes. “Props the character touches go in its layer” needs a labeling rule and a way to split props from the character matte. Otherwise layering risks moving or duplicating the same objects the earlier methods mishandled.
- **Make Phase 0 fail closed.** A bad matte must stop the move test for that sample. Report character pixels lost, background pixels included, and prop overlap, not just a clean/not-clean label. The plan’s ≥3/4 threshold permits one failure per character, which could still make a demo look promising while leaving an unreliable route.
- **Replace “no-op detection becomes exact.”** Exact pixel comparison detects pixel change, not semantic success. Keep semantic checks and a human label; calibrate any pixel threshold on no-op and small-edit controls. The journal says pixel metrics did not separate no-ops from small real edits, and the fixes-2b validation still accepted unchanged no-op candidates.
- **Control the visual review.** Randomize and blind candidate order; label original, baseline, and layered outputs with the same rubric. The current move labels are explicitly unaudited, so they should not be treated as confirmed ground truth.
- **Account for cost and time honestly.** The stated “under ~1 h” estimate omits some planned work: generating the character samples, producing and labeling mattes, preparing plates, reviewing contact sheets, and running judges/telemetry. Also, judge boxes and visual labeling are part of the experiment’s cost even if they are not model-generation time.
- **Keep within the stated model constraint.** The proposed routes can stay with 4B+A5 and FLUX 3 Klein; no 9B or new model download is needed for the initial tests. The segmentation-model fallback is correctly gated on approval.

With these changes, the layered approach is worth testing as a **small, controlled feasibility experiment**, not yet as a replacement edit loop.