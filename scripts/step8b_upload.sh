#!/bin/bash
# Priority fix: upload the fixed saros-ctrl and the TEST-ONLY negative-control build; SHA-256 must match.
set -euo pipefail
cd ~/saros
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
E=evidence/v0.1/step8b_priority_fix/deploy_${1:?attempt tag}
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
# rebuild the TEST-ONLY binary if missing (step8b_build.sh's regression 'make clean' removes it)
[ -x qnx/build/qnx/saros-ctrl-faultprio ] || make -C qnx ctrl-faultprio-qnx > /dev/null
echo "expected (build_run1): saros-ctrl d1328d38...0da4, saros-ctrl-faultprio 12832e7f...2040" > /dev/null
mkdir -p "$E"
S=runs/serial_v01c.sock
tail -2 runs/console_v01c.log | tee "$E/boot_console_tail.txt"
mkdir -p qnx/build/upload
ntox86_64-strip -o qnx/build/upload/saros-ctrl-v2 qnx/build/qnx/saros-ctrl
ntox86_64-strip -o qnx/build/upload/saros-ctrl-faultprio-TESTONLY qnx/build/qnx/saros-ctrl-faultprio
( cd qnx/build && sha256sum qnx/saros-ctrl qnx/saros-ctrl-faultprio upload/saros-ctrl-v2 upload/saros-ctrl-faultprio-TESTONLY ) | tee "$E/host_sha256.txt"
python3 tools/qnx_serial.py put --sock $S --log "$E/put_saros-ctrl-v2.log" qnx/build/upload/saros-ctrl-v2 /data/home/root/saros/saros-ctrl-v2
python3 tools/qnx_serial.py put --sock $S --log "$E/put_faultprio.log" qnx/build/upload/saros-ctrl-faultprio-TESTONLY /data/home/root/saros/saros-ctrl-faultprio-TESTONLY
printf 'ls -l /data/home/root/saros\n' | python3 tools/qnx_serial.py run --sock $S --log "$E/guest_ls.log"
