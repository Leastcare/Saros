#!/bin/bash
# Stage 3 prep: pristine backup of built image + port/process checks. Never overwrites.
set -u
echo "=== existing qemu processes ==="; pgrep -a qemu || echo "none"
echo "=== port 2222 in use? ==="; ss -ltn 2>/dev/null | grep -E ':2222\b' || echo "port 2222 free"
echo "=== pristine backup ==="
if [ -e ~/qnxvm_pristine ]; then echo "ABORT: ~/qnxvm_pristine exists"; exit 20; fi
mkdir ~/qnxvm_pristine
cp -p ~/qnxvm/output/ifs.bin ~/qnxvm/output/disk-qemu ~/qnxvm/output/disk-qemu.vmdk ~/qnxvm_pristine/
( cd ~/qnxvm_pristine && sha256sum ifs.bin disk-qemu disk-qemu.vmdk | tee SHA256SUMS )
echo "=== compare to build-time hashes ==="
echo "expected ifs.bin    aa9d9bbd5f4b88d5b58cafad0bb1050e3fcc751a181598f2f58e839a2fcbfbe5"
echo "expected vmdk       1948ec4ea306a01a949f41a96ee9085047fc77269ac355bb36f4d1a7389a75d3"
ls -la ~/qnxvm_pristine
