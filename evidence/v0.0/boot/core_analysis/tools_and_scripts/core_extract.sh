#!/bin/bash
# Extract cores + guest-side binaries from PRESERVED disks into a NEW directory (never overwrites).
set -u
R=~/logs/qnx6_read.py
D=~/coreanalysis
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 1; }
mkdir -p $D/boot2_rsa_startup $D/ed25519_connection $D/guest_bins
python3 $R cat ~/qnxvm_boot2_preserved/disk-qemu   3 var/dumper/sshd.core $D/boot2_rsa_startup/sshd.core
python3 $R cat ~/qnxvm_ed25519_preserved/disk-qemu 3 var/dumper/sshd.core $D/ed25519_connection/sshd.core
for b in sshd sshd-session sshd-auth ssh-keygen; do
  python3 $R cat ~/qnxvm_ed25519_preserved/disk-qemu 2 bin/$b $D/guest_bins/$b | cut -c1-120
done
chmod 444 $D/*/*
echo "=== compare guest binaries with SDP copies ==="
T=~/qnx800/target/qnx/x86_64/usr
sha256sum $D/guest_bins/sshd $T/sbin/sshd
sha256sum $D/guest_bins/sshd-session $T/libexec/sshd-session
sha256sum $D/guest_bins/sshd-auth $T/libexec/sshd-auth
sha256sum $D/guest_bins/ssh-keygen $T/bin/ssh-keygen
echo "=== core file type ==="
file $D/*/sshd.core
