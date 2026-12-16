**AGREE WITH CHANGES**

**FIX FIRST**

- None for the fit math or Phase 2 mechanics. The rule keeps the head top and head-centre x fixed. When its guard fires, the scale increases, assuming the nonempty layer alpha extends below the head. Integer rounding and resizing can shift the final alpha edge by about a pixel, so treat `H+2` as the placement target, not a pixel-exact guarantee.
- `iterate.layer_move`’s identity transform uses the manifest’s scale and position unchanged. I independently recomposed the s1 composite from its manifest and original layers; it matched `plate-flux3__s1__none.png` exactly, with zero differing pixels.

**NOTES**

- Proceed with Phase 2 **as exploratory follow-through**, using the v2 s1 composite. The planned blind-start selection gate was not met: the v2 labels identify the images and explicitly say they were not blind. Report this as a post-hoc fix and a known, non-blind start selection. Don’t count the v2 labels as blind Phase 1 evidence or present Phase 2 as starting from a preregistered blind winner.
- Keep the s2 plate out of Phase 2: its recorded v2 label says the darker, scratchier background looks pasted. The s1 label says the figures stand on the floor and run off the frame bottom.
- Report Phase 2 results conditional on this s1 start. Keep the planned comparison clear: layers-none has one deterministic candidate; blend has four candidates, so report blend seed 101 separately from blend best-of-four.

I inspected the diff, scene config, manifests, run log, labels, queue, move implementation, and Phase 2 plan.