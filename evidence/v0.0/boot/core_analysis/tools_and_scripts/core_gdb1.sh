#!/bin/bash
# Core analysis batch 1: core metadata + gdb backtraces. Read-only on the cores.
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
D=~/coreanalysis
T=$QNX_TARGET/x86_64
echo "=== core program headers / notes (ntox86_64-readelf) ==="
ntox86_64-readelf -h $D/boot2_rsa_startup/sshd.core | grep -E "Type|Machine|Entry"
ntox86_64-readelf -n $D/boot2_rsa_startup/sshd.core 2>&1 | head -40
echo "=== PT_LOAD count / sizes ==="
ntox86_64-readelf -l $D/boot2_rsa_startup/sshd.core 2>&1 | head -30
echo "=== sshd binary info ==="
ntox86_64-readelf -h $T/usr/sbin/sshd | grep -E "Type|Machine"
ntox86_64-readelf -S $T/usr/sbin/sshd.sym 2>&1 | grep -E "debug|symtab" | head
echo "=== gdb: boot2 (RSA host-key start-up crash) ==="
cat > /tmp/gdbcmds1.txt <<'EOF'
set pagination off
set confirm off
set solib-search-path /home/agnib/qnx800/target/qnx/x86_64/lib:/home/agnib/qnx800/target/qnx/x86_64/usr/lib:/home/agnib/qnx800/target/qnx/x86_64/usr/sbin
info threads
bt
info registers rip rsp rbp rax rbx rcx rdx rsi rdi
x/6i $rip
info sharedlibrary
EOF
ntox86_64-gdb -q -batch -x /tmp/gdbcmds1.txt $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core 2>&1 | head -120
