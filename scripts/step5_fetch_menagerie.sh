#!/bin/bash
# Step 5b: fetch ONLY robotstudio_so101 from mujoco_menagerie into a staging dir OUTSIDE the repo. Read-only analysis.
set -euo pipefail
S=~/saros-staging/mujoco_menagerie
E=~/saros/evidence/v0.1/step5_model
OUT=$E/03_menagerie_fetch_and_licence.txt
[ -e "$S" ] && { echo "ABORT: $S exists"; exit 1; }
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
mkdir -p ~/saros-staging
{
  echo "# $(date -Is) shallow sparse clone"
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/google-deepmind/mujoco_menagerie.git "$S"
  cd "$S"
  git sparse-checkout set robotstudio_so101
  echo "remote: $(git remote get-url origin)"
  echo "commit: $(git rev-parse HEAD)"
  echo "commit date: $(git log -1 --format=%cI)"
  echo "commit subject: $(git log -1 --format=%s)"
  echo; echo "# files in robotstudio_so101"
  find robotstudio_so101 -type f | sort | while read f; do printf "%8d  %s\n" "$(stat -c %s "$f")" "$f"; done
  echo; echo "# total size: $(du -sh robotstudio_so101 | cut -f1)"
  echo; echo "########## robotstudio_so101/LICENSE (full text) ##########"
  cat robotstudio_so101/LICENSE 2>/dev/null || echo "(no LICENSE file in robotstudio_so101)"
  echo; echo "########## repository root LICENSE (first 12 lines) ##########"
  git show HEAD:LICENSE | head -12
  echo; echo "########## robotstudio_so101/README.md (full text) ##########"
  cat robotstudio_so101/README.md 2>/dev/null || echo "(no README)"
} 2>&1 | tee "$OUT"
