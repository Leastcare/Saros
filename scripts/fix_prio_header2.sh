#!/bin/bash
# Find how sched_param / current priority is declared; prove with a qcc compile (read-only on SDP).
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
I=$QNX_TARGET/usr/include
OUT=~/saros/evidence/v0.1/step8b_priority_fix/02_sched_param_header.txt
mv "$OUT" "${OUT%.txt}_attempt1_no_literal_match.txt" 2>/dev/null
{
  echo "# attempt 1 found no literal 'sched_curpriority' in any header (kept as *_attempt1_no_literal_match.txt)"
  echo "--- grep curprio (case-insensitive)"; grep -rn -i "curprio" $I | head -10
  echo "--- grep 'struct sched_param'"; grep -rn "struct sched_param" $I | grep -v "const struct\|\*" | head -10
  echo "--- preprocessed struct sched_param (qcc -E on <sched.h>)"
  printf '#include <sched.h>\n' > /tmp/sp.c
  qcc -Vgcc_ntox86_64 -E /tmp/sp.c | awk '/struct sched_param[[:space:]]*\{/,/\}[[:space:]]*;/' | head -30
  echo "--- compile test: read sched_curpriority"
  printf '#include <pthread.h>\n#include <sched.h>\nint f(void){struct sched_param p; int pol; pthread_getschedparam(pthread_self(),&pol,&p); return p.sched_curpriority + p.sched_priority;}\n' > /tmp/spc.c
  qcc -Vgcc_ntox86_64 -std=gnu11 -Wall -Wextra -Werror -c -o /tmp/spc.o /tmp/spc.c && echo "compile with p.sched_curpriority: OK" || echo "compile with p.sched_curpriority: FAILED"
} > "$OUT" 2>&1
cat "$OUT"
