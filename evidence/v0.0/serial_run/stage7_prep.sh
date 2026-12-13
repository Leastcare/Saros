#!/bin/bash
# Stage 7 prep: fresh working copy from pristine for the serial-console Hello World test. Never touches pristine.
set -u
D=~/qnxvm_serialrun
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 90; }
pgrep -f qemu-system-x86_64 > /dev/null && { echo "ABORT: qemu running"; exit 91; }
( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS ) || { echo "ABORT: pristine mismatch"; exit 92; }
mkdir -p "$D/output"
cp -p ~/qnxvm_pristine/ifs.bin ~/qnxvm_pristine/disk-qemu ~/qnxvm_pristine/disk-qemu.vmdk "$D/output/"
( cd "$D/output" && sha256sum -c ~/qnxvm_pristine/SHA256SUMS )
echo "--- preserved copies ---"
( cd ~/qnxvm_boot2_preserved && sha256sum -c SHA256SUMS )
( cd ~/qnxvm_ed25519_preserved && sha256sum -c SHA256SUMS )
echo "--- hello binary (host) ---"
sha256sum ~/qnx-test/hello; ls -l ~/qnx-test/hello
ss -ltn | grep 2222 || echo "2222 free"
