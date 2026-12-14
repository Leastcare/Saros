#!/bin/bash
# Phase 3: read the LeRobot 0.7.1 writer/reader API signatures from source (read-only).
L=$(~/lerobot-venv/bin/python -c "import lerobot,os;print(os.path.dirname(lerobot.__file__))")
OUT=~/saros/evidence/v0.3/step1_lerobot/04_api_from_source.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
echo "######## LeRobotDataset.create / add_frame / save_episode / finalize"
grep -n -E "    def (create|add_frame|save_episode|finalize|__getitem__|__len__)\b" $L/datasets/lerobot_dataset.py $L/datasets/dataset_writer.py
for fn in create add_frame save_episode finalize; do
  f=$(grep -l -E "    def $fn\b" $L/datasets/lerobot_dataset.py $L/datasets/dataset_writer.py | head -1)
  echo "---- $fn in $f"; awk "/    def $fn\\(/{p=1} p{print NR\": \"\$0; n++} n>45{exit}" "$f"
done
echo "######## validate_frame"
sed -n '235,260p' $L/datasets/feature_utils.py
echo "######## DEFAULT_FEATURES"
sed -n '105,125p' $L/utils/constants.py
echo "######## timestamps sync check"
grep -rn -E "def (check_timestamps_sync|_check_timestamps|check_delta)" $L/datasets/ | head
} > "$OUT" 2>&1
cat "$OUT"
