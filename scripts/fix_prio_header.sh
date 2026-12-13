#!/bin/bash
# Locate the struct sched_param definition and sched_curpriority in the installed SDP 8.0 headers (read-only).
I=~/qnx800/target/qnx/usr/include
OUT=~/saros/evidence/v0.1/step8b_priority_fix/02_sched_param_header.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
  grep -rn "sched_curpriority" $I | head -10
  f=$(grep -rln "sched_curpriority" $I | head -1)
  echo "--- definition context in $f"
  n=$(grep -n "sched_curpriority" "$f" | head -1 | cut -d: -f1)
  sed -n "$((n-8)),$((n+14))p" "$f"
} > "$OUT" 2>&1
cat "$OUT"
