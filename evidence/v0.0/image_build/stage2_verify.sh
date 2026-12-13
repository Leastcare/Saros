#!/bin/bash
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
cd ~/qnxvm || exit 1
echo "=== ls -la ~/qnxvm ==="; ls -la
echo "=== ls -la output ==="; ls -la output
echo "=== file types ==="; file output/ifs.bin output/disk-qemu.vmdk 2>&1
echo "=== qemu-img info ==="; qemu-img info output/disk-qemu.vmdk 2>&1
echo "=== sha256 ==="; sha256sum output/ifs.bin output/disk-qemu.vmdk
echo "=== qemu_options (generated) ==="; cat output/build/qemu_options
echo "=== mkqnximage --options ==="; mkqnximage --options 2>&1
echo "=== local/ ==="; ls -la local local/snippets 2>&1
echo "=== SDP version ==="; cat ~/qnx800/.packages/metadata/com.qnx.qnx800.host.mkqnximage 2>/dev/null | head -20
ls ~/qnx800/.packages/metadata 2>/dev/null | head -30
echo "=== qcc version ==="; qcc -V gcc_ntox86_64 --version 2>&1 | head -3
echo "=== disk use ==="; du -sh ~/qnxvm ~/qnx800 2>&1
echo "=== build log head ==="; head -40 ~/logs/mkqnximage_build.log
