AGREE WITH CHANGES

1. **Fix the placement claim.** `auto_place()` receives every panel overlay and uses each overlay’s `x/y/w/h` both to penalize balloon overlap and to score tail paths. The new p1 and p2 overlays can change their balloon placements; changing the whiteboard height can also change p3 placement. To keep placements identical to v3, preserve v3’s overlay geometry as the placement avoid list while rendering the v4 overlays separately, or explicitly reuse the v3 placement results. Compare those results in the placement log.

2. **The DEPLOY geometry checks out.** With four steps, the last row’s bottom is `y + h × (0.18 + 0.78 × 0.91)`. At `y=.430` and `h=.195`, that is `.6035` of the panel height, so it stays at or above the stated `.605` boundary. The plan should say this is the row box/text geometry; the last step is unboxed in `whiteboard()`.

3. **Include the renderer work in the implementation scope.** The current script only draws `screen` and `whiteboard` overlays. Adding `label` and `note` requires dispatch and drawing code for both types; the plan currently describes those as spec additions but doesn’t explicitly call out the renderer changes.

4. **Add checks for the new lettering’s fit and appearance.** Verify that the rotated labels and note stay within their prop bounds, remain legible at full resolution, and that the note’s shadow and softened treatment do not obscure the screen or nearby art. The existing visual checks cover faces and DEPLOY, but not these details.