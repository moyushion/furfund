#!/usr/bin/env bash
# Try to pull the small metadata files individually (fast path).
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
mkdir -p /home/mony/petfinder/meta
cd /home/mony/petfinder/meta
for ref in \
  "petfinder-adoption-prediction/train.csv" \
  "petfinder-adoption-prediction/train/train.csv" \
  "petfinder-adoption-prediction/breed_labels.csv" \
  "petfinder-adoption-prediction/color_labels.csv" \
  "petfinder-adoption-prediction/state_labels.csv" ; do
  echo "--- trying $ref"
  timeout 120 kaggle competitions download -c petfinder-ai-fur-good -f "$ref" -p . --force 2>&1 | tail -2
done
echo "==== files ===="
ls -la
