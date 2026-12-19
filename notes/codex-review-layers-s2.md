**AGREE WITH CHANGES**

### FIX FIRST

- In [queue_layers_s2.sh](../scripts/queue_layers_s2.sh#L9), the `sheet` command’s exit status is ignored. If sheet generation fails, the script still exits successfully. Propagate that failure so the phase cannot be reported as complete without its review sheet.
- Treat the configured seed 1 target as provisional until the pre-registered rule is verified against all four seeds. The target contact sheet shows seed 1 has the intended opposing layout and no character overlap, but the YAML hardcodes seed 1 and the supplied `.locate.json` covers only that seed. I can’t verify the “lowest seed passing canon” part from the listed evidence.

### NOTES

- The `--scene` override covers the S2 target, layers, z-order, props, plate prompt, background reference box, controls, and dimensions. For this S2 config, `P3_META` and the default P3 controls glob are bypassed because explicit controls are supplied. Tone matching uses the configured target image. `masks()` does retain a definition-time default size, but S2 is 1152×768, so it matches here; it could break a differently sized future scene.
- `parse` maps “make the panda a little bigger” to `zoom` with factor 1.15. With two characters, `candidates` routes that through `layer_move` in the layers run and through `composite` in the blend run. `check()` requires relative area growth above 1.08; an ideal 1.15 scale gives about 1.32× area, so the threshold is reachable. It checks the judge-detected boxes, which makes it a semantic approximation of the pixel transform.
- Dropping harmonize and 4B plates is a reasonable S2 screen based on the earlier results: harmonize performed poorly and 4B plates failed the prior coherence labels. Those results support prioritizing a no-harmonize FLUX 3 plate run, but don’t establish S2-specific performance before its Phase 1 sheet is labeled.
- The S2 design is a useful second stress case: it changes sides, pose, and background prop, and adds the pointing gesture to check separately. It is a weaker comparison in a few respects: the target uses a different production path from P3, Phase 2 gives layers one deterministic candidate versus four blend candidates, and the S2 Phase 1 labels are single-rater. Keep those limits explicit in the report.
- Manifest derivation from a selected `__none.png` start works for the documented naming convention. Phase 1’s `flux3` path also correctly skips P3 control generation when explicit S2 controls are configured.