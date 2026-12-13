#!/bin/bash
# Create the host venv with ONLY the step-4 test tools (pytest, hypothesis). No MuJoCo (that is step 5).
set -euo pipefail
V=~/saros-venv
[ -e "$V" ] && { echo "ABORT: $V exists"; exit 1; }
python3 -m venv "$V"
"$V/bin/pip" install --disable-pip-version-check -q pytest hypothesis
"$V/bin/pip" freeze --all | tee ~/saros/host/requirements-test.txt
echo "venv: $V  ($(du -sh $V | cut -f1))"
