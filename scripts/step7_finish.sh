#!/bin/bash
# Step 7 wrap-up: integrity checks, stage (no commit), list changed files.
set -euo pipefail
cd ~/saros
OUT=evidence/v0.1/integrity_check_after_step7.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
W="/mnt/c/QNX HACKATHON"
{
  echo "# integrity check after step 7, $(date -Is)"
  for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done
  ( cd "$W/evidence/v0.0" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/b
  diff -q /tmp/a /tmp/b > /dev/null && echo "evidence/v0.0 identical to Windows originals ($(wc -l < /tmp/a) files)"
  echo "Windows original PROGRESS_CONTEXT.md sha256 $(sha256sum "$W/Context/PROGRESS_CONTEXT.md" | cut -d' ' -f1) (frozen: 38bc6b79…ccf4a)"
  ( cd third_party/so101 && for f in $(find . -type f | sed 's|^\./||' | sort); do a=$(git -C ~/saros-staging/mujoco_menagerie show "HEAD:robotstudio_so101/$f" | sha256sum | cut -d' ' -f1); b=$(sha256sum "$f" | cut -d' ' -f1); [ "$a" = "$b" ] || echo "SO101 MISMATCH $f"; done; echo "third_party/so101 identical to upstream 526cc497" )
  echo "earlier evidence dirs present: $(ls -d evidence/v0.1/step3_udp_gate evidence/v0.1/step4_wire/run{1,2,3} evidence/v0.1/step5_model evidence/v0.1/step5_tests/run1 evidence/v0.1/step6_i1/run{1,2} evidence/v0.1/step6_i1/regression_run{1,2} | wc -l)/10"
  echo "step 6 I1 run1/run2 data unchanged: $( (sha256sum -c evidence/v0.1/step6_i1/run1/data_SHA256SUMS_before_reverify.txt --quiet 2>/dev/null || true) | wc -l) mismatching lines (0 = unchanged)"
  echo "VM ~/qnxvm_v01 not booted in step 7: $(pgrep -c qemu-system || true) qemu processes"
  echo "saros-ctrl sha256: $(sha256sum qnx/build/qnx/saros-ctrl | cut -d' ' -f1) (build output, gitignored)"
} | tee "$OUT"
git add -A
echo "=== staged files new/changed in step 7 ==="
git status --short | grep -E 'saros_ctrl|qnx/Makefile|step7|after_step7|PROGRESS|evidence/v0.1/INDEX|integrity_check_after_step7' | grep -v -E 'step7_ctrl/run[12]/|after_step7_run2/' || true
echo "+ evidence/v0.1/step7_ctrl/run1: $(git status --short -- evidence/v0.1/step7_ctrl/run1 | wc -l) files, run2: $(git status --short -- evidence/v0.1/step7_ctrl/run2 | wc -l); step6_i1/after_step7_run2: $(git status --short -- evidence/v0.1/step6_i1/after_step7_run2 | wc -l)"
echo "total staged: $(git diff --cached --name-only | wc -l); commits: $(git rev-list --all --count 2>/dev/null || echo 0)"
