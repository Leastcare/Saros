#!/bin/bash
# Read-only: what the installed QNX 8.0 docs say about receive-blocked thread priority, channel flags and
# SIGEV_PULSE_PRIO_INHERIT. Extracts plain text from the SDP help HTML.
D=~/qnx800/target/qnx/usr/help/eclipse/plugins
OUT=~/saros/evidence/v0.1/step8_integration/i6_priority_docs.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
txt() { python3 - "$1" <<'EOF'
import re, sys, html
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
t = re.sub(r"(?is)<(script|style).*?</\1>", "", t); t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d|pre|dt|dd)>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", "", t)); print(re.sub(r"\n\s*\n+", "\n", t))
EOF
}
{
  for f in lib_ref/topic/c/channelcreate.html lib_ref/topic/s/sigev_pulse_init.html lib_ref/topic/m/msgreceivepulse.html lib_ref/topic/t/timer_create.html; do
    p=$(find $D -path "*$f" | head -1)
    echo "################ $f -> ${p:-NOT FOUND}"
    [ -n "$p" ] && txt "$p" | grep -n -i -E -B2 -A4 "priorit|PRIO_INHERIT|FIXED_PRIORITY|inherit" | head -60
  done
  echo "################ other pages mentioning SIGEV_PULSE_PRIO_INHERIT"
  grep -rl "SIGEV_PULSE_PRIO_INHERIT" $D 2>/dev/null | head -8
  echo "################ siginfo.h"
  grep -n -B2 -A2 "SIGEV_PULSE_PRIO_INHERIT" ~/qnx800/target/qnx/usr/include/sys/siginfo.h
} > "$OUT" 2>&1
cat "$OUT"
