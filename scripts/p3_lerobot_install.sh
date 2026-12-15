#!/bin/bash
# Phase 3: install LeRobot (free, Apache-2.0) into a SEPARATE validation-only venv ~/lerobot-venv.
# ~/saros-venv is not touched. CPU-only torch wheel (no CUDA download). Output: evidence/v0.3/step1_lerobot/
set -u
E=~/saros/evidence/v0.3/step1_lerobot
V=~/lerobot-venv
[ -e "$E/01_install.log" ] && { echo "ABORT: already installed log exists"; exit 1; }
mkdir -p "$E"
[ -e "$V" ] || python3 -m venv "$V"
{
  date -Is; df -h ~ | tail -1
  "$V/bin/pip" install --upgrade pip 2>&1 | tail -1
  "$V/bin/pip" install torch --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -3
  "$V/bin/pip" install 'lerobot[dataset]==0.7.1' 2>&1 | tail -5
  echo "exit code: $?"
  "$V/bin/python" -c "import lerobot, torch; print('lerobot', lerobot.__version__, 'torch', torch.__version__)"
  "$V/bin/pip" list --format=freeze 2>/dev/null > "$E/02_pip_freeze.txt"
  date -Is; df -h ~ | tail -1
} > "$E/01_install.log" 2>&1
cat "$E/01_install.log"
