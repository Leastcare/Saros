#!/bin/bash
# Step 5a: install MuJoCo + NumPy into the EXISTING venv ~/saros-venv only. Record versions and licence metadata.
set -euo pipefail
V=~/saros-venv
[ -x "$V/bin/python" ] || { echo "ABORT: venv missing"; exit 1; }
E=~/saros/evidence/v0.1/step5_model
mkdir -p "$E"
OUT=$E/01_install.log
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
  echo "# $(date -Is) pip install into $V"
  "$V/bin/pip" install --disable-pip-version-check "mujoco>=3.1.3" numpy 2>&1 | tail -5
  echo "exit code: ${PIPESTATUS[0]}"
  echo "# versions"
  "$V/bin/python" -c "import mujoco, numpy; print('mujoco', mujoco.__version__); print('numpy', numpy.__version__)"
  echo "# licence metadata (pip show)"
  "$V/bin/pip" show mujoco numpy | grep -E '^(Name|Version|License|Home-page|Requires)'
  echo "# licence files shipped in the wheels"
  for p in mujoco numpy; do
    d=$("$V/bin/python" -c "import importlib.metadata as m; print(m.distribution('$p')._path)")
    ls "$d" | grep -i -E 'licen|notice|copying' | sed "s|^|$p dist-info: |"
    find "$d" -maxdepth 2 -iname '*licen*' -print0 | xargs -0 -I{} sh -c 'echo "--- {} (first 3 lines)"; head -3 "{}"'
  done
  echo "# venv size: $(du -sh $V | cut -f1)"
} 2>&1 | tee "$OUT"
"$V/bin/pip" freeze --all > ~/saros/host/requirements.txt
echo "requirements.txt:"; cat ~/saros/host/requirements.txt
