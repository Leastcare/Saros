#!/bin/bash
# Core analysis batch 2: decide memory-operand fault vs instruction fault. Read-only on cores.
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
D=~/coreanalysis
T=$QNX_TARGET/x86_64
cat > ~/logs/gdbcmds2.txt <<'EOF'
set pagination off
set confirm off
set solib-search-path /home/agnib/qnx800/target/qnx/x86_64/lib:/home/agnib/qnx800/target/qnx/x86_64/usr/lib:/home/agnib/qnx800/target/qnx/x86_64/usr/sbin
echo \n--- all general registers ---\n
info registers
echo \n--- r12, r12+0x70, rsi, rdi: readable? ---\n
p/x $r12
p/x $r12+0x70
x/2gx $r12
x/2gx $r12+0x70
x/2gx $rsi
x/2gx $rsi+0x70
x/2gx $rsp
x/2gx $rsp+0x70
echo \n--- siginfo ---\n
p $_siginfo
info signal SIGSEGV
echo \n--- disassembly around the faulting instruction ---\n
x/14i $rip-60
echo \n--- function start .. fault ---\n
info symbol $rip
disassemble /s sha512_block_data_order_avx2,+330
echo \n--- sections (memory map) ---\n
info files
EOF
echo "################ CORE 1: boot2 (RSA host key, start-up) ################"
ntox86_64-gdb -q -batch -x ~/logs/gdbcmds2.txt $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core 2>&1 | grep -v -E "^Loading libc|^warning: .*No such file" | head -260
