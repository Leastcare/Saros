#!/bin/bash
# Step 9: run the README "Build and run" blocks marked <!-- readme-check --> exactly as written, in order, in one
# bash shell. The only substitution: run tag line 'T=demo1' -> 'T=step9_readme'. Uses the existing ~/saros-venv and
# ~/qnxvm_v01 (one-time setup blocks are not re-run). Output: evidence/v0.1/step9_final/readme_check/
# Usage: scripts/step9_readme_check.sh <attempt-tag>   (attempt 1 used no tag: evidence dir readme_check/)
set -u
cd ~/saros
E=evidence/v0.1/step9_final/readme_check_${1:?attempt tag}
T=step9_readme
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
for f in runs/$T runs/console_$T.log runs/serial_$T.sock evidence/v0.1/step6_i1/$T; do [ -e "$f" ] && { echo "ABORT: $f exists"; exit 1; }; done
pgrep -f qemu-system-x86_64 > /dev/null && { echo "ABORT: qemu already running"; exit 1; }
mkdir -p "$E"
awk '/<!-- readme-check -->/{want=1; next} want && /^```bash/{inb=1; want=0; n++; print "# ---- README checked block " n; next} inb && /^```/{inb=0; next} inb{print}' README.md > "$E/00_blocks_verbatim.sh"
sed 's/^T=demo1\b/T=step9_readme/' "$E/00_blocks_verbatim.sh" > "$E/01_blocks_run.sh"
diff "$E/00_blocks_verbatim.sh" "$E/01_blocks_run.sh" > "$E/02_substitution.diff"
echo "README sha256 at check time: $(sha256sum README.md | cut -d' ' -f1)" > "$E/03_meta.txt"
echo "blocks: $(grep -c '^# ---- README checked block' "$E/00_blocks_verbatim.sh"); started $(date -Is)" | tee -a "$E/03_meta.txt"
bash -e -x "$E/01_blocks_run.sh" > "$E/04_run.log" 2>&1
RC=$?
echo "blocks exit code: $RC; finished $(date -Is)" | tee -a "$E/03_meta.txt"
# cleanup only if the blocks stopped before 'Stop the guest'
if [ -f runs/qemu_$T.pid ] && kill -0 "$(cat runs/qemu_$T.pid)" 2>/dev/null; then
  echo "QEMU still running after blocks: stopping it (cleanup, not part of README)" | tee -a "$E/03_meta.txt"
  printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock runs/serial_$T.sock --log "$E/99_cleanup_sync.log" > /dev/null
  kill -TERM "$(cat runs/qemu_$T.pid)"
fi
for i in $(seq 1 30); do pgrep -f qemu-system-x86_64 > /dev/null || break; sleep 1; done
echo "qemu processes after check: $(pgrep -c -f qemu-system-x86_64 || true)" | tee -a "$E/03_meta.txt"
cp -p runs/console_$T.log runs/qemu_command_$T.txt runs/vm_boot_$T.out runs/mkdir_$T.log runs/put_$T.log runs/sync_$T.log "$E/" 2>/dev/null
[ -d runs/$T ] && cp -rp runs/$T "$E/run"
echo "=== key lines"
grep -E "^\+ |Overall|exit code" "$E/04_run.log" | grep -vE '^\+ (until|ss|grep|sleep)' | tail -40
grep -h -E "MATCH|RESULT" "$E/put_$T.log" 2>/dev/null
grep -A8 "saros-ctrl summary:" "$E/run/guest_console.log" 2>/dev/null | grep -v '^#'
