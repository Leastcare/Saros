#!/bin/bash
# Step 8 prep: rebuild saros-ctrl (must match the step 7 hash), strip a copy for upload, pre-flight checks.
set -euo pipefail
cd ~/saros
E=evidence/v0.1/step8_integration
[ -e "$E/00_prepare.log" ] && { echo "ABORT: $E/00_prepare.log exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
{
  date -Is
  make -C qnx ctrl-qnx host-test > /dev/null
  echo "saros-ctrl (built) sha256: $(sha256sum qnx/build/qnx/saros-ctrl | cut -d' ' -f1) (step 7: e34267b91ce4cf65...bf1e8b)"
  mkdir -p qnx/build/upload
  ntox86_64-strip -o qnx/build/upload/saros-ctrl qnx/build/qnx/saros-ctrl
  echo "upload copy (stripped) sha256: $(sha256sum qnx/build/upload/saros-ctrl | cut -d' ' -f1), $(stat -c %s qnx/build/upload/saros-ctrl) bytes"
  file qnx/build/upload/saros-ctrl
  echo "pristine:"; ( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS )
  echo "qnxvm_v01 present: $(ls ~/qnxvm_v01/output | tr '\n' ' ')"
  pgrep -a qemu-system && echo "QEMU RUNNING" || echo "no qemu running"
  ss -lun | grep -E ':5000[0-9] ' && echo "UDP PORT IN USE" || echo "UDP 50000-50009 free"
  ss -ltn | grep -E ':2222 ' && echo "TCP 2222 IN USE" || echo "TCP 2222 free"
  ls runs/serial_v01b.sock runs/console_v01b.log 2>/dev/null && echo "v01b artefacts EXIST" || echo "no v01b artefacts"
} 2>&1 | tee "$E/00_prepare.log"
