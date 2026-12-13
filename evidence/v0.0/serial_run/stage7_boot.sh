#!/bin/bash
# Boot the serial-run working copy. Same args as the successful --cpu max boots. Serial on host-local Unix socket.
set -u
cd ~/qnxvm_serialrun || exit 1
pgrep -f qemu-system-x86_64 > /dev/null && { echo "ABORT: qemu already running"; exit 30; }
SOCK=$HOME/logs/qnx_serial_run.sock
CONSOLE=$HOME/logs/qnx_console_boot5.log
for f in "$SOCK" "$CONSOLE"; do [ -e "$f" ] && { echo "ABORT: $f exists"; exit 31; }; done
CMD=(qemu-system-x86_64
  -smp 2 --cpu max -m 1G
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22
  -device virtio-net-pci,netdev=net0,mac=52:54:00:b8:cc:0f
  -pidfile $HOME/logs/qemu_run.pid
  -display none -monitor none
  -kernel output/ifs.bin
  -chardev socket,id=ser0,path=$SOCK,server=on,wait=off,logfile=$CONSOLE
  -serial chardev:ser0
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)
{
  echo "# started: $(date -Is)"
  echo "# cwd: $(pwd)  (working copy built from ~/qnxvm_pristine, unmodified image)"
  echo "# qemu: $(qemu-system-x86_64 --version | head -1)"
  echo "# accel: TCG (no --enable-kvm); cpu: max"
  echo "# serial: unix socket $SOCK (host-local, not a network port)"
  echo "# command: ${CMD[*]}"
} > $HOME/logs/qemu_command_boot5.txt
cat $HOME/logs/qemu_command_boot5.txt
(sleep 2; chmod 600 "$SOCK") &
exec "${CMD[@]}" < /dev/null
