#!/usr/bin/env bash
# Fetch petfinder-ai-fur-good competition data as a parallel-range zip download.
# 1) resolve the signed GCS url via the kaggle API (authenticated redirect)
# 2) learn the total size
# 3) pull N parallel byte ranges, then concatenate
set -uo pipefail
DEST="${1:-/home/mony/petfinder}"
PARTS="${2:-16}"
mkdir -p "$DEST"
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
U=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['username'])")
K=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['key'])")
cd "$DEST"

API="https://www.kaggle.com/api/v1/competitions/data/download-all/petfinder-ai-fur-good"
URL=$(curl -s -u "$U:$K" -o /dev/null -w "%{redirect_url}" "$API")
if [ -z "$URL" ]; then echo "NO_REDIRECT"; exit 1; fi
echo "signed url ok"
SIZE=$(curl -s -I "$URL" | tr -d '\r' | awk '/[Cc]ontent-[Ll]ength/{print $2}' | tail -1)
SIZE=${SIZE:-0}
echo "total size: $SIZE bytes"
if [ "$SIZE" -lt 1000000 ]; then echo "BAD_SIZE"; exit 2; fi

rm -rf parts && mkdir -p parts
CHUNK=$(( (SIZE + PARTS - 1) / PARTS ))
echo "chunk size: $CHUNK, parts: $PARTS"

for i in $(seq 0 $((PARTS-1))); do
  s=$((i*CHUNK)); e=$((s+CHUNK-1)); [ $e -ge $SIZE ] && e=$((SIZE-1))
  echo "$s $e parts/p$(printf '%03d' $i)"
done > ranges.txt

fetch_part() {
  read -r s e out <<< "$1"
  for attempt in 1 2 3 4 5; do
    curl -s --max-time 3600 --retry 2 -r "${s}-${e}" "$URL" -o "$out"
    got=$(stat -c %s "$out" 2>/dev/null || echo 0)
    want=$((e - s + 1))
    if [ "$got" -eq "$want" ]; then echo "OK $out $got"; return 0; fi
    echo "RETRY $out attempt=$attempt got=$got want=$want"
    sleep 5
  done
  echo "FAIL $out"
  return 1
}
export -f fetch_part
export URL

cat ranges.txt | xargs -d '\n' -P "$PARTS" -I{} bash -c 'fetch_part "$@"' _ {}

cat parts/p* > data.zip
FINAL=$(stat -c %s data.zip)
echo "assembled: $FINAL / $SIZE"
if [ "$FINAL" -eq "$SIZE" ]; then echo "ASSEMBLED_OK"; else echo "SIZE_MISMATCH"; fi
rm -rf parts
