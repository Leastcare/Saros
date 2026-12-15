#!/bin/bash
# Phase 4: wait for the persistent VM (tag $1), upload the stripped saros-load (SHA-256 checked), re-verify the deployed
# v0.2 controller/recorder hashes, sync, and record pidin CPU-time output formats. Output: evidence/v0.4/qnx_prepare/
set -u
T=${1:?vm tag}
cd ~/saros
E=evidence/v0.4/qnx_prepare
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
timeout 600 bash -c "until grep -q 'Startup complete' runs/console_$T.log 2>/dev/null; do sleep 5; done" || { echo "BOOT TIMEOUT"; exit 1; }
S=runs/serial_$T.sock
ntox86_64-strip -o qnx/build/upload/saros-load qnx/build/qnx/saros-load
( cd qnx/build && sha256sum qnx/saros-load upload/saros-load upload/saros-ctrl-v02 upload/saros-rec ) | tee "$E/host_sha256.txt"
python3 tools/qnx_serial.py put --sock $S --log "$E/put_load.log" qnx/build/upload/saros-load /data/home/root/saros/saros-load | tail -1
cat > /tmp/p4prep.txt <<'EOF'
openssl dgst -sha256 /data/home/root/saros/saros-ctrl-v02 /data/home/root/saros/saros-rec /data/home/root/saros/saros-load
sync; sync
uname -a; pidin info | head -12
( ( /data/home/root/saros/saros-load -w 1 -d 50 -t 4 > /data/home/root/saros/load_probe.out 2>&1 ) & ); sleep 2; pidin times | head -3; pidin times | grep -E "saros-load|pid"
@20 sleep 3; cat /data/home/root/saros/load_probe.out
pidin -h 2>&1 | head -30
EOF
python3 tools/qnx_serial.py run --sock $S --log "$E/guest_probe.log" < /tmp/p4prep.txt | grep -v '^###'
