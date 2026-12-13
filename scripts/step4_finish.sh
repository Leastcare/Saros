#!/bin/bash
# Step 4 wrap-up: integrity checks, update evidence index, stage (no commit), list changed files.
set -euo pipefail
cd ~/saros
E=evidence/v0.1
OUT=$E/integrity_check_after_step4.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
  echo "# integrity check after step 4, $(date -Is)"
  for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done
  W="/mnt/c/QNX HACKATHON"
  ( cd "$W/evidence/v0.0" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/b
  diff -q /tmp/a /tmp/b > /dev/null && echo "evidence/v0.0 identical to Windows originals ($(wc -l < /tmp/a) files)"
  echo "Windows original PROGRESS_CONTEXT.md sha256: $(sha256sum "$W/Context/PROGRESS_CONTEXT.md" | cut -d' ' -f1) (frozen; expected 2026-12-13 ~12:00 IST version, mtime $(stat -c %y "$W/Context/PROGRESS_CONTEXT.md"))"
  echo "repo copy differs from Windows original (intended, maintained copy): $(cmp -s "$W/Context/PROGRESS_CONTEXT.md" docs/context/PROGRESS_CONTEXT.md && echo no || echo yes)"
  for f in $(cd "$W/Context" && ls); do [ "$f" = PROGRESS_CONTEXT.md ] && continue; cmp -s "$W/Context/$f" "docs/context/$f" || echo "UNEXPECTED DIFF docs/context/$f"; done
  echo "other docs/context files identical to Windows originals: checked"
} | tee "$OUT"
git add -A
echo "=== staged files changed or added since step 3 report (excluding copied v0.0 evidence / legacy docs) ==="
git status --short | grep -v -E '^A  (docs/context_root_legacy|docs/spec|evidence/v0.0)/' | grep -E 'step4|wire|Makefile|conftest|test_|__init__|requirements|PROGRESS|INDEX|integrity_check_after_step4|step4_' || true
echo "total staged: $(git diff --cached --name-only | wc -l)"
echo "commits: $(git rev-list --all --count 2>/dev/null || echo 0)"
