#!/bin/bash
# Stage 2: create VM dir, SSH key, build QNX image. Guarded: never overwrites.
set -u
LOG=~/logs/mkqnximage_build.log

echo "=== step 1: ~/qnxvm ==="
if [ -e ~/qnxvm ]; then echo "ABORT: ~/qnxvm already exists"; exit 10; fi
mkdir ~/qnxvm && echo "created ~/qnxvm"

echo "=== step 2: ssh keypair ==="
if [ -e ~/.ssh/id_ed25519 ] || [ -e ~/.ssh/id_ed25519.pub ]; then echo "ABORT: key already exists"; exit 11; fi
mkdir -p ~/.ssh && chmod 700 ~/.ssh
ssh-keygen -q -t ed25519 -N '' -C "qnxdr-lab-vm" -f ~/.ssh/id_ed25519 && echo "created key"
ls -l ~/.ssh
ssh-keygen -l -f ~/.ssh/id_ed25519.pub

echo "=== step 3: build ==="
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
cd ~/qnxvm || exit 12
{
  echo "date: $(date -Is)"
  echo "cmd: mkqnximage --type=qemu --arch=x86_64 --ssh-ident=\$HOME/.ssh/id_ed25519.pub --hostname=qnxdr --ram=1G --cpu=2 --noprompt --build"
  mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub \
    --hostname=qnxdr --ram=1G --cpu=2 --noprompt --build
  echo "mkqnximage exit code: $?"
  echo "date: $(date -Is)"
} > "$LOG" 2>&1
echo "build finished, log: $LOG"
tail -25 "$LOG"
