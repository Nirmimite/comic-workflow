OK

- Duo behavior is logically unchanged: the same `per_char` cases still use `layer_move`, `remove_paste`, or `composite`.
- Single-panel moves and scales now use the character route only when routing resolves to `layers`. Single-panel zoom remains a crop; other single-panel non-layer routes keep their previous branches.
- `Tools.layer_move` supports a one-layer manifest: it composites over the plate, transforms the matching layer, and writes a new manifest when harmonization is `none`.
- For this run’s `auto` route, the new manifest makes `layer_exact()` run. In `main()`, `layer_op_` then marks the accepted move for review and stops the chained run.
- `op` resolves to `layer_move` for layered move/scale, `panel_zoom` for single-panel zoom, and `panel_<kind>` for the remaining panel branches.