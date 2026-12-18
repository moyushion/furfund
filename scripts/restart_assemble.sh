#!/usr/bin/env bash
# Clean restart of the assembler: stop the running job, drop stale tails,
# recompute the missing ranges from the current part sizes.
for pid in $(pgrep -f "fetch_tail" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
for pid in $(pgrep -f "xargs -d .n -P 48" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
for pid in $(pgrep -f "assemble_zip" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 2
for pid in $(pgrep -f "tails/t" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 2
rm -rf /home/mony/petfinder/tails
echo "curl count: $(pgrep -c curl 2>/dev/null || echo 0)"
echo "parts total: $(du -sb /home/mony/petfinder/parts | cut -f1)"
