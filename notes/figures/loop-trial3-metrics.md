## loop-trial3

Ambiguous instructions (all candidates ambiguous) are excluded from every column.

| set | instructions | accepted | accepted & good | held for review | cand precision | cand recall |
|---|---|---|---|---|---|---|
| tuned | 29 | 17 | 16/29 | 0 | 25/27 | 25/39 |
| held-out-1 | 2 | 2 | 2/2 | 0 | 3/3 | 3/4 |
| all | 31 | 19 | 18/31 | 0 | 28/30 | 28/43 |

Candidates labelled (excl. ambiguous): 88

| type (all sets) | instr good | cand precision | cand recall |
|---|---|---|---|
| scale | 5/5 | 9/9 | 9/9 |
| zoom | 1/4 | 1/1 | 1/6 |
| move | 1/2 | 1/3 | 1/1 |
| face | 2/4 | 2/2 | 2/6 |
| edit | 9/16 | 15/15 | 15/21 |

Failed / not-good instructions:
- dragon-p2 s2 [tuned] make the dragon bigger: accepted=False good=False
- dragon-p2 s3 [tuned] turn the dragon to face right: accepted=False good=False
- duo-p3 s4 [tuned] move the panda to the left: accepted=True good=False
- duo-p3 s8 [tuned] make the panda smile: accepted=False good=False
- duo-p3 s9 [tuned] make the dragon look surprised: accepted=False good=False
- duo-p3 s10 [tuned] make the dragon close his eyes: accepted=False good=False
- duo-p3 s11 [tuned] remove the laptop from the desk: accepted=False good=False
- panda-p1 s2 [tuned] make the panda bigger: accepted=False good=False
- panda-p1 s3 [tuned] turn the panda to face right: accepted=True good=None
- panda-p1 s5 [tuned] make the panda stop sweating: accepted=False good=False
- panda-p1 s7 [tuned] add a plant on the windowsill: accepted=False good=False
- panda-p4 s2 [tuned] make the panda bigger: accepted=False good=False
- panda-p4 s3 [tuned] turn the panda to face left: accepted=False good=False
- panda-p4 s5 [tuned] remove the laptop from the desk: accepted=False good=False
