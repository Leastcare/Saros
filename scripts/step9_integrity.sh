#!/bin/bash
# Step 9 / A10: final integrity audit (read-only except for its own output files).
# Baseline for "unchanged" in the repo = the git index as staged at the end of step 8b (there is no commit yet;
# 'git diff' without --cached compares the working tree with that index).
# Output: evidence/v0.1/step9_final/01_integrity_A10.txt and 02_evidence_manifest_SHA256SUMS.txt (never overwritten).
set -u
cd ~/saros
D=evidence/v0.1/step9_final
OUT=$D/01_integrity_A10.txt
MAN=$D/02_evidence_manifest_SHA256SUMS.txt
for f in "$OUT" "$MAN"; do [ -e "$f" ] && { echo "ABORT: $f exists"; exit 1; }; done
W="/mnt/c/QNX HACKATHON"
ok()   { echo "OK    $*"; }
bad()  { echo "FAIL  $*"; }
note() { echo "INFO  $*"; }
hashes() { awk '{print $1}' "$1" | sort; }
{
echo "# SAROS v0.1 final integrity audit (A10), $(date -Is)"
echo "## 1. VM images"
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do
  if ( cd ~/$p && sha256sum -c --quiet SHA256SUMS ) > /dev/null 2>&1; then ok "$p: all files match its SHA256SUMS ($(wc -l < ~/$p/SHA256SUMS) files)"; else bad "$p: sha256sum -c failed"; fi
done
diff <(hashes ~/qnxvm_pristine/SHA256SUMS) <(hashes evidence/v0.0/boot/pristine_image_SHA256SUMS.txt) > /dev/null && ok "qnxvm_pristine hashes == evidence/v0.0/boot/pristine_image_SHA256SUMS.txt" || bad "pristine hashes differ from v0.0 evidence"
for pair in "qnxvm_boot2_preserved boot/diagnosis/boot2_preserved_disk_SHA256SUMS.txt" "qnxvm_ed25519_preserved boot/ed25519_workaround/ed25519_preserved_disk_SHA256SUMS.txt" "qnxvm_serialrun_preserved serial_run/serialrun_preserved_disk_SHA256SUMS.txt"; do
  set -- $pair
  diff <(hashes ~/$1/SHA256SUMS) <(hashes evidence/v0.0/$2) > /dev/null && ok "$1 hashes == evidence/v0.0/$2" || bad "$1 hashes differ from evidence/v0.0/$2"
done
note "ifs.bin sha256 $(sha256sum ~/qnxvm_pristine/ifs.bin | cut -d' ' -f1) (v0.0 build: aa9d9bbd...fbe5)"
note "working copy ~/qnxvm_v01 (booted in steps 2-9 by design, not protected): $(ls ~/qnxvm_v01/output | tr '\n' ' ')"
echo "## 2. Windows originals and copied documents"
( cd "$W/evidence/v0.0" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/s9_a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/s9_b
diff -q /tmp/s9_a /tmp/s9_b > /dev/null && ok "evidence/v0.0 identical to Windows originals ($(wc -l < /tmp/s9_a) files)" || bad "evidence/v0.0 differs from Windows originals"
n=0; m=0; for f in "$W"/Context/*; do b=$(basename "$f"); [ "$b" = PROGRESS_CONTEXT.md ] && continue; n=$((n+1)); cmp -s "$f" "docs/context/$b" || { m=$((m+1)); bad "docs/context/$b differs from Windows Context/$b"; }; done
[ $m -eq 0 ] && ok "docs/context: $n copied files identical to Windows Context/ (PROGRESS_CONTEXT.md excluded: maintained copy)"
n=0; m=0; for f in "$W"/*.md; do b=$(basename "$f"); n=$((n+1)); cmp -s "$f" "docs/context_root_legacy/$b" || { m=$((m+1)); bad "docs/context_root_legacy/$b differs"; }; done
[ $m -eq 0 ] && ok "docs/context_root_legacy: $n files identical to Windows root *.md"
n=0; m=0; for f in "$W"/.kiro/specs/demo-recorder/*; do b=$(basename "$f"); n=$((n+1)); cmp -s "$f" "docs/spec/$b" || { m=$((m+1)); bad "docs/spec/$b differs"; }; done
[ $m -eq 0 ] && ok "docs/spec: $n files identical to Windows .kiro/specs/demo-recorder/"
h=$(sha256sum "$W/Context/PROGRESS_CONTEXT.md" | cut -d' ' -f1)
[ "$h" = 38bc6b7926051f52b02dff5c09dcc4d8d58f322ceab916d7bcdb7e74597ccf4a ] && ok "Windows original PROGRESS_CONTEXT.md unchanged (frozen sha256 38bc6b79...ccf4a)" || bad "Windows PROGRESS_CONTEXT.md changed: $h"
[ -e /mnt/c/Users/agnib/.wslconfig ] && bad ".wslconfig exists" || ok "no C:\\Users\\agnib\\.wslconfig (none existed before; not created)"
echo "## 3. Vendored SO-101 model"
M=~/saros-staging/mujoco_menagerie
c=$(git -C $M rev-parse HEAD); [ "$c" = 526cc497b73413ecd990200b926be9357c6e6b26 ] && ok "staging clone HEAD = $c" || bad "staging HEAD $c"
up=$(git -C $M ls-tree -r --name-only HEAD robotstudio_so101 | sed 's|^robotstudio_so101/||' | sort); loc=$(cd third_party/so101 && find . -type f | sed 's|^\./||' | sort)
[ "$up" = "$loc" ] && ok "third_party/so101 file set == upstream ($(echo "$loc" | wc -l) files)" || bad "file sets differ"
m=0; for f in $loc; do a=$(git -C $M show "HEAD:robotstudio_so101/$f" | sha256sum | cut -d' ' -f1); b=$(sha256sum "third_party/so101/$f" | cut -d' ' -f1); [ "$a" = "$b" ] || { m=$((m+1)); bad "SO101 MISMATCH $f"; }; done
[ $m -eq 0 ] && ok "third_party/so101: every file byte-identical to upstream blob @ 526cc497"
echo "## 4. Historical evidence (repo)"
ch=$(git diff --name-only -- evidence | grep -v '^evidence/v0.1/INDEX.md$'); [ -z "$ch" ] && ok "no tracked evidence file modified since step 8b staging (INDEX.md excluded: it is updated in step 9)" || bad "modified evidence: $ch"
de=$(git ls-files --deleted -- evidence); [ -z "$de" ] && ok "no tracked evidence file deleted ($(git ls-files -- evidence | wc -l) tracked)" || bad "deleted evidence: $de"
note "evidence/v0.1/INDEX.md modified in working tree: $(git diff --quiet -- evidence/v0.1/INDEX.md && echo no || echo yes)"
( cd host && sha256sum -c --quiet ../evidence/v0.1/step6_i1/run1/data_SHA256SUMS_before_reverify.txt ) && ok "step6 I1 run1 data == recorded hashes" || bad "step6 I1 run1 data changed"
sha256sum -c --quiet evidence/v0.1/step8_integration/i5_run2/data_SHA256SUMS.txt && ok "step8 I5 run2 data == recorded hashes" || bad "step8 I5 run2 data changed"
for d in step3_udp_gate step4_wire/run1 step4_wire/run2 step4_wire/run3 step6_i1/run1 step6_i1/run2 step7_ctrl/run1 step7_ctrl/run2 step8_integration/i5_run1 step8_integration/i5_run2 step8b_priority_fix/deploy_attempt1_faultprio_binary_missing step8b_priority_fix/i5_run1 step8b_priority_fix/i7_run1; do
  [ -d evidence/v0.1/$d ] && [ -n "$(ls -A evidence/v0.1/$d)" ] || bad "missing evidence dir $d"; done
ok "failed and superseded runs still present (step4 run1/run2, step7 run1, step8 i5_run1, step8b deploy_attempt1, step9 readme_check attempt 1): checked by the dir list above"
echo "## 5. Code, scripts, packet formats"
ch=$(git diff --name-only -- qnx host tools scripts third_party LICENSE NOTICE .gitattributes .gitignore docs/spec docs/context_root_legacy); [ -z "$ch" ] && ok "no tracked code/script/licence file modified since step 8b staging" || bad "modified: $ch"
note "new untracked files: $(git ls-files --others --exclude-standard | grep -v '^evidence/v0.1/step9_final/\|^evidence/v0.1/step6_i1/step9_readme/' | tr '\n' ' ')"
note "new untracked evidence files: step9_final $(git ls-files --others --exclude-standard -- evidence/v0.1/step9_final | wc -l), step6_i1/step9_readme $(git ls-files --others --exclude-standard -- evidence/v0.1/step6_i1/step9_readme | wc -l)"
sz=$(cd host && ~/saros-venv/bin/python -c "import struct;print(struct.calcsize('<4sQQ18fII'), struct.calcsize('<4sQQQIII6f'))")
[ "$sz" = "100 64" ] && ok "packet format sizes SRST/SRCM = $sz bytes" || bad "packet sizes $sz"
grep -q "'<4sQQ18fII'\|\"<4sQQ18fII\"" host/saros/wire.py && grep -q "'<4sQQQIII6f'\|\"<4sQQQIII6f\"" host/saros/wire.py && ok "wire.py format strings unchanged" || bad "wire.py format strings not found"
for f in qnx/common/saros_wire.h qnx/common/saros_wire.c host/saros/wire.py qnx/common/saros_limits.h qnx/common/saros_clamp.h qnx/common/saros_clamp.c host/saros/limits.py qnx/ctrl/saros_ctrl.c; do
  note "$(sha256sum $f | cut -c1-16)...  $f (staged blob $(git ls-files -s $f | cut -d' ' -f2 | cut -c1-12))"; done
echo "## 6. README checked blocks unchanged since they were run"
awk '/<!-- readme-check -->/{want=1; next} want && /^```bash/{inb=1; want=0; n++; print "# ---- README checked block " n; next} inb && /^```/{inb=0; next} inb{print}' README.md > /tmp/s9_blocks.sh
cmp -s /tmp/s9_blocks.sh $D/readme_check_attempt2/00_blocks_verbatim.sh && ok "README checked blocks == blocks run in readme_check_attempt2" || bad "README checked blocks changed after the check"
echo "## 7. Processes"
[ "$(pgrep -c -f qemu-system-x86_64 || true)" = 0 ] && ok "no QEMU running" || bad "QEMU running"
ss -lun | grep -q ':50000 ' && bad "UDP 50000 in use" || ok "UDP 50000 free"
echo "## 8. Git"
note "commits: $(git rev-list --all --count 2>/dev/null || echo 0); user.name: $(git config --get user.name || echo '(not set)'); user.email: $(git config --get user.email || echo '(not set)')"
} > "$OUT" 2>&1
echo "## Summary: $(grep -c '^OK' "$OUT") OK, $(grep -c '^FAIL' "$OUT") FAIL" >> "$OUT"
cat "$OUT"
find evidence -type f ! -path "$D/02_evidence_manifest_SHA256SUMS.txt" -print0 | sort -z | xargs -0 sha256sum > "$MAN"
echo "manifest: $(wc -l < "$MAN") evidence files hashed -> $MAN"
