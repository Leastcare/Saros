#!/bin/bash
# Phase 2: boot the v0.1 working VM copy (~/qnxvm_v01; pristine untouched), upload stripped saros-ctrl (v0.2 build)
# and saros-rec with SHA-256 verification. Usage: scripts/p2_vm_up.sh <vm-tag>
# Output: evidence/v0.2/step3_deploy/<vm-tag>/
set -u
T=${1:?vm tag}
cd ~/saros
E=evidence/v0.2/step3_deploy/$T
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
mkdir -p qnx/build/upload
ntox86_64-strip -o qnx/build/upload/saros-ctrl-v02 qnx/build/qnx/saros-ctrl
ntox86_64-strip -o qnx/build/upload/saros-rec qnx/build/qnx/saros-rec
( cd qnx/build && sha256sum qnx/saros-ctrl qnx/saros-rec upload/saros-ctrl-v02 upload/saros-rec ) | tee "$E/host_sha256.txt"
nohup bash scripts/vm_boot.sh ~/qnxvm_v01 "$T" > "runs/vm_boot_$T.out" 2>&1 &
timeout 600 bash -c "until grep -q 'Startup complete' runs/console_$T.log 2>/dev/null; do sleep 5; done" || { echo "BOOT TIMEOUT"; exit 1; }
echo "booted $(date -Is)"
S=runs/serial_$T.sock
printf 'mkdir -p /data/home/root/saros\n' | python3 tools/qnx_serial.py run --sock $S --log "$E/mkdir.log" > /dev/null
python3 tools/qnx_serial.py put --sock $S --log "$E/put_ctrl.log" qnx/build/upload/saros-ctrl-v02 /data/home/root/saros/saros-ctrl-v02 || exit 1
python3 tools/qnx_serial.py put --sock $S --log "$E/put_rec.log" qnx/build/upload/saros-rec /data/home/root/saros/saros-rec || exit 1
printf 'ls -l /data/home/root/saros\n/data/home/root/saros/saros-rec -h; echo "usage exit=$?"\n/data/home/root/saros/saros-ctrl-v02 -R nolead; echo "usage exit=$?"\nls /dev/shmem\n' | python3 tools/qnx_serial.py run --sock $S --log "$E/guest_check.log" | grep -v '^###'
