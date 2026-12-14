#!/bin/bash
# Phase 2: wait for the persistent VM (tag $1) to boot, then re-verify the deployed binaries' SHA-256 in the guest
# against the stripped upload copies (uploaded in step3_deploy/v02a; /data persists on ~/qnxvm_v01).
set -u
T=${1:?vm tag}
cd ~/saros
E=evidence/v0.2/step3_deploy/${T}_reverify
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
timeout 600 bash -c "until grep -q 'Startup complete' runs/console_$T.log 2>/dev/null; do sleep 5; done" || { echo "BOOT TIMEOUT"; exit 1; }
echo "booted $(date -Is)"
( cd qnx/build && sha256sum upload/saros-ctrl-v02 upload/saros-rec ) | tee "$E/host_sha256.txt"
printf 'openssl dgst -sha256 /data/home/root/saros/saros-ctrl-v02 /data/home/root/saros/saros-rec\nls /dev/shmem\n' | python3 tools/qnx_serial.py run --sock runs/serial_$T.sock --log "$E/guest_sha256.log" > /dev/null
for f in saros-ctrl-v02 saros-rec; do
  h=$(grep -o "SHA2-256(/data/home/root/saros/$f)= [0-9a-f]*\|SHA256(/data/home/root/saros/$f)= [0-9a-f]*" "$E/guest_sha256.log" | awk '{print $2}' | tail -1)
  w=$(sha256sum qnx/build/upload/$f | cut -d' ' -f1)
  [ "$h" = "$w" ] && echo "MATCH $f $h" || echo "MISMATCH $f guest=$h host=$w"
done | tee "$E/result.txt"
