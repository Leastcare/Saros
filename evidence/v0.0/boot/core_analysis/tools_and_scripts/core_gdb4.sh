#!/bin/bash
# Core analysis batch 4: footprint arithmetic, page mapping, loop logic, CPU feature bits seen by OpenSSL. Read-only.
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
D=~/coreanalysis
T=$QNX_TARGET/x86_64
SP="set solib-search-path $T/lib:$T/usr/lib:$T/usr/sbin"
G() { ntox86_64-gdb -q -batch -ex "set pagination off" -ex "$SP" "$@" 2>&1 | grep -v -E "^Loading libc|^warning: .*No such file|^\[New|^Core was|^Program terminated|^#0 "; }

for C in boot2_rsa_startup ed25519_connection; do
  echo "################################ $C ################################"
  echo "--- registers + fault address (decimal arithmetic done below) ---"
  G -ex 'p/x $r12' -ex 'p/x $r12+0x70' -ex 'p/x $r12+0x70+16' -ex 'p/x $_siginfo.__data.__fault.__addr' -ex 'p $_siginfo.si_code' \
    -ex 'frame 3' -ex 'p/x data' -ex 'p count' -ex 'p/x (unsigned long)data+count' \
    $T/usr/sbin/sshd.sym $D/$C/sshd.core
  echo "--- read around the buffer end (what is mapped in the core?) ---"
  G -ex 'frame 3' -ex 'x/bx (unsigned long)data+count-1' -ex 'x/bx (unsigned long)data+count' -ex 'x/bx (unsigned long)data+count+4095' \
    $T/usr/sbin/sshd.sym $D/$C/sshd.core
  echo "--- PT_LOAD segments that end at or contain the buffer end ---"
  ntox86_64-readelf -lW $D/$C/sshd.core | awk '$1=="LOAD"{print $3, $6, $7, $8}' | sort > /tmp/loads_$C.txt
  python3 - "$D/$C/sshd.core" "$C" <<'PY'
import subprocess, re, sys
core, name = sys.argv[1], sys.argv[2]
out = subprocess.run(["ntox86_64-readelf","-lW",core],capture_output=True,text=True).stdout
segs=[]
for line in out.splitlines():
    p=line.split()
    if p and p[0]=="LOAD":
        va=int(p[2],16); fs=int(p[4],16); ms=int(p[5],16); fl=" ".join(x for x in p[6:] if x in("R","W","E","RW","RE","RWE","R E","RW "))
        segs.append((va,ms,fl))
import json
fault={"boot2_rsa_startup":0x1e56fbf000,"ed25519_connection":0x493cb76000}[name]
print("fault address 0x%x, page-aligned: %s" % (fault, fault%4096==0))
near=[(va,ms,fl) for va,ms,fl in segs if va<=fault-1<va+ms or va<=fault<va+ms or abs(va+ms-fault)<0x20000 or abs(va-fault)<0x20000]
for va,ms,fl in sorted(near):
    print("  segment 0x%x-0x%x size 0x%x %s%s%s" % (va,va+ms,ms,fl, "  <== contains byte before fault" if va<=fault-1<va+ms else "", "  <== contains fault address" if va<=fault<va+ms else ""))
print("segment containing the fault address:", any(va<=fault<va+ms for va,ms,fl in segs))
PY
  echo "--- OpenSSL CPU capability words (OPENSSL_ia32cap_P) as the guest saw them ---"
  G -ex 'x/10wx &OPENSSL_ia32cap_P' $T/usr/sbin/sshd.sym $D/$C/sshd.core
done

echo "################################ loop top logic (same libcrypto in both) ################################"
G -ex 'info symbol 0x0' -ex 'x/44i sha512_block_data_order_avx2+74' $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core
echo "--- where does the AVX2 variant get selected? (dispatch in sha512_block_data_order) ---"
G -ex 'x/32i sha512_block_data_order' $T/usr/sbin/sshd.sym $D/boot2_rsa_startup/sshd.core | head -45
