#!/usr/bin/env bash
# Retry `kaggle kernels push` until a GPU session slot frees up.
cd "$(dirname "$0")/../notebooks" || exit 1
for i in $(seq 1 25); do
  echo "=== attempt $i at $(date '+%H:%M:%S') ==="
  out=$(timeout 200 kaggle kernels push -p . 2>&1)
  echo "$out" | tail -2
  if echo "$out" | grep -q "successfully pushed"; then
    echo "PUSH_OK"
    exit 0
  fi
  sleep 180
done
echo "PUSH_GAVE_UP"
exit 1
