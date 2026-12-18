#!/usr/bin/env bash
# Probe the signed URL: is it still valid, and what is the throughput now?
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
U=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['username'])")
K=$(python -c "import json;print(json.load(open('/home/mony/.kaggle/kaggle.json'))['key'])")
API="https://www.kaggle.com/api/v1/competitions/data/download-all/petfinder-ai-fur-good"
URL=$(curl -s -u "$U:$K" -o /dev/null -w "%{redirect_url}" "$API")
echo "url head: ${URL:0:90}..."
echo "--- single range probe ---"
curl -s -o /tmp/probe.bin -r 0-1048575 "$URL" -w "code=%{http_code} bytes=%{size_download} speed=%{speed_download}\n"
echo "--- 8 parallel probes ---"
for i in 0 1 2 3 4 5 6 7; do
  s=$((i*1048576)); e=$((s+1048575))
  ( curl -s -o /dev/null -r ${s}-${e} "$URL" -w "p$i code=%{http_code} bytes=%{size_download} speed=%{speed_download}\n" ) &
done
wait
