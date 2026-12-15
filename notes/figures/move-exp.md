# Two-shot move/resize experiment (fixes-2, 2026-12-15)

Panel P3 (duo), 3 instructions x 4 seeds x 1 round, --independent --restore. Labels: claude-visual on seam close-up
sheets (notes/figures/move-exp-human.jsonl), not human-audited.

| method | good | judge passed | passed & bad |
|---|---|---|---|
| blend | 4/12 | 7 | 4 |
| remove-paste | 0/12 | 8 | 8 |
| remove-matte-v1 | 0/12 | 4 | 4 |
| remove-matte-v2 | 0/12 | 7 | 7 |

- blend (cut rectangle, flat fill, whole-panel blend, restore outside old∪new): panda-left 0/4 (frame stub every time), dragon-right 3/4, panda-smaller 1/4.
- remove-paste (removal plate + rectangle paste + band blend): the rectangle carries the laptop/frame corner while the plate keeps them → doubled laptop 4/4; re-pasting the other character's box restored the dragon's old arm → extra arm 4/4.
- remove-matte v1 (difference matte start vs plate, hull): white panda face ≈ white wall → needed a hull; old laptop sliver redrawn as a half laptop; chair left behind; dragon removal replaces the dragon (panda, t-shirt dragon) instead of removing it.
- remove-matte v2 (+ carry the character's props: chair, laptop): one laptop, chair moves, but the laptop box carries a desk slice → stepped desk edge; ear clipped by the judge box on resize; dragon unchanged (removal fails).
- Decision: keep blend; two-shot moves stay held for human review. Count guard (objects near the move, full-panel counts) kept but limited to countable props: caught 1 doubled laptop + 1 lost chair, missed 4 doubled laptops.
