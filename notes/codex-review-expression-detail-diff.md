AGREE

1. The default-off prompt is byte-identical: `with_detail(..., False)` returns the original instruction, and both editor routes keep their existing surrounding prompt text. `check()` is unchanged, so its request question still uses the plain instruction.

2. Map historical controls by **instruction and seed**, not by step number or filename alone. In the queue, step 1 is “make the panda smile” and step 2 is “make the dragon look surprised”; in Phase 3, those are steps 3 and 4, respectively. Thus queue `r1-1-s101` maps to Phase 3 `r1-3-s101` for smile, and queue `r1-2-s101` maps to `r1-4-s101` for surprised; apply the same mapping for seeds 102–104.

3. The queue preserves the planned comparison setup: both arms use the Phase 3 starts, four candidates with seeds 101–104, one round, independent edits, and restore. Treat Phase 3 as the plan specifies: a same-seed historical control, not a randomized paired run.