#!/bin/bash
# Step 8 wrap-up: cross-check v2 on the UNCHANGED I5 run2 data, stop the VM cleanly, integrity checks, stage.
set -u
cd ~/saros
E=evidence/v0.1/step8_integration
R=$E/i5_run2
sha256sum $R/sim_cmd.csv $R/sim_state.csv $R/sim_summary.json $R/guest_console.log > $R/data_SHA256SUMS.txt
echo "=== cross-check v2 (same data) ==="
( cd host && ~/saros-venv/bin/python -m saros.qnx_run_adapter --sim ../$R/sim --guest-summary ../$R/guest_console.log --out ../$R/ctrl_v2 )
echo "crosscheck v2 exit code: $?" | tee $R/crosscheck_v2_exit_code.txt
cmp -s $R/ctrl_ctrl.csv $R/ctrl_v2_ctrl.csv && echo "derived ctrl CSV identical between v1 and v2" | tee -a $R/crosscheck_v2_exit_code.txt
sha256sum -c $R/data_SHA256SUMS.txt
echo "=== stop VM (sync first) ==="
printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock runs/serial_v01b.sock --log $E/99_guest_sync.log | tail -2
P=$(cat runs/qemu_v01b.pid); kill -TERM "$P"
for i in $(seq 1 30); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
kill -0 "$P" 2>/dev/null && echo "WARNING: qemu still running" || echo "qemu stopped"
cp -p runs/console_v01b.log $E/99_console_v01b.log; cp -p runs/qemu_command_v01b.txt $E/99_qemu_command_v01b.txt
OUT=evidence/v0.1/integrity_check_after_step8.txt
W="/mnt/c/QNX HACKATHON"
{
  echo "# integrity check after step 8, $(date -Is)"
  for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done
  ( cd "$W/evidence/v0.0" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/b
  diff -q /tmp/a /tmp/b > /dev/null && echo "evidence/v0.0 identical to Windows originals ($(wc -l < /tmp/a) files)"
  echo "Windows original PROGRESS_CONTEXT.md sha256 $(sha256sum "$W/Context/PROGRESS_CONTEXT.md" | cut -d' ' -f1) (frozen: 38bc6b79…ccf4a)"
  ( cd host && sha256sum -c ../evidence/v0.1/step6_i1/run1/data_SHA256SUMS_before_reverify.txt --quiet && echo "step6 I1 run1 data unchanged (checked from host/)" )
  ( cd third_party/so101 && for f in $(find . -type f | sed 's|^\./||' | sort); do a=$(git -C ~/saros-staging/mujoco_menagerie show "HEAD:robotstudio_so101/$f" | sha256sum | cut -d' ' -f1); b=$(sha256sum "$f" | cut -d' ' -f1); [ "$a" = "$b" ] || echo "SO101 MISMATCH $f"; done; echo "third_party/so101 identical to upstream 526cc497" )
  echo "saros-ctrl build sha256 $(sha256sum qnx/build/qnx/saros-ctrl | cut -d' ' -f1) (step 7: e34267b9…bf1e8b); upload copy $(sha256sum qnx/build/upload/saros-ctrl | cut -d' ' -f1)"
  echo "qemu processes: $(pgrep -c qemu-system || true); UDP 50000 listeners: $(ss -lun | grep -c ':50000 ' || true)"
} | tee "$OUT"
git add -A
echo "=== staged files new/changed in step 8 (raw run files summarised) ==="
git status --short | grep -E 'qnx_run_adapter|verify_run|fault_server|step8_|PROGRESS|evidence/v0.1/INDEX|integrity_check_after_step8|step8_integration/[^/]+$' | grep -v -E 'step8_integration/(i5_run[12]|i7_run1|01_deploy)/' || true
for d in 01_deploy i5_run1 i5_run2 i7_run1; do echo "+ $E/$d: $(git status --short -- $E/$d | wc -l) files"; done
du -sh $E
echo "total staged: $(git diff --cached --name-only | wc -l); commits: $(git rev-list --all --count 2>/dev/null || echo 0)"
