#!/bin/bash
# Read-only documentation/header check for the priority fix. Output -> evidence/v0.1/step8b_priority_fix/01_docs.txt
OUTD=~/saros/evidence/v0.1/step8b_priority_fix
OUT=$OUTD/01_docs.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
mkdir -p "$OUTD"
D=~/qnx800/target/qnx/usr/help/eclipse/plugins
I=~/qnx800/target/qnx/usr/include
txt() { python3 - "$1" <<'EOF'
import re, sys, html
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
t = re.sub(r"(?is)<(script|style).*?</\1>", "", t); t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d|pre|dt|dd)>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", "", t)); print(re.sub(r"\n\s*\n+", "\n", t))
EOF
}
{
  echo "######## sigevent.html: SIGEV_PULSE / sigev_priority"
  txt $D/com.qnx.doc.neutrino.lib_ref/topic/s/sigevent.html | grep -n -i -E -B3 -A8 "sigev_priority|PRIO_INHERIT" | head -80
  echo "######## channelcreate.html: _NTO_CHF_FIXED_PRIORITY"
  txt $D/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html | grep -n -i -E -B2 -A3 "FIXED_PRIORITY|priority inheritance|thread priority of the receiver" | head -30
  echo "######## pthread_getschedparam.html"
  p=$(find $D -name "pthread_getschedparam.html" | head -1); echo "$p"
  [ -n "$p" ] && txt "$p" | grep -n -i -E -B2 -A6 "curpriority|sched_priority|current|effective" | head -40
  echo "######## sched_param.html"
  p=$(find $D -name "sched_param.html" | head -1); echo "$p"
  [ -n "$p" ] && txt "$p" | grep -n -i -E -B2 -A6 "curpriority|sched_priority|current|effective" | head -40
  echo "######## header: struct sched_param"
  grep -rn -E "sched_curpriority|sched_priority" $I/sched.h $I/sys/target_nto.h $I/sys/sched.h 2>/dev/null | head -20
  grep -rln "struct sched_param {" $I 2>/dev/null | head -5
  f=$(grep -rln "struct sched_param {" $I 2>/dev/null | head -1)
  [ -n "$f" ] && awk '/struct sched_param \{/,/\};/' "$f"
  echo "######## header: SIGEV_PULSE_INIT + flags"
  grep -n -E "define[[:space:]]+(SIGEV_PULSE_INIT|SIGEV_PULSE_PRIO_INHERIT)|define[[:space:]]+_NTO_CHF_FIXED_PRIORITY" $I/sys/siginfo.h $I/sys/neutrino.h
} > "$OUT" 2>&1
cat "$OUT"
