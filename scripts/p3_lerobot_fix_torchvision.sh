#!/bin/bash
# Phase 3: install 1 (01_install.log) left torchvision 0.29.2 from PyPI, which does not match torch 2.15.0+cpu
# ("RuntimeError: operator torchvision::nms does not exist" on import). Reinstall torchvision from the PyTorch CPU index.
set -u
E=~/saros/evidence/v0.3/step1_lerobot
V=~/lerobot-venv
OUT=$E/05_fix_torchvision.log
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
  date -Is
  echo "before: $("$V/bin/pip" list --format=freeze 2>/dev/null | grep -E '^(torch|torchvision|torchcodec)==' | tr '\n' ' ')"
  "$V/bin/pip" install --force-reinstall --no-deps torchvision --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -2
  echo "after: $("$V/bin/pip" list --format=freeze 2>/dev/null | grep -E '^(torch|torchvision|torchcodec)==' | tr '\n' ' ')"
  "$V/bin/python" -c "import torch, torchvision; from lerobot.datasets.lerobot_dataset import LeRobotDataset; print('import OK: torch', torch.__version__, 'torchvision', torchvision.__version__)"
  "$V/bin/pip" install pytest 2>&1 | tail -1
  "$V/bin/pip" list --format=freeze 2>/dev/null > "$E/06_pip_freeze_after_fix.txt"
} > "$OUT" 2>&1
cat "$OUT"
