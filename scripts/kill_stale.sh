#!/usr/bin/env bash
# Kill ONLY the stale fetch_zip_resume job (writes into subs/), leaving the
# active assemble job (writes into tails/) alone.
for pid in $(pgrep -f "fetch_sub" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
for pid in $(pgrep -f "xargs -d .n -P 64" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
for pid in $(pgrep -f "fetch_zip_resume" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 1
# any curl still writing into subs/ is stale
for pid in $(pgrep -f "subs/s" 2>/dev/null); do kill -9 "$pid" 2>/dev/null; done
sleep 2
echo "remaining xargs:"
pgrep -a -f "xargs" | sed 's/GoogleAccessId=[^&]*/GoogleAccessId=.../' | cut -c1-140
echo "curl count: $(pgrep -c curl 2>/dev/null || echo 0)"
echo "tails size: $(du -sh /home/mony/petfinder/tails 2>/dev/null | cut -f1)"
echo "subs size : $(du -sh /home/mony/petfinder/subs 2>/dev/null | cut -f1)"
