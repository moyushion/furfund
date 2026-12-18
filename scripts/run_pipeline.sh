#!/usr/bin/env bash
# End-to-end FurFund pipeline on the GPU box.
#   bash run_pipeline.sh [stage]
set -uo pipefail

ROOT=/home/mony/petfinder
CODE=$ROOT/code
DATA=$ROOT/data
WORK=$ROOT/work
ART=$ROOT/artifacts

source /home/mony/anaconda3/etc/profile.d/conda.sh
BASE=/home/mony/anaconda3/bin/python
GPU=/home/mony/anaconda3/envs/ultralytics/bin/python

mkdir -p "$DATA" "$WORK" "$ART"
cd "$CODE"
log() { echo "[$(date +%H:%M:%S)] === $*"; }

stage_prep() {
  log "feature engineering + photo statistics"
  "$BASE" src/data_prep.py --data "$DATA" --out "$WORK"
}

stage_tabular() {
  log "tabular models (M1a/M1b readiness, M1c 5-class, M2 fee, M3 segments)"
  "$BASE" src/train_tabular.py --data "$WORK" --out "$ART" --folds 5 --reuse
}

stage_image() {
  log "image models (frozen probe + fine-tuned CNN) on GPU"
  "$GPU" src/train_image.py --data "$DATA" --out "$ART" --folds 5 --epochs 5 --size 176 --arch resnet18 --mode both
}

stage_fusion() {
  log "re-run tabular with the OOF image probability stacked in"
  "$BASE" src/train_tabular.py --data "$WORK" --out "$ART" --folds 5 --image-prob "$ART/image_prob.csv"
}

stage_trust() {
  log "abuse model"
  "$BASE" src/train_trust.py --out "$ART"
}

stage_artifacts() {
  log "build static artefacts for the web app"
  "$BASE" src/build_artifacts.py --data "$WORK" --artifacts "$ART" --app "$CODE/app" --n-pets 900 --photos 2
  du -sh "$CODE/app/data" "$CODE/app/img"
}

case "${1:-all}" in
  prep) stage_prep ;;
  tabular) stage_tabular ;;
  image) stage_image ;;
  fusion) stage_fusion ;;
  trust) stage_trust ;;
  artifacts) stage_artifacts ;;
  all)
    stage_prep; stage_trust; stage_tabular; stage_image; stage_fusion; stage_artifacts ;;
  *) echo "unknown stage: $1"; exit 1 ;;
esac
log "done: ${1:-all}"
