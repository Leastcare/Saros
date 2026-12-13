#!/bin/bash
# Create the v0.1 working VM copy ~/qnxvm_v01 from ~/qnxvm_pristine (read-only use of pristine). Refuses to overwrite.
set -euo pipefail
D=~/qnxvm_v01
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 1; }
( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS )
mkdir -p "$D/output"
cp -p ~/qnxvm_pristine/ifs.bin ~/qnxvm_pristine/disk-qemu ~/qnxvm_pristine/disk-qemu.vmdk "$D/output/"
( cd "$D/output" && sha256sum -c ~/qnxvm_pristine/SHA256SUMS )
echo "created $D from pristine"
