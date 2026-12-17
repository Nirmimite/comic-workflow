AGREE WITH CHANGES

1. **Keep the sticky note inside its panel.** Its spec box ends at `x = .985`, but `sticky_note()` adds a shadow margin on both sides and centers the larger tile on that box. The note and shadow can spill into the gutter. Clip the overlay to the panel or adjust its position and size to keep the rotated tile within panel bounds.

2. **Guard the label crop and paste at page edges.** `prop_label()` crops the rotated tile’s full bounding box and pastes it back without clipping to the page. PIL permits out-of-bounds crops, which can introduce padding and make paste behavior unreliable at page edges. Clip the box to the page and crop the tile to match before compositing.

The placement checks pass: v3 specs with no `avoid` keys keep all overlays in the avoid list, and v4’s `avoid: false` labels and note are excluded while the whiteboard’s `avoid_box` preserves its v3 geometry. The placement JSON files are identical.