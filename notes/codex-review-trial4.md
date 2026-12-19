## Bugs

- [scripts/iterate.py](../scripts/iterate.py#L623): A two-shot move marked `needs_review` is still made the current image, and the loop continues from it. The flag only writes to the log and prints a message; it does not pause the run. If review is meant to prevent unreviewed moves from feeding later steps or `final.png`, this does not enforce it.
- [scripts/iterate.py](../scripts/iterate.py#L550): `--outline-paste` is exposed as a general option, but it invokes GrabCut on every composite move/resize. The notes say this approach made artifacts worse and was reverted. Keeping it runnable risks reintroducing that known failure path.

## Decisions and review flag

I agree with keeping the existing rectangle composite as the default, given the reported GrabCut/inpainting results. The new background comparison is a reasonable extra guard, but trial results show judge acceptance still isn’t reliable for moves.

I agree with flagging two-shot moves for human review: the reported move precision is poor, and the missed defects are visible collateral damage. The current flag is useful for traceability, but it should block downstream use if the intent is a real review gate.

The journal’s last section only says trial 4 was queued; I don’t see a later section recording trial 4 decisions. I can’t assess decisions beyond the notes provided.

## Top 3 next steps

1. Make `needs_review` a real gate, or clearly treat it as a log-only warning and avoid presenting the result as reviewed.
2. Keep the GrabCut path disabled or remove the option unless new evidence supports it.
3. Inspect and label the false-accepted two-shot moves, then evaluate a narrower composite/restore approach against those cases before relying on automated acceptance.