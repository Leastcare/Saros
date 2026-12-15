#!/bin/bash
# Phase 3: read the LeRobot 0.7.1 dataset format from its installed source (read-only). Output -> evidence/v0.3/step1_lerobot/
L=$(~/lerobot-venv/bin/python -c "import lerobot,os;print(os.path.dirname(lerobot.__file__))")
OUT=~/saros/evidence/v0.3/step1_lerobot/03_format_from_source.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
echo "# lerobot package: $L"
ls $L/datasets
echo "######## constants / paths"
grep -rn -E "^(CODEBASE_VERSION|INFO_PATH|STATS_PATH|TASKS_PATH|EPISODES_DIR|DATA_DIR|VIDEO_DIR|DEFAULT_[A-Z_]+|CHUNK|DEFAULT_FEATURES)\s*=" $L/datasets/*.py $L/utils/constants.py 2>/dev/null | head -40
echo "######## DEFAULT_FEATURES"
grep -n -A12 "^DEFAULT_FEATURES" $L/datasets/utils.py | head -20
echo "######## info.json creation (create_empty_dataset_info)"
grep -n -A40 "def create_empty_dataset_info" $L/datasets/utils.py | head -60
echo "######## load functions"
grep -n -E "def (load_info|load_stats|load_tasks|load_episodes|write_info|write_stats|write_tasks|write_episodes|get_hf_features_from_features|check_version_compatibility|validate_frame|validate_feature|hf_transform_to_torch|check_timestamps_sync|check_delta_timestamps)" $L/datasets/*.py
echo "######## load_episodes / load_tasks bodies"
grep -n -A15 "def load_episodes" $L/datasets/utils.py | head -25
grep -n -A10 "def load_tasks" $L/datasets/utils.py | head -15
echo "######## LeRobotDataset __init__ signature"
grep -n -A30 "class LeRobotDataset" $L/datasets/lerobot_dataset.py | grep -n -E "def __init__|root|repo_id|episodes|tolerance|revision|download" | head -20
grep -n -E "def check_timestamps_sync" -A30 $L/datasets/utils.py | head -40
} > "$OUT" 2>&1
cat "$OUT"
