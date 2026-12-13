#!/bin/bash
# Step 9 wrap-up: confirm only the intended tracked files changed, check line endings of new files, stage (NO commit).
set -u
cd ~/saros
echo "tracked files modified since step 8b staging:"; git diff --name-only
echo "CRLF check (new/changed text files):"
for f in README.md evidence/v0.1/INDEX.md docs/context/PROGRESS_CONTEXT.md evidence/v0.1/step9_final/RESULT.md evidence/v0.1/step9_final/readme_check/NOTE.md scripts/step9_*.sh; do
  grep -q $'\r' "$f" && echo "  CRLF: $f" || echo "  LF ok: $f"; done
awk '/<!-- readme-check -->/{want=1; next} want && /^```bash/{inb=1; want=0; n++; print "# ---- README checked block " n; next} inb && /^```/{inb=0; next} inb{print}' README.md | cmp -s - evidence/v0.1/step9_final/readme_check_attempt2/00_blocks_verbatim.sh && echo "README checked blocks unchanged since the check" || echo "WARNING: README checked blocks changed"
echo "Windows PROGRESS_CONTEXT.md sha256: $(sha256sum '/mnt/c/QNX HACKATHON/Context/PROGRESS_CONTEXT.md' | cut -d' ' -f1)"
git add -A
git status --short | grep -v '^A  evidence/v0.1/step9_final/\|^A  evidence/v0.1/step6_i1/step9_readme/' | grep -E 'README|INDEX|PROGRESS|step9' || true
echo "staged step9_final: $(git diff --cached --name-only -- evidence/v0.1/step9_final | wc -l) files; step6_i1/step9_readme: $(git diff --cached --name-only -- evidence/v0.1/step6_i1/step9_readme | wc -l) files"
echo "total staged: $(git diff --cached --name-only | wc -l); commits: $(git rev-list --all --count 2>/dev/null || echo 0); git user.name: $(git config --get user.name || echo '(not set, unchanged)')"
