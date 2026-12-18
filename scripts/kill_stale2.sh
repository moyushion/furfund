#!/usr/bin/env bash
# Kill every remaining stale downloader, then restart the assembler cleanly so
# it recomputes the missing-tail offsets from the CURRENT part sizes.
for pid in $(pgrep -f "fetch_part" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
for pid in $(pgrep -f "xargs -d .n -P 16" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
for pid in $(pgrep -f "fetch_zip_parallel" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 1
for pid in $(pgrep -f "subs/s" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 2
echo "xargs left:"; pgrep -a -f xargs | cut -c1-90
echo "curl count: $(pgrep -c curl 2>/dev/null || echo 0)"
rm -rf /home/mony/petfinder/subs
echo "parts:"; ls -l /home/mony/petfinder/parts | tail -n +2 | awk '{print $5, $9}'
