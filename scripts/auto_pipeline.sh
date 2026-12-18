#!/usr/bin/env bash
# Wait for the zip to finish assembling, then run the whole pipeline.
set -uo pipefail
ROOT=/home/mony/petfinder
LOG=/home/mony/remote_logs/auto_pipeline.log
exec >> "$LOG" 2>&1
echo "[$(date +%H:%M:%S)] waiting for data.zip ..."
for i in $(seq 1 240); do
  if [ -f "$ROOT/data.zip" ]; then
    SZ=$(stat -c %s "$ROOT/data.zip")
    if [ "$SZ" -eq 3124678208 ]; then
      echo "[$(date +%H:%M:%S)] zip complete ($SZ bytes)"
      break
    fi
  fi
  if grep -q "ASSEMBLED_OK" /home/mony/remote_logs/job_*.log 2>/dev/null; then
    echo "[$(date +%H:%M:%S)] assembler reported ASSEMBLED_OK"
    break
  fi
  sleep 20
done
SZ=$(stat -c %s "$ROOT/data.zip" 2>/dev/null || echo 0)
if [ "$SZ" -ne 3124678208 ]; then
  echo "[$(date +%H:%M:%S)] ABORT: zip size $SZ != 3124678208"
  exit 1
fi
echo "[$(date +%H:%M:%S)] starting pipeline"
bash /home/mony/petfinder/code/scripts/run_pipeline.sh all
echo "[$(date +%H:%M:%S)] pipeline finished"
