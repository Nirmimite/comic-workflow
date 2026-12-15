## loop-trial4

Ambiguous instructions (all candidates ambiguous) are excluded from every column.

| set | instructions | accepted | accepted & good | held for review | cand precision | cand recall |
|---|---|---|---|---|---|---|
| tuned | 29 | 27 | 26/29 | 0 | 43/47 | 43/48 |
| held-out-1 | 14 | 13 | 12/14 | 0 | 24/26 | 24/24 |
| all | 43 | 40 | 38/43 | 0 | 67/73 | 67/72 |

Candidates labelled (excl. ambiguous): 92

| type (all sets) | instr good | cand precision | cand recall |
|---|---|---|---|
| scale | 5/5 | 9/9 | 9/9 |
| zoom | 7/7 | 14/14 | 14/14 |
| move | 1/2 | 1/4 | 1/1 |
| face | 3/4 | 3/3 | 3/6 |
| edit | 22/25 | 40/43 | 40/42 |

Failed / not-good instructions:
- dragon-p2 s3 [tuned] turn the dragon to face right: accepted=False good=False
- dragon-p2 s10 [held-out-1] make the dragon look sleepy: accepted=True good=False
- duo-p3 s4 [tuned] move the panda to the left: accepted=True good=False
- duo-p3 s14 [held-out-1] add a coffee mug on the desk: accepted=False good=False
- panda-p1 s3 [tuned] turn the panda to face right: accepted=False good=None
- panda-p1 s5 [tuned] make the panda stop sweating: accepted=False good=False
