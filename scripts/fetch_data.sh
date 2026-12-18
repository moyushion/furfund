#!/usr/bin/env bash
# Download the whole petfinder-ai-fur-good competition data as one zip.
set -uo pipefail
DEST="${1:-/home/mony/petfinder}"
mkdir -p "$DEST"
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
U=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['username'])")
K=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['key'])")
cd "$DEST"
echo "user=$U"
for attempt in 1 2 3; do
  echo "attempt $attempt ..."
  curl -sSL --retry 3 --retry-delay 5 -u "$U:$K" \
    -o data.zip \
    "https://www.kaggle.com/api/v1/competitions/data/download-all/petfinder-ai-fur-good" \
    -w 'HTTP %{http_code} size=%{size_download} time=%{time_total}\n'
  SZ=$(stat -c %s data.zip 2>/dev/null || echo 0)
  echo "zip bytes: $SZ"
  if [ "$SZ" -gt 1000000 ]; then
    echo "DOWNLOAD_OK"
    break
  fi
  head -c 300 data.zip; echo
  sleep 10
done
