#!/bin/bash
# Flush guest, stop VM, collect step 2/3 evidence into evidence/v0.1/, integrity check. Never overwrites evidence.
set -euo pipefail
cd ~/saros
R=runs; E=evidence/v0.1
printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock $R/serial_v01a.sock --log $R/guest_sync_v01a.log | tail -2
P=$(cat $R/qemu_v01a.pid); kill -TERM "$P"
for i in $(seq 1 30); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
kill -0 "$P" 2>/dev/null && { echo "ABORT: qemu still running"; exit 1; }
echo "qemu stopped"; pkill -f "udp_echo.py" 2>/dev/null && echo "echo server stopped" || echo "echo server not running"
mkdir -p $E/step3_udp_gate
for f in console_v01a.log qemu_command_v01a.txt guest_setup_v01a.log put_api_probe_v01a.log put_udp_probe_v01a.log \
         guest_probes_v01a.log guest_probes_v01a_run2.log udp_echo_v01a_run2.csv guest_sync_v01a.log; do
  [ -e "$E/step3_udp_gate/$f" ] && { echo "SKIP exists $f"; continue; }
  cp -p "$R/$f" "$E/step3_udp_gate/$f"
done
mv $E/step3_udp_gate/guest_probes_v01a.log $E/step3_udp_gate/guest_probes_v01a_INVALID_no_echo_server.log
cp -p scripts/step3_cmds_run.txt scripts/step3_cmds_run2.txt $E/step3_udp_gate/
( cd qnx/build && sha256sum api_probe udp_probe upload/api_probe upload/udp_probe ) > $E/step3_udp_gate/probe_binaries_SHA256SUMS.txt
echo "=== integrity: pristine + preserved images ==="
{ for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done; } | tee $E/integrity_check_after_step3.txt
echo "=== v0.0 originals (workspace) vs repo copy ==="
W="/mnt/c/QNX HACKATHON/evidence/v0.0"
( cd "$W" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/a; ( cd evidence/v0.0 && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > /tmp/b
diff -q /tmp/a /tmp/b && echo "evidence/v0.0 identical to originals ($(wc -l < /tmp/a) files)" | tee -a $E/integrity_check_after_step3.txt
ls -la $E $E/step3_udp_gate
