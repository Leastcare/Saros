#!/bin/bash
# Boot the QNX image under QEMU TCG (software emulation), user-mode networking.
# Derived from ~/qnx800/host/common/mkqnximage/qemu/runimage with the bridge netdev replaced.
set -u
cd ~/qnxvm || exit 1
if pgrep -x qemu-system-x86 > /dev/null || pgrep -f qemu-system-x86_64 > /dev/null; then echo "ABORT: qemu already running"; exit 30; fi
CONSOLE=~/logs/qnx_console_$(date +%Y%m%d_%H%M%S).log
ln -sfn "$CONSOLE" ~/logs/qnx_console_latest.log
CMD=(qemu-system-x86_64
  -smp 2 --cpu max -m 1G
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22
  -device virtio-net-pci,netdev=net0,mac=52:54:00:b8:cc:0f
  -pidfile ~/logs/qemu.pid
  -display none -monitor none
  -kernel output/ifs.bin
  -serial file:$CONSOLE
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)
{
  echo "# started: $(date -Is)"
  echo "# cwd: $(pwd)"
  echo "# qemu: $(qemu-system-x86_64 --version | head -1)"
  echo "# accel: TCG (no --enable-kvm); cpu: max"
  echo "# command: ${CMD[*]}"
} > ~/logs/qemu_command.txt
cat ~/logs/qemu_command.txt
exec "${CMD[@]}" < /dev/null
