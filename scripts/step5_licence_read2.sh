#!/bin/bash
# Step 5b (cont.): read the robotstudio_so101 section of the root LICENSE, the README and CHANGELOG. Read-only.
S=~/saros-staging/mujoco_menagerie
OUT=~/saros/evidence/v0.1/step5_model/04_licence_sections.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
cd "$S"
{
  echo "# commit $(git rev-parse HEAD)"
  echo "########## root LICENSE: section headers ##########"
  git show HEAD:LICENSE > /tmp/menagerie_root_LICENSE
  grep -n "License for contents in the directory" /tmp/menagerie_root_LICENSE
  echo; echo "########## root LICENSE: section for robotstudio_so101 ##########"
  awk '/License for contents in the directory/{p = ($0 ~ /robotstudio_so101/)} p' /tmp/menagerie_root_LICENSE | head -40
  echo; echo "########## robotstudio_so101/README.md ##########"
  cat robotstudio_so101/README.md
  echo; echo "########## robotstudio_so101/CHANGELOG.md ##########"
  cat robotstudio_so101/CHANGELOG.md
  echo; echo "########## licence/copyright mentions inside the MJCF ##########"
  grep -n -i -E "licen|copyright|author|source|url" robotstudio_so101/so101.xml robotstudio_so101/scene.xml | head -20 || true
  echo; echo "########## robotstudio_so101/LICENSE vs official Apache-2.0 (~/saros/LICENSE) ##########"
  diff <(tr -s ' \n' < robotstudio_so101/LICENSE) <(tr -s ' \n' < ~/saros/LICENSE) > /dev/null && echo "identical to official Apache-2.0 text (whitespace-normalised)" || { echo "DIFFERS:"; diff <(tr -s ' \n' < robotstudio_so101/LICENSE) <(tr -s ' \n' < ~/saros/LICENSE) | head -20; }
  sha256sum robotstudio_so101/LICENSE
} 2>&1 | tee "$OUT"
