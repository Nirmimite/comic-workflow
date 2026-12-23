#!/bin/zsh
# CPU-only results keeper: every 2 min, score any finished eval run that has no scores yet,
# and re-sync download logs into Trackio. Safe to run alongside GPU jobs.
cd "${0:A:h}/.."
PY=${DPVD_PYTHON:-$HOME/.venvs/comic-workflow/bin/python}
while true; do
  for s in runs/2026*/summary.json(N); do
    r=${s:h}
    [[ $r == *-paper-* ]] && continue   # paper-seeds runs are scored and gated by queue_paper_seeds.sh
    [[ -d $r/out && ! -f $r/scores_summary.json ]] || continue
    [[ -n $(/bin/ls $r/out/*.json 2>/dev/null) ]] || continue
    echo "$(date '+%H:%M:%S') scoring $r"
    nice -n 10 $PY eval/score.py $r 2>&1 | grep '^{' 
  done
  nice -n 10 $PY scripts/sync_downloads.py >/dev/null 2>&1
  sleep 120
done
