#!/bin/bash
# Flush guest, stop VM, preserve the ed25519 working disk (contains the connection-time sshd.core) read-only.
set -u
D=~/qnxvm_ed25519_preserved
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 80; }
bash ~/logs/work_run1.sh work_cmds4.txt work_batch4_sync.log | tail -3
P=$(cat ~/logs/qemu_work.pid 2>/dev/null); echo "qemu pid: $P"
[ -n "$P" ] && kill -TERM "$P"
for i in $(seq 1 30); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
kill -0 "$P" 2>/dev/null && { echo "ABORT: qemu still running"; exit 81; }
echo "qemu stopped"
mkdir "$D"
cp -p ~/qnxvm_ed25519/output/disk-qemu ~/qnxvm_ed25519/output/disk-qemu.vmdk "$D/"
chmod 444 "$D"/*
( cd "$D" && sha256sum disk-qemu disk-qemu.vmdk | tee SHA256SUMS )
echo "--- pristine check ---"; ( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS )
echo "--- boot2 preserved check ---"; ( cd ~/qnxvm_boot2_preserved && sha256sum -c SHA256SUMS )
ss -ltn | grep 2222 || echo "2222 free"
