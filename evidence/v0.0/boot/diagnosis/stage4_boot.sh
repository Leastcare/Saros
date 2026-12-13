#!/bin/bash
# Boot 2: same as stage3_boot.sh but serial console on a Unix socket (interactive) + chardev logfile.
set -u
cd ~/qnxvm || exit 1
if pgrep -f qemu-system-x86_64 > /dev/null; then echo "ABORT: qemu already running"; exit 30; fi
SOCK=$HOME/logs/qnx_serial.sock
CONSOLE=$HOME/logs/qnx_console_boot2.log
if [ -e "$SOCK" ]; then echo "ABORT: $SOCK exists"; exit 31; fi
if [ -e "$CONSOLE" ]; then echo "ABORT: $CONSOLE exists"; exit 32; fi
CMD=(qemu-system-x86_64
  -smp 2 --cpu max -m 1G
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22
  -device virtio-net-pci,netdev=net0,mac=52:54:00:b8:cc:0f
  -pidfile $HOME/logs/qemu.pid
  -display none -monitor none
  -kernel output/ifs.bin
  -chardev socket,id=ser0,path=$SOCK,server=on,wait=off,logfile=$CONSOLE
  -serial chardev:ser0
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0)
{
  echo "# started: $(date -Is)"
  echo "# cwd: $(pwd)"
  echo "# qemu: $(qemu-system-x86_64 --version | head -1)"
  echo "# accel: TCG (no --enable-kvm); cpu: max"
  echo "# serial: unix socket $SOCK (host-local, not a network port)"
  echo "# command: ${CMD[*]}"
} > $HOME/logs/qemu_command_boot2.txt
cat $HOME/logs/qemu_command_boot2.txt
(sleep 2; chmod 600 "$SOCK") &
exec "${CMD[@]}" < /dev/null
