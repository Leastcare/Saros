#!/bin/bash
# Stage 6 prep: fresh working copy from pristine for the ed25519-only workaround. Never touches pristine.
set -u
if [ -e ~/qnxvm_ed25519 ]; then echo "ABORT: ~/qnxvm_ed25519 exists"; exit 60; fi
if pgrep -f qemu-system-x86_64 > /dev/null; then echo "ABORT: qemu running"; exit 61; fi
( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS ) || { echo "ABORT: pristine hash mismatch"; exit 62; }
mkdir -p ~/qnxvm_ed25519/output
cp -p ~/qnxvm_pristine/ifs.bin ~/qnxvm_pristine/disk-qemu ~/qnxvm_pristine/disk-qemu.vmdk ~/qnxvm_ed25519/output/
( cd ~/qnxvm_ed25519/output && sha256sum -c ~/qnxvm_pristine/SHA256SUMS )
echo "--- preserved dirs still present ---"
ls -d ~/qnxvm ~/qnxvm_pristine ~/qnxvm_boot2_preserved ~/qnxvm_test
ls -la ~/qnxvm_boot2_preserved
echo "--- port 2222 / hello binary ---"
ss -ltn | grep 2222 || echo "2222 free"
sha256sum ~/qnx-test/hello
