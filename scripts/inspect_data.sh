#!/usr/bin/env bash
source /home/mony/anaconda3/etc/profile.d/conda.sh
export PATH=/home/mony/anaconda3/bin:$PATH
cd /home/mony/petfinder/meta
echo "=== breed_labels.csv ==="; head -4 breed_labels.csv; wc -l breed_labels.csv
echo "=== color_labels.csv ==="; cat color_labels.csv
echo "=== state_labels.csv ==="; head -4 state_labels.csv; wc -l state_labels.csv
echo "=== train.csv stats ==="
python - <<'PY'
import pandas as pd
df = pd.read_csv("/home/mony/petfinder/meta/train.csv")
print(df.shape)
print(df.dtypes)
for c in ["Type","Age","Gender","MaturitySize","FurLength","Vaccinated","Dewormed","Sterilized","Health","Quantity","AdoptionSpeed"]:
    print(c, "->", sorted(df[c].unique())[:12])
print("PhotoAmt describe:"); print(df["PhotoAmt"].describe())
print("total photos:", df["PhotoAmt"].sum())
print("Fee describe:"); print(df["Fee"].describe())
print("nulls:"); print(df.isna().sum()[df.isna().sum()>0])
print(df[["PetID","Name","Age","Breed1","Breed2","PhotoAmt","AdoptionSpeed"]].head(3).to_string())
PY
echo "=== image path test ==="
PID=$(python -c "import pandas as pd; print(pd.read_csv('/home/mony/petfinder/meta/train.csv')['PetID'].iloc[0])")
echo "pet: $PID"
timeout 60 kaggle competitions download -c petfinder-ai-fur-good -f "petfinder-adoption-prediction/train_images/${PID}-1.jpg" -p . --force 2>&1 | tail -1
ls -la *.jpg 2>/dev/null
