#!/usr/bin/env bash
pkill -9 curl 2>/dev/null
sleep 3
echo "curls left: $(pgrep -c curl 2>/dev/null || echo 0)"
pkill -f fetch_zip_resume 2>/dev/null
pkill -f fetch_zip_parallel 2>/dev/null
sleep 1
ls -l /home/mony/petfinder/parts 2>/dev/null | awk '{s+=$5} END {print "parts bytes:", s}'
