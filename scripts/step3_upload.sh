#!/bin/bash
# Upload stripped copies of the probes over the serial console and verify SHA-256 in the guest.
set -euo pipefail
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
cd ~/saros
R=runs; S=$R/serial_v01a.sock
mkdir -p qnx/build/upload
for p in api_probe udp_probe; do
  ntox86_64-strip -o qnx/build/upload/$p qnx/build/$p
  echo "$p: unstripped $(stat -c %s qnx/build/$p) B sha256 $(sha256sum qnx/build/$p | cut -c1-16)…, upload (stripped) $(stat -c %s qnx/build/upload/$p) B sha256 $(sha256sum qnx/build/upload/$p | cut -d' ' -f1)"
done
printf 'mkdir -p /data/home/root/saros; ls -ld /data/home/root/saros\nuname -a\n' | python3 tools/qnx_serial.py run --sock $S --log $R/guest_setup_v01a.log
for p in api_probe udp_probe; do
  python3 tools/qnx_serial.py put --sock $S --log $R/put_${p}_v01a.log qnx/build/upload/$p /data/home/root/saros/$p
done
