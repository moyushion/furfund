#!/usr/bin/env bash
# Finish the petfinder competition zip: for every part file, download the
# missing tail (starting from the part's CURRENT size) and concatenate.
# Safe to run after any previous attempt: it never relies on stale offsets.
set -uo pipefail
DEST="${1:-/home/mony/petfinder}"
SUB_MB="${2:-16}"
PARTS="${3:-48}"
mkdir -p "$DEST"
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
U=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['username'])")
K=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['key'])")
cd "$DEST"

API="https://www.kaggle.com/api/v1/competitions/data/download-all/petfinder-ai-fur-good"
URL=$(curl -s -u "$U:$K" -o /dev/null -w "%{redirect_url}" "$API")
[ -z "$URL" ] && { echo "NO_REDIRECT"; exit 1; }
SIZE=$(curl -s -I "$URL" | tr -d '\r' | awk '/[Cc]ontent-[Ll]ength/{print $2}' | tail -1)
SIZE=${SIZE:-0}
CHUNK=$(( (SIZE + 15) / 16 ))
SUB=$(( SUB_MB * 1024 * 1024 ))
echo "size=$SIZE chunk=$CHUNK sub=$SUB"

rm -rf tails && mkdir -p tails
: > jobs.txt
i=0
while [ $i -lt 16 ]; do
  s=$((i*CHUNK)); e=$((s+CHUNK-1)); [ $e -ge $SIZE ] && e=$((SIZE-1))
  f="parts/p$(printf '%03d' $i)"
  have=0; [ -f "$f" ] && have=$(stat -c %s "$f")
  want=$((e - s + 1))
  if [ "$have" -ge "$want" ]; then echo "part $i complete"; i=$((i+1)); continue; fi
  start=$((s + have))
  j=0
  while [ $start -le $e ]; do
    ee=$((start + SUB - 1)); [ $ee -gt $e ] && ee=$e
    echo "$start $ee tails/t$(printf '%03d' $i)_$(printf '%03d' $j)" >> jobs.txt
    start=$((ee + 1)); j=$((j + 1))
  done
  i=$((i+1))
done
echo "tail jobs: $(wc -l < jobs.txt)"

fetch_tail() {
  read -r s e out <<< "$1"
  [ -f "$out" ] && [ "$(stat -c %s "$out")" -eq $((e-s+1)) ] && { echo "SKIP $out"; return 0; }
  for attempt in 1 2 3 4 5 6; do
    curl -s --max-time 3600 --retry 2 -r "${s}-${e}" "$URL" -o "$out"
    got=$(stat -c %s "$out" 2>/dev/null || echo 0)
    [ "$got" -eq $((e-s+1)) ] && { echo "OK $out"; return 0; }
    sleep $((attempt*4))
  done
  echo "FAIL $out"; return 1
}
export -f fetch_tail
export URL

cat jobs.txt | xargs -d '\n' -P "$PARTS" -I{} bash -c 'fetch_tail "$@"' _ {}
echo "--- tails done, assembling ---"

rm -f data.zip
ok=1
i=0
while [ $i -lt 16 ]; do
  s=$((i*CHUNK)); e=$((s+CHUNK-1)); [ $e -ge $SIZE ] && e=$((SIZE-1))
  f="parts/p$(printf '%03d' $i)"
  want=$((e - s + 1))
  for t in $(ls tails/t$(printf '%03d' $i)_* 2>/dev/null | sort); do
    cat "$t" >> "$f"
  done
  newhave=$(stat -c %s "$f")
  if [ "$newhave" -ne "$want" ]; then echo "PART $i incomplete: $newhave/$want"; ok=0; fi
  i=$((i+1))
done

cat parts/p* > data.zip
FINAL=$(stat -c %s data.zip)
echo "assembled: $FINAL / $SIZE"
if [ "$FINAL" -eq "$SIZE" ] && [ "$ok" -eq 1 ]; then
  echo "ASSEMBLED_OK"
  rm -rf tails subs parts
else
  echo "ASSEMBLE_FAILED"
fi
