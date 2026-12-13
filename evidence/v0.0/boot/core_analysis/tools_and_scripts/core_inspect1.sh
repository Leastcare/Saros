#!/bin/bash
# Read-only inventory for core-dump analysis. Changes nothing.
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
echo "=== debugger / binutils on host ==="
ls $QNX_HOST/usr/bin | grep -E "^ntox86_64-(gdb|readelf|objdump|nm|addr2line|strings|strip)" 
which ntox86_64-gdb ntox86_64-readelf ntox86_64-objdump ntox86_64-nm 2>&1
ntox86_64-gdb --version 2>&1 | head -2
echo "=== other core/dump tools ==="
ls $QNX_HOST/usr/bin | grep -i -E "dump|core|pdebug|gdbserver|backtrace|dumpefs|dumpifs|qnx6|fsys|mkqnx6"
echo "=== matching sshd binaries in SDP target ==="
find $QNX_TARGET -name "sshd*" -type f 2>/dev/null | head
find $QNX_TARGET -name "ssh-keygen" -type f 2>/dev/null | head -3
echo "=== libs sshd uses ==="
for l in libcrypto.so.3 libc.so.6 libpam.so.2 libsocket.so.4 libsecpol.so.1 libz.so.2 libregex.so.1 libgcc_s.so.1; do
  find $QNX_TARGET/x86_64 -name "$l*" 2>/dev/null | head -2
done
echo "=== symbols? ==="
find $QNX_TARGET -name "*.sym" -o -name "*.debug" 2>/dev/null | head
echo "=== image-side files (IFS + sym) ==="
ls -la ~/qnxvm/output/*.sym ~/qnxvm_pristine 2>&1 | head
echo "=== preserved disks ==="
ls -la ~/qnxvm_boot2_preserved ~/qnxvm_ed25519_preserved
echo "=== partition table of preserved boot2 disk ==="
file ~/qnxvm_boot2_preserved/disk-qemu
fdisk -l ~/qnxvm_boot2_preserved/disk-qemu 2>&1 | head -20
echo "=== host kernel qnx6 support? ==="
grep -i qnx /proc/filesystems || echo "no qnx in /proc/filesystems"
ls /lib/modules 2>&1 | head -3
echo "=== fuse / debugfs-like tools ==="
which fuse2fs debugfs 7z 7zz bsdtar mount.fuse 2>&1 | head
python3 -c "import sys; print('python', sys.version.split()[0])"
