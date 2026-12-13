#!/bin/bash
# Stage 5 prep: flush guest, stop VM, preserve boot-2 disk (with core), build separate test dir from pristine.
set -u
for d in ~/qnxvm_boot2_preserved ~/qnxvm_test; do
  if [ -e "$d" ]; then echo "ABORT: $d exists"; exit 50; fi
done

echo "=== flush guest filesystem via serial console ==="
if [ -S ~/logs/qnx_serial.sock ]; then
  printf 'sync; sync; sleep 2\n' > /tmp/sync_cmds.txt
  python3 ~/logs/qnx_console.py ~/logs/diag_boot2_sync.log < /tmp/sync_cmds.txt | tail -3
else
  echo "console socket already gone (VM was stopped in the previous aborted run after its sync completed)"
fi

echo "=== stop VM ==="
P=$(cat ~/logs/qemu.pid 2>/dev/null)
echo "qemu pid: $P"
if [ -n "$P" ] && grep -q qemu /proc/$P/comm 2>/dev/null; then kill -TERM $P; fi
if [ -n "$P" ]; then
  for i in $(seq 1 30); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
  kill -0 "$P" 2>/dev/null && { echo "ABORT: qemu pid $P still running"; exit 51; }
fi
echo "qemu stopped"; ps -eo pid,comm | grep -c qemu-system || true
rm -f ~/logs/qnx_serial.sock

echo "=== preserve boot-2 disk (contains /data/var/dumper/sshd.core) ==="
mkdir ~/qnxvm_boot2_preserved
cp -p ~/qnxvm/output/disk-qemu ~/qnxvm/output/disk-qemu.vmdk ~/qnxvm_boot2_preserved/
chmod 444 ~/qnxvm_boot2_preserved/*
( cd ~/qnxvm_boot2_preserved && sha256sum disk-qemu disk-qemu.vmdk | tee SHA256SUMS )

echo "=== pristine untouched? ==="
( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS )

echo "=== build test dir from pristine ==="
mkdir -p ~/qnxvm_test/output
cp -p ~/qnxvm_pristine/ifs.bin ~/qnxvm_pristine/disk-qemu ~/qnxvm_pristine/disk-qemu.vmdk ~/qnxvm_test/output/
( cd ~/qnxvm_test/output && sha256sum ifs.bin disk-qemu disk-qemu.vmdk )
echo "=== compare to pristine ==="
( cd ~/qnxvm_test/output && sha256sum -c ~/qnxvm_pristine/SHA256SUMS )
ls -la ~/qnxvm_test/output
