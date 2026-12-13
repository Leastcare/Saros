#!/bin/bash
# Read-only: qnx6 reader sanity checks on PRESERVED disks (opened 'rb' only). Hash before/after to prove no change.
R=~/logs/qnx6_read.py
for d in qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_pristine; do ( cd ~/$d && sha256sum disk-qemu ); done > /tmp/hash_before.txt
echo "=== data partition (3) info, boot2 preserved ==="
python3 $R info ~/qnxvm_boot2_preserved/disk-qemu 3
echo "=== system partition (2) info ==="
python3 $R info ~/qnxvm_boot2_preserved/disk-qemu 2 | head -4
echo "=== ls var/dumper in boot2 ==="
python3 $R ls ~/qnxvm_boot2_preserved/disk-qemu 3 var/dumper
echo "=== ls var/dumper in ed25519 ==="
python3 $R ls ~/qnxvm_ed25519_preserved/disk-qemu 3 var/dumper
echo "=== ls system bin sshd (sanity: file sizes vs earlier ls: sshd 695384) ==="
python3 $R ls ~/qnxvm_boot2_preserved/disk-qemu 2 bin 2>&1 | grep -E "sshd|^inode"
for d in qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_pristine; do ( cd ~/$d && sha256sum disk-qemu ); done > /tmp/hash_after.txt
echo "=== disks unchanged by reads? ==="; diff /tmp/hash_before.txt /tmp/hash_after.txt && echo "identical (reads did not modify images)"
