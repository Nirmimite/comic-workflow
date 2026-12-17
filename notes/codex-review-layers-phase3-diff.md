AGREE WITH CHANGES

1. **Fix the exactness checker for full-panel regions.** A gesture logs `region_panel: [0, 0, 1, 1]`, leaving `out_mask` empty. The checker then calls `.max()` on that empty array and crashes. Skip the outside-region maximum when no pixels are outside the region, or report it as not applicable.

2. **Keep the no-op metric scoped to the edited layer change.** `layer_edit()` computes `mean_dL` between the original layer and the *feather-mixed* layer. That can dilute the editor’s actual change at the region’s feathered edge. Compute it from the original and edited layers within the defined hard region, with alpha weighting, so the pre-registered threshold measures the edit itself.

The other reviewed mechanics look consistent with the plan: RGB is mixed premultiplied with alpha; the expression feather support is mapped from layer pixels using `scale`, `x`, and `y`; the changed-pixel bbox plus restore feather populates `seam_region`; removal is deterministic and yields one candidate; and the queue’s start and manifest paths exist and resolve from the repository root. The blend and layers arms use the same `check()` and guard logic for these edit steps.