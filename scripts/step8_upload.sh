#!/bin/bash
# Step 8: upload the stripped saros-ctrl over the serial console; guest SHA-256 must match the host (A6).
set -euo pipefail
cd ~/saros
E=evidence/v0.1/step8_integration/01_deploy
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
S=runs/serial_v01b.sock
tail -3 runs/console_v01b.log | tee "$E/boot_console_tail.txt"
printf 'uname -a\nls -l /usr/lib/ldqnx-64.so.2 /proc/boot/ldqnx-64.so.2 /proc/boot/libm.so.3 /proc/boot/libsocket.so.4 /proc/boot/libc.so.6 /proc/boot/libgcc_s.so.1\nls -l /data/home/root/saros\n' \
  | python3 tools/qnx_serial.py run --sock $S --log "$E/guest_preflight.log"
echo "host sha256 (upload copy): $(sha256sum qnx/build/upload/saros-ctrl | cut -d' ' -f1)" | tee "$E/host_sha256.txt"
python3 tools/qnx_serial.py put --sock $S --log "$E/put_saros-ctrl.log" qnx/build/upload/saros-ctrl /data/home/root/saros/saros-ctrl
printf '/data/home/root/saros/saros-ctrl -h; echo "usage exit=$?"\n' | python3 tools/qnx_serial.py run --sock $S --log "$E/guest_usage_check.log"
