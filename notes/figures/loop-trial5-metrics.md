## loop-trial5

Ambiguous instructions (all candidates ambiguous) are excluded from every column.

| set | instructions | accepted | accepted & good | held for review | cand precision | cand recall |
|---|---|---|---|---|---|---|
| tuned | 29 | 27 | 26/29 | 2 | 43/47 | 43/48 |
| held-out-1 | 14 | 14 | 13/14 | 0 | 24/26 | 24/26 |
| held-out-2 | 9 | 7 | 6/9 | 1 | 11/13 | 11/13 |
| all | 52 | 48 | 45/52 | 3 | 78/86 | 78/87 |

Candidates labelled (excl. ambiguous): 112

| type (all sets) | instr good | cand precision | cand recall |
|---|---|---|---|
| scale | 5/5 | 9/9 | 9/9 |
| zoom | 7/7 | 14/14 | 14/14 |
| move | 1/3 | 1/6 | 1/1 |
| face | 3/4 | 3/3 | 3/6 |
| edit | 29/33 | 51/54 | 51/57 |

Failed / not-good instructions:
- dragon-p2 s3 [tuned] turn the dragon to face right: accepted=False good=False
- dragon-p2 s10 [held-out-1] make the dragon look sleepy: accepted=True good=False
- dragon-p2 s12 [held-out-2] remove the mug: accepted=False good=False
- duo-p3 s4 [tuned] move the panda to the left: accepted=True good=False (held for review)
- duo-p3 s17 [held-out-2] move the panda to the right: accepted=True good=False (held for review)
- panda-p1 s3 [tuned] turn the panda to face right: accepted=False good=None
- panda-p1 s5 [tuned] make the panda stop sweating: accepted=False good=False
- panda-p1 s12 [held-out-2] remove the monitor: accepted=False good=False
