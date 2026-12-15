#!/bin/bash
# Phase 2: after the guest sync, confirm QEMU has stopped and copy the VM console/command logs into evidence.
cd ~/saros
T=${1:?vm tag}
sleep 2
pgrep -f qemu-system-x86_64 > /dev/null && { P=$(cat runs/qemu_$T.pid 2>/dev/null); [ -n "$P" ] && kill -TERM "$P"; sleep 3; }
pgrep -f qemu-system-x86_64 > /dev/null && echo "WARNING: qemu still running" || echo "qemu stopped"
cp -p runs/console_$T.log runs/qemu_command_$T.txt evidence/v0.2/step4_integration/ && echo "copied console_$T.log, qemu_command_$T.txt"
tail -3 evidence/v0.2/step4_integration/console_$T.log
