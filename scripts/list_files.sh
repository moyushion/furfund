#!/usr/bin/env bash
# Stream the competition file list and keep only the non-image files.
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
cd /home/mony/petfinder
kaggle competitions files -c petfinder-ai-fur-good --page-size 1000 2>&1 \
  | grep -viE '\.(jpg|jpeg|png)$' \
  | grep -vE 'Next Page Token' \
  > /home/mony/petfinder/filelist.txt
echo "---- done ----"
cat /home/mony/petfinder/filelist.txt
