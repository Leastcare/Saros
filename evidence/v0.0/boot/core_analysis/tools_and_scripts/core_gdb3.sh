#!/bin/bash
# Core analysis batch 3: page mapping at fault address, r12 origin, and the connection-time core. Read-only on cores.
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
D=~/coreanalysis
T=$QNX_TARGET/x86_64
SP="set solib-search-path /home/agnib/qnx800/target/qnx/x86_64/lib:/home/agnib/qnx800/target/qnx/x86_64/usr/lib:/home/agnib/qnx800/target/qnx/x86_64/usr/sbin"
echo "=== QNX siginfo constants ==="
grep -n -E "SEGV_MAPERR|SEGV_ACCERR" $QNX_TARGET/usr/include/sys/siginfo.h 2>/dev/null | head -4
echo
echo "################ CORE 1 extras (boot2, RSA start-up) ################"
cat > ~/logs/gdbcmds3a.txt <<EOF
set pagination off
set confirm off
$SP
echo \n--- last readable byte of buffer vs first byte of next page ---\n
x/bx 0x1e56fbefff
x/bx 0x1e56fbf000
echo \n--- 16 bytes the instruction should read: r12+0x70 .. +0x7f ---\n
x/16bx 0x1e56fbeff0
echo \n--- function prologue .. +120: how r12 is set (cmp/cmov to rsp when only one block left) ---\n
x/34i sha512_block_data_order_avx2+74
echo \n--- frame 3: EVP_Digest args ---\n
frame 3
info args
echo \n--- frame 5: sshkey_shield_private locals ---\n
frame 5
info locals
echo \n--- frame 6: main ---\n
frame 6
list sshd.c:1610,1620
EOF
ntox86_64-gdb -q -batch -x ~/logs/gdbcmds3a.txt $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core 2>&1 | grep -v -E "^Loading libc|^warning: .*No such file|^\[New"
echo
echo "################ CORE 2 (ed25519-only, connection time) ################"
cat > ~/logs/gdbcmds3b.txt <<EOF
set pagination off
set confirm off
$SP
info threads
bt
info registers rip rsp rbp r12 rsi rdi
p \$_siginfo.__data.__fault
x/3i \$rip
info symbol \$rip
frame 3
info args
echo \n--- next page after fault address ---\n
info registers rip
EOF
ntox86_64-gdb -q -batch -x ~/logs/gdbcmds3b.txt $T/usr/sbin/sshd.sym $D/ed25519_connection/sshd.core 2>&1 | grep -v -E "^Loading libc|^warning: .*No such file|^\[New"
