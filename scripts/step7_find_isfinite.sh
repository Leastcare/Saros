#!/bin/bash
# Read-only: which QNX target library exports __isfinitef, is it in the guest IFS, and how math.h defines isfinite.
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
T=$QNX_TARGET/x86_64
OUT=~/saros/evidence/v0.1/step7_ctrl/run1/07_isfinite_investigation.txt
{
  echo "# $(date -Is)"
  for f in $T/lib/libm.so* $T/usr/lib/libm.so* $T/lib/libc.so.6; do
    [ -e "$f" ] || continue
    [ -L "$f" ] && { echo "$f -> $(readlink $f)"; continue; }
    hit=$(ntox86_64-nm -D --defined-only "$f" 2>/dev/null | grep -w "__isfinitef")
    echo "$f: ${hit:-(no __isfinitef)}"
  done
  echo "--- math.h: isfinite definition"
  grep -n -E "define[[:space:]]+isfinite|__isfinitef" $QNX_TARGET/usr/include/math.h | head -8
  echo "--- libm in the guest IFS / system partition (read-only listing)"
  dumpifs ~/qnxvm_pristine/ifs.bin 2>/dev/null | grep -E "libm\.so" || echo "libm not in IFS"
  grep -n -E "libm\.so" ~/qnxvm/output/build/system.build ~/qnxvm/output/build/ifs.build 2>/dev/null | head -5
} | tee "$OUT"
