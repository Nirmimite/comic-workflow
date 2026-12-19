#!/bin/zsh
# Download only the files mflux loads (scripts/mflux_patterns.json), with Xet on.
# Lesson from 2026-12-12: Xet buffers chunks in RAM (up to ~6.4 GB here) before writing, so disk size
# stays flat for minutes during a healthy download. Never judge Xet progress by `du`.
# This script logs progress (Xet log bytes + disk) every 60 s and only retries if `hf` exits non-zero.
# Usage: fetch.sh <repo> [revision]  -> touches runs/.fetched/<org--name> on success; log: runs/fetch.log
cd "${0:A:h}/.."
REPO=$1; REV=$2; MAX=${MAX:-5}
DIR=~/.cache/huggingface/hub/models--${REPO//\//--}
MARK=runs/.fetched/${REPO//\//--}; mkdir -p runs/.fetched
XLOGS=~/.cache/huggingface/xet/logs
# Cap Xet RAM buffers (default here: 1.6 GB base, 6.4 GB limit) so downloads do not push generation into swap.
export HF_XET_RECONSTRUCTION_DOWNLOAD_BUFFER_SIZE=512mb HF_XET_RECONSTRUCTION_DOWNLOAD_BUFFER_LIMIT=1gb HF_XET_RECONSTRUCTION_MIN_PREFETCH_BUFFER=256mb
log() { echo "$(date '+%H:%M:%S') [fetch $REPO] $*" | tee -a runs/fetch.log; }
[[ -f $MARK ]] && { log "already fetched"; exit 0; }
PATS_RAW="$(${DPVD_PYTHON:-$HOME/.venvs/comic-workflow/bin/python} -c "import json,sys; print('\n'.join(json.load(open('scripts/mflux_patterns.json'))[sys.argv[1]]))" $REPO)" \
  || { log "pattern extraction failed for $REPO (check DPVD_PYTHON and scripts/mflux_patterns.json); aborting"; exit 2; }
PATS=(${(f)PATS_RAW})
(( ${#PATS} > 0 )) || { log "no include patterns for $REPO (check DPVD_PYTHON and scripts/mflux_patterns.json); aborting"; exit 2; }
INC=(); for p in $PATS; do INC+=(--include "$p"); done
for attempt in $(seq 1 $MAX); do
  log "attempt $attempt, patterns: ${PATS[*]}"
  REVARG=(); [[ -n $REV ]] && REVARG=(--revision $REV)
  hf download "$REPO" $REVARG $INC >/dev/null 2>>runs/fetch.log &
  pid=$!
  while kill -0 $pid 2>/dev/null; do
    sleep 60
    xl=$(/bin/ls -t $XLOGS/*.log 2>/dev/null | head -1)
    xb=$(grep -oE 'observed bytes sent so far = [0-9]+' "$xl" 2>/dev/null | tail -1 | grep -oE '[0-9]+$')
    bw=$(grep -oE 'predicted bandwidth = [0-9]+' "$xl" 2>/dev/null | tail -1 | grep -oE '[0-9]+$')
    log "progress: xet_bytes=$(( ${xb:-0} / 1048576 ))MB xet_bw=$(( ${bw:-0} / 1024 ))KB/s disk=$(( $(du -sk $DIR 2>/dev/null | cut -f1) / 1024 ))MB"
  done
  wait $pid; code=$?
  if (( code == 0 )); then touch $MARK; log "done (disk $(( $(du -sk $DIR | cut -f1) / 1024 )) MB)"; exit 0; fi
  log "hf exited $code, retrying in 30s"; sleep 30
done
log "FAILED after $MAX attempts"; exit 1
