#!/bin/bash
# Step 5d: vendor robotstudio_so101 (licence verified: Apache-2.0) UNMODIFIED into third_party/so101/.
set -euo pipefail
S=~/saros-staging/mujoco_menagerie
T=~/saros/third_party/so101
E=~/saros/evidence/v0.1/step5_model/07_vendor.log
[ -e "$T/so101.xml" ] && { echo "ABORT: $T already populated"; exit 1; }
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
COMMIT=$(git -C "$S" rev-parse HEAD)
{
  echo "# $(date -Is) vendor robotstudio_so101 @ $COMMIT"
  mkdir -p "$T"
  rm -f ~/saros/third_party/.gitkeep
  cp -a "$S/robotstudio_so101/." "$T/"
  echo "# verify every vendored file == upstream git blob at $COMMIT"
  bad=0; n=0
  while IFS= read -r f; do
    n=$((n+1))
    a=$(git -C "$S" show "HEAD:robotstudio_so101/$f" | sha256sum | cut -d' ' -f1)
    b=$(sha256sum "$T/$f" | cut -d' ' -f1)
    [ "$a" = "$b" ] || { echo "MISMATCH $f"; bad=$((bad+1)); }
  done < <(cd "$T" && find . -type f | sed 's|^\./||' | sort)
  echo "files checked: $n, mismatches: $bad"
  echo "# file list with sha256"
  ( cd "$T" && find . -type f | sort | xargs sha256sum )
} 2>&1 | tee "$E"
