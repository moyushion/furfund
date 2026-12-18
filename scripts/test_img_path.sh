#!/usr/bin/env bash
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
cd /home/mony/petfinder/meta
for ref in \
  "petfinder-adoption-prediction/train_images/001e0c6e3-1.jpg" \
  "petfinder-adoption-prediction/train/train_images/001e0c6e3-1.jpg" ; do
  echo "--- trying $ref"
  timeout 60 kaggle competitions download -c petfinder-ai-fur-good -f "$ref" -p . --force 2>&1 | tail -1
done
ls -la *.jpg 2>/dev/null
head -3 train.csv
