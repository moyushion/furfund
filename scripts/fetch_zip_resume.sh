#!/usr/bin/env bash
# Resume the petfinder competition zip download with higher parallelism.
# Each existing part file is a byte-prefix of its range, so we continue from
# the current file size and split the remainder into small sub-ranges.
set -uo pipefail
DEST="${1:-/home/mony/petfinder}"
SUB_MB="${2:-24}"
PARTS="${3:-64}"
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
echo "size=$SIZE chunk=$CHUNK"

rm -rf subs && mkdir -p subs
: > jobs.txt
i=0
while [ $i -lt 16 ]; do
  s=$((i*CHUNK)); e=$((s+CHUNK-1)); [ $e -ge $SIZE ] && e=$((SIZE-1))
  f="parts/p$(printf '%03d' $i)"
  have=0; [ -f "$f" ] && have=$(stat -c %s "$f")
  want=$((e - s + 1))
  if [ "$have" -ge "$want" ]; then echo "part $i complete"; i=$((i+1)); continue; fi
  start=$((s + have))
  nsub=$(( (e - start + SUB_MB*1024*1024) / (SUB_MB*1024*1024) + 1 ))
  j=0
  while [ $j -lt $nsub ]; do
    ss=$((start + j*SUB_MB*1024*1024)); ee=$((ss + SUB_MB*1024*1024 - 1))
    [ $ee -gt $e ] && ee=$e
    if [ $ss -le $e ]; then
      echo "$ss $ee subs/s$(printf '%03d' $i)_$(printf '%03d' $j)" >> jobs.txt
    fi
    j=$((j+1))
  done
  i=$((i+1))
done
echo "sub-jobs: $(wc -l < jobs.txt)"

fetch_sub() {
  read -r s e out <<< "$1"
  [ -f "$out" ] && [ "$(stat -c %s "$out")" -eq $((e-s+1)) ] && { echo "SKIP $out"; return 0; }
  for attempt in 1 2 3 4 5 6; do
    curl -s --max-time 3600 --retry 2 -r "${s}-${e}" "$URL" -o "$out"
    got=$(stat -c %s "$out" 2>/dev/null || echo 0)
    want=$((e - s + 1))
    [ "$got" -eq "$want" ] && { echo "OK $out"; return 0; }
    sleep $((attempt*4))
  done
  echo "FAIL $out"
  return 1
}
export -f fetch_sub
export URL

cat jobs.txt | xargs -d '\n' -P "$PARTS" -I{} bash -c 'fetch_sub "$@"' _ {}
echo "--- all subs done, assembling ---"

rm -f data.zip
ok=1
i=0
while [ $i -lt 16 ]; do
  s=$((i*CHUNK)); e=$((s+CHUNK-1)); [ $e -ge $SIZE ] && e=$((SIZE-1))
  f="parts/p$(printf '%03d' $i)"
  have=0; [ -f "$f" ] && have=$(stat -c %s "$f")
  want=$((e - s + 1))
  if [ "$have" -lt "$want" ]; then
    for sub in $(ls subs/s$(printf '%03d' $i)_* 2>/dev/null | sort); do
      cat "$sub" >> "$f"
    done
  fi
  newhave=$(stat -c %s "$f")
  [ "$newhave" -eq "$want" ] || { echo "PART $i incomplete: $newhave/$want"; ok=0; }
  i=$((i+1))
done

cat parts/p* > data.zip
FINAL=$(stat -c %s data.zip)
echo "assembled: $FINAL / $SIZE"
if [ "$FINAL" -eq "$SIZE" ] && [ "$ok" -eq 1 ]; then
  echo "ASSEMBLED_OK"
  rm -rf subs parts
else
  echo "ASSEMBLE_FAILED"
fi
