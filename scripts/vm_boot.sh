#!/bin/bash
# Boot a QNX VM working copy with the command verified in v0.0. Runs QEMU in the foreground (use a background shell).
# TCG software emulation, --cpu max (unchanged; no AVX2 flag), 2 vCPU, 1 GB, user-mode networking,
# SSH forward bound to 127.0.0.1:2222 (sshd crashes in this setup; forward kept identical to v0.0),
# serial console on a host-local Unix socket (mode 600) with a log file.
# Usage: scripts/vm_boot.sh <vm_dir> <tag>
set -u
VM=${1:?vm dir}; TAG=${2:?tag}
L=~/saros/runs; mkdir -p "$L"
SOCK=$L/serial_$TAG.sock; CONSOLE=$L/console_$TAG.log; PID=$L/qemu_$TAG.pid
pgrep -f qemu-system-x86_64 > /dev/null && { echo "ABORT: qemu already running"; exit 30; }
for f in "$SOCK" "$CONSOLE"; do [ -e "$f" ] && { echo "ABORT: $f exists"; exit 31; }; done
cd "$VM" || exit 1
CMD=(qemu-system-x86_64 -smp 2 --cpu max -m 1G
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22
  -device virtio-net-pci,netdev=net0,mac=52:54:00:b8:cc:0f
  -pidfile "$PID" -display none -monitor none -kernel output/ifs.bin
  -chardev socket,id=ser0,path=$SOCK,server=on,wait=off,logfile=$CONSOLE -serial chardev:ser0
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)
{ echo "# started: $(date -Is)  vm=$VM tag=$TAG"; echo "# qemu: $(qemu-system-x86_64 --version | head -1)";
  echo "# accel: TCG (no KVM); cpu: max"; echo "# command: ${CMD[*]}"; } > "$L/qemu_command_$TAG.txt"
cat "$L/qemu_command_$TAG.txt"
(sleep 2; chmod 600 "$SOCK") &
exec "${CMD[@]}" < /dev/null
