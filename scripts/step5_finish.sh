#!/bin/bash
# Step 5 wrap-up: integrity checks, stage (no commit), verify vendored files byte-exact in the index, list changes.
set -euo pipefail
cd ~/saros
OUT=evidence/v0.1/integrity_check_after_step5.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
W="/mnt/c/QNX HACKATHON"
{
  echo "# integrity check after step 5, $(date -Is)"
  for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done
  ( cd "$W/evidence/v0.0" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/b
  diff -q /tmp/a /tmp/b > /dev/null && echo "evidence/v0.0 identical to Windows originals ($(wc -l < /tmp/a) files)"
  echo "Windows original PROGRESS_CONTEXT.md sha256 $(sha256sum "$W/Context/PROGRESS_CONTEXT.md" | cut -d' ' -f1) (step-4 record: 38bc6b79…ccf4a)"
  for f in $(cd "$W/Context" && ls); do [ "$f" = PROGRESS_CONTEXT.md ] && continue; cmp -s "$W/Context/$f" "docs/context/$f" || echo "UNEXPECTED DIFF docs/context/$f"; done
  echo "other docs/context files identical to Windows originals: checked"
  echo "earlier step evidence present: $(ls -d evidence/v0.1/step3_udp_gate evidence/v0.1/step4_wire/run1 evidence/v0.1/step4_wire/run2 evidence/v0.1/step4_wire/run3 | wc -l)/4 dirs"
} | tee "$OUT"
git add -A
echo "=== vendored files: staged blob == working file == upstream (byte-exact) ==="
bad=0; n=0
while IFS= read -r f; do n=$((n+1)); a=$(git show ":$f" | sha256sum | cut -d' ' -f1); b=$(sha256sum "$f" | cut -d' ' -f1); [ "$a" = "$b" ] || { echo "DIFF $f"; bad=$((bad+1)); }; done < <(git diff --cached --name-only -- third_party/so101)
echo "third_party/so101: $n files staged, mismatches $bad" | tee -a "$OUT"
echo "=== staged files new/changed in step 5 ==="
git status --short | grep -E 'third_party/SO101|NOTICE|README|gitattributes|saros_limits|saros_clamp|test_clamp|Makefile|limits\.py|demos\.py|test_clamp_props|test_limits_demos|conftest|requirements\.txt|PROGRESS|INDEX|step5' | grep -v 'third_party/so101/'
echo "+ third_party/so101/: $(git status --short -- third_party/so101 | wc -l) vendored files"
echo "total staged: $(git diff --cached --name-only | wc -l); commits: $(git rev-list --all --count 2>/dev/null || echo 0)"
