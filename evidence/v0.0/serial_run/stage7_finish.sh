#!/bin/bash
set -u
L=$HOME/logs
D=~/qnxvm_serialrun_preserved
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 96; }
printf 'sync; sync; sleep 2; echo synced\n' > $L/run_cmds4_sync.txt
bash $L/run_run.sh run_cmds4_sync.txt run_batch4_sync.log | tail -2
P=$(cat $L/qemu_run.pid 2>/dev/null); echo "qemu pid: $P"
[ -n "$P" ] && kill -TERM "$P"
for i in $(seq 1 30); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
kill -0 "$P" 2>/dev/null && { echo "ABORT: qemu still running"; exit 97; }
echo "qemu stopped"
mkdir "$D"; cp -p ~/qnxvm_serialrun/output/disk-qemu ~/qnxvm_serialrun/output/disk-qemu.vmdk "$D/"; chmod 444 "$D"/*
( cd "$D" && sha256sum disk-qemu disk-qemu.vmdk | tee SHA256SUMS )
echo "--- all preserved copies ---"
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved; do echo "$p:"; ( cd ~/$p && sha256sum -c SHA256SUMS ); done
ss -ltn | grep 2222 || echo "2222 free"
