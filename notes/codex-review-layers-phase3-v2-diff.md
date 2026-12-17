AGREE WITH CHANGES

1. **Fix mask geometry and clamping in `char_tone`.** The resized region slices clamp their starts at zero but not their ends; negative or out-of-bounds box coordinates can produce incorrect or empty masks. Clamp all four scaled bounds to the resized image dimensions, then reject a box that is empty after clamping.

2. **Make the histogram procedure genuinely symmetric.** The target histogram uses `src.resize(...)` with the source layer’s alpha mask, while candidate histograms use `curve(raw, g)` and the matte from that same candidate. The source side should also be evaluated after `chroma_matte` and use that resulting alpha mask, per the plan. Otherwise the two histograms compare different pixel-selection procedures.

3. **Preserve v1 behavior when `--layer-edit-version` is 1.** The default and CLI wiring are correct, and the new prompt clause is gated to v2 gestures. But `layer_edit` also assigns the return from `tone_to(raw, gim)` to `ed` and mattes `ed` afterward. Confirm this matches the old v1 path exactly, including saved intermediate outputs and metrics; otherwise keep the prior v1 flow intact.

4. **Clamp expression-box pixel bounds before constructing the mask.** `box` is computed before `char_tone` and before use, as required. However, the blur can extend outside the layer bounds, and `ext` may then produce a panel region outside the canvas. Clip the feather support to layer dimensions before placing it and logging `region_panel`.

The v2 gamma score is computed after `chroma_matte`, and the gesture prompt addition is limited to v2 layer gestures. The premultiplied region mix itself is unchanged. The supplied sanity results are encouraging, but they do not resolve the source/candidate mask asymmetry or prove exactness for v2 outputs.