#!/bin/bash
# Final consolidated core analysis: writes result files under ~/coreanalysis/results/ (new dir, refuses to overwrite).
# Read-only on cores and on all preserved/pristine images (hashes recorded before and after).
set -u
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
D=~/coreanalysis
R=$D/results
[ -e "$R" ] && { echo "ABORT: $R exists"; exit 1; }
mkdir -p $R
T=$QNX_TARGET/x86_64
SP="set solib-search-path $T/lib:$T/usr/lib:$T/usr/sbin"
G() { ntox86_64-gdb -q -batch -ex "set pagination off" -ex "$SP" "$@" 2>&1 | grep -v -E "^Loading libc|^warning: .*No such file|^\[New"; }

# hashes before
( cd $D && sha256sum boot2_rsa_startup/sshd.core ed25519_connection/sshd.core guest_bins/* ) > $R/core_and_bin_hashes_before.txt
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do ( cd ~/$p && sha256sum disk-qemu ); done > $R/image_hashes_before.txt

{
echo "# Core analysis summary, generated $(date -Is)"
echo "# gdb: $(ntox86_64-gdb --version | head -1)"
echo "# sshd, sshd-session, sshd-auth in the guest are bit-identical to SDP target copies (see guest_bin_vs_sdp.txt)"
} > $R/00_header.txt

( cd $D/guest_bins; T2=$QNX_TARGET/x86_64/usr
  sha256sum sshd $T2/sbin/sshd; sha256sum sshd-session $T2/libexec/sshd-session; sha256sum sshd-auth $T2/libexec/sshd-auth ) > $R/guest_bin_vs_sdp.txt

for C in boot2_rsa_startup ed25519_connection; do
  G -ex 'info threads' -ex 'bt' -ex 'info registers rip rsp rbp r12 rsi rdi' \
    -ex 'p $_siginfo.si_signo' -ex 'p $_siginfo.si_code' -ex 'p/x $_siginfo.__data.__fault.__addr' -ex 'p/x $_siginfo.__data.__fault.__fltip' \
    -ex 'x/i $rip' -ex 'info symbol $rip' -ex 'p/x $r12+0x70' -ex 'p/x $r12+0x70+16' \
    -ex 'x/16bx $r12+0x70' -ex 'frame 3' -ex 'p/x data' -ex 'p count' -ex 'p/x (unsigned long)data+count' \
    -ex 'x/bx (unsigned long)data+count-1' -ex 'x/bx (unsigned long)data+count' \
    -ex 'x/10wx &OPENSSL_ia32cap_P' \
    $T/usr/sbin/sshd.sym $D/$C/sshd.core > $R/gdb_$C.txt
  ntox86_64-readelf -lW $D/$C/sshd.core | awk '$1=="LOAD"' > $R/load_segments_$C.txt
done
G -ex 'x/46i sha512_block_data_order_avx2+74' $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core > $R/disasm_sha512_avx2_loop_head.txt
G -ex 'x/17i sha512_block_data_order' $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core > $R/disasm_sha512_dispatch.txt

echo "=== host QEMU package and available updates (read-only) ===" > $R/host_qemu_pkg.txt
dpkg -s qemu-system-x86 2>/dev/null | grep -E "^(Package|Version|Status)" >> $R/host_qemu_pkg.txt
qemu-system-x86_64 --version | head -1 >> $R/host_qemu_pkg.txt
apt-cache policy qemu-system-x86 2>/dev/null | head -12 >> $R/host_qemu_pkg.txt
echo "--- changelog mentions of vinsert / avx2 / x128 ---" >> $R/host_qemu_pkg.txt
zcat /usr/share/doc/qemu-system-x86/changelog.Debian.gz 2>/dev/null | grep -i -E "vinsert|x128|avx2|feea87c" | head -10 >> $R/host_qemu_pkg.txt || true
echo "(end)" >> $R/host_qemu_pkg.txt

# hashes after
( cd $D && sha256sum boot2_rsa_startup/sshd.core ed25519_connection/sshd.core guest_bins/* ) > $R/core_and_bin_hashes_after.txt
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do ( cd ~/$p && sha256sum disk-qemu ); done > $R/image_hashes_after.txt
diff -q $R/core_and_bin_hashes_before.txt $R/core_and_bin_hashes_after.txt && echo "cores/binaries unchanged" 
diff -q $R/image_hashes_before.txt $R/image_hashes_after.txt && echo "images unchanged"
ls -la $R
echo "=== host qemu pkg ==="; cat $R/host_qemu_pkg.txt
