#!/bin/bash
# Phase 2 step 1b: cross-process pulse permissions and channel privacy (read-only). Output appended to evidence.
OUT=~/saros/evidence/v0.2/step1_api/02_cross_process_pulse.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
D=~/qnx800/target/qnx/usr/help/eclipse/plugins/com.qnx.doc.neutrino.lib_ref/topic
txt() { python3 - "$1" <<'EOF'
import re, sys, html
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
t = re.sub(r"(?is)<(script|style).*?</\1>", "", t); t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d|pre|dt|dd)>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", "", t)); print(re.sub(r"\n\s*\n+", "\n", t))
EOF
}
{
echo "######## msgsendpulse: different process"
txt $D/m/msgsendpulse.html | grep -n -i -E -A5 "different process" | head -12
echo "######## channelcreate: _NTO_CHF_PRIVATE / public"
txt $D/c/channelcreate.html | grep -n -i -E -B1 -A4 "_NTO_CHF_PRIVATE|_NTO_CHF_PUBLIC|PROCMGR_AID_PUBLIC_CHANNEL|other processes" | head -40
echo "######## procmgr_ability: CONNECTION"
f=$D/p/procmgr_ability.html; txt $f | grep -n -i -E -A3 "PROCMGR_AID_CONNECTION|PROCMGR_AID_PUBLIC_CHANNEL" | head -20
} > "$OUT" 2>&1
cat "$OUT"
