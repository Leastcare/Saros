#!/bin/bash
# Phase 2 step 1: read-only verification of the recorder's QNX APIs against installed SDP 8.0 headers + docs.
# Output -> evidence/v0.2/step1_api/01_api_check.txt
OUTD=~/saros/evidence/v0.2/step1_api
OUT=$OUTD/01_api_check.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
mkdir -p "$OUTD"
D=~/qnx800/target/qnx/usr/help/eclipse/plugins/com.qnx.doc.neutrino.lib_ref/topic
I=~/qnx800/target/qnx/usr/include
G=$(ls -d ~/qnx800/host/linux/x86_64/usr/lib/gcc/x86_64-pc-nto-qnx8.0.0/*/include 2>/dev/null | head -1)
txt() { python3 - "$1" <<'EOF'
import re, sys, html
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
t = re.sub(r"(?is)<(script|style).*?</\1>", "", t); t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d|pre|dt|dd)>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", "", t)); print(re.sub(r"\n\s*\n+", "\n", t))
EOF
}
{
echo "# Phase 2 API check, $(date -Is). Headers: $I ; gcc include: $G"
echo "######## header prototypes"
grep -n -E "\b(shm_open|shm_unlink|mmap|munmap|mlock)\s*\(" $I/sys/mman.h | head
grep -n -E "define\s+(MAP_SHARED|PROT_READ|PROT_WRITE|MAP_FAILED)\b" $I/sys/mman.h
grep -n -E "\bftruncate\s*\(" $I/unistd.h | head -3
grep -n -E "\b(MsgSendPulse|MsgSendPulse_r|ConnectAttach|ConnectDetach|ChannelCreate|MsgReceivePulse)\s*\(" $I/sys/neutrino.h
grep -n -E "define\s+(_NTO_CHF_FIXED_PRIORITY|_NTO_CHF_PRIVATE|_NTO_SIDE_CHANNEL|_PULSE_CODE_MINAVAIL|_PULSE_CODE_MAXAVAIL)\b" $I/sys/neutrino.h
grep -n -E "\b(O_CREAT|O_EXCL|O_RDWR)\b" $I/fcntl.h | head -5
echo "######## stdatomic (compiler-provided) and lock-free macros"
ls -l "$G/stdatomic.h" 2>&1; grep -n -E "define ATOMIC_LLONG_LOCK_FREE|define ATOMIC_INT_LOCK_FREE|atomic_load_explicit|atomic_store_explicit" "$G/stdatomic.h" | head
echo '#include <stdatomic.h>
#include <stdint.h>
_Static_assert(ATOMIC_LLONG_LOCK_FREE == 2, "64-bit atomics must be always lock-free");
int x(_Atomic uint64_t *p){ return (int)atomic_load_explicit(p, memory_order_acquire);}' > /tmp/p2_atomic.c
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
qcc -Vgcc_ntox86_64 -std=gnu11 -Wall -Wextra -Werror -c -o /tmp/p2_atomic.o /tmp/p2_atomic.c && echo "qcc: stdatomic + ATOMIC_LLONG_LOCK_FREE==2 compile OK" || echo "qcc stdatomic check FAILED"
echo "######## docs: MsgSendPulse (blocking behaviour, errors)"
f=$D/m/msgsendpulse.html; [ -f $f ] && txt $f | grep -n -i -E -B1 -A3 "block|EAGAIN|ENOMEM|priority|Synopsis|int MsgSendPulse" | head -70 || echo "missing $f"
echo "######## docs: ConnectAttach (pid, chid)"
txt $D/c/connectattach.html | grep -n -i -E -A2 "int ConnectAttach|pid|_NTO_SIDE_CHANNEL" | head -25
echo "######## docs: shm_open"
txt $D/s/shm_open.html | grep -n -i -E -A2 "int shm_open|O_EXCL|O_CREAT|ftruncate|mmap" | head -30
echo "######## docs: mmap MAP_SHARED"
txt $D/m/mmap.html | grep -n -i -E -A2 "MAP_SHARED" | head -15
echo "######## docs: pidin/getpid"; grep -n -E "\bgetpid\s*\(" $I/unistd.h | head -2
} > "$OUT" 2>&1
cat "$OUT"
