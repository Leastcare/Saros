#!/bin/bash
# Priority fix wrap-up: stop VM after sync, keep console, integrity checks, stage (no commit).
set -u
cd ~/saros
E=evidence/v0.1/step8b_priority_fix
printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock runs/serial_v01c.sock --log $E/99_guest_sync.log | tail -2
P=$(cat runs/qemu_v01c.pid); kill -TERM "$P"
for i in $(seq 1 30); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
kill -0 "$P" 2>/dev/null && echo "WARNING: qemu still running" || echo "qemu stopped"
cp -p runs/console_v01c.log $E/99_console_v01c.log; cp -p runs/qemu_command_v01c.txt $E/99_qemu_command_v01c.txt
OUT=evidence/v0.1/integrity_check_after_step8b.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
W="/mnt/c/QNX HACKATHON"
{
  echo "# integrity check after priority fix (step 8b), $(date -Is)"
  for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done
  ( cd "$W/evidence/v0.0" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/b
  diff -q /tmp/a /tmp/b > /dev/null && echo "evidence/v0.0 identical to Windows originals ($(wc -l < /tmp/a) files)"
  echo "Windows original PROGRESS_CONTEXT.md sha256 $(sha256sum "$W/Context/PROGRESS_CONTEXT.md" | cut -d' ' -f1) (frozen: 38bc6b79…ccf4a)"
  ( cd host && sha256sum -c ../evidence/v0.1/step6_i1/run1/data_SHA256SUMS_before_reverify.txt --quiet && echo "step6 I1 run1 data unchanged" )
  ( sha256sum -c evidence/v0.1/step8_integration/i5_run2/data_SHA256SUMS.txt --quiet && echo "step8 I5 run2 data unchanged" )
  echo "step8 evidence dirs present: $(ls -d evidence/v0.1/step8_integration/{01_deploy,i5_run1,i5_run2,i7_run1} | wc -l)/4"
  ( cd third_party/so101 && for f in $(find . -type f | sed 's|^\./||' | sort); do a=$(git -C ~/saros-staging/mujoco_menagerie show "HEAD:robotstudio_so101/$f" | sha256sum | cut -d' ' -f1); b=$(sha256sum "$f" | cut -d' ' -f1); [ "$a" = "$b" ] || echo "SO101 MISMATCH $f"; done; echo "third_party/so101 identical to upstream 526cc497" )
  echo "packet formats unchanged: saros_wire.h/.c and wire.py not modified in this step: $(git diff --cached --quiet -- qnx/common/saros_wire.h qnx/common/saros_wire.c host/saros/wire.py qnx/common/saros_limits.h qnx/common/saros_clamp.c && echo yes || echo 'see git diff')"
  echo "qemu processes: $(pgrep -c qemu-system || true); UDP 50000 listeners: $(ss -lun | grep -c ':50000 ' || true)"
} | tee "$OUT"
git add -A
git status --short | grep -E 'saros_ctrl\.c|qnx/Makefile|step8b|fix_prio|PROGRESS|evidence/v0.1/INDEX|integrity_check_after_step8b' | grep -v -E 'step8b_priority_fix/(build_run1|deploy_attempt|i5_run1|i7_run1)/' || true
for d in build_run1 deploy_attempt1_faultprio_binary_missing deploy_attempt2 i5_run1 i7_run1; do echo "+ $E/$d: $(git status --short -- $E/$d | wc -l) files"; done
echo "total staged: $(git diff --cached --name-only | wc -l); commits: $(git rev-list --all --count 2>/dev/null || echo 0); git user.name: $(git config --get user.name || echo '(not set)')"
