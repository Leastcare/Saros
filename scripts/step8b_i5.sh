#!/bin/bash
# Priority fix: I5 rerun (fixed saros-ctrl-v2 in QNX vs host MuJoCo SO-101, 100 Hz, 60 s) + I6 pidin x3.
# Usage: scripts/step8b_i5.sh <run-tag>
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step8b_priority_fix/i5_$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
PY=~/saros-venv/bin/python
S=runs/serial_v01c.sock
G=/data/home/root/saros
BIN=$G/saros-ctrl-v2
ss -lun | grep -qE '127\.0\.0\.1:50000\b' && { echo "ABORT: port 50000 in use"; exit 1; }
{ date -Is; echo "guest binary: $BIN (sha256 99c695e6...2355, verified at upload)"; } > "$E/00_env.txt"
cd host
$PY -m saros.sim_server --port 50000 --duration 120 --idle-timeout 40 --out "../$E/sim" > "../$E/sim_server.log" 2>&1 &
SIM=$!
for i in $(seq 1 50); do ss -lun | grep -qE '127\.0\.0\.1:50000\b' && break; sleep 0.2; done
ss -lunp | grep 50000 >> "../$E/00_env.txt"
cd ..
P='pidin | grep -E "^ +pid|[s]aros-ctrl"'
cat > /tmp/i5b_cmds.txt <<EOF
rm -f $G/i5b_$TAG.out; ( ( $BIN -d 60 > $G/i5b_$TAG.out 2>&1; echo "saros-ctrl exit=\$?" >> $G/i5b_$TAG.out ) & ); echo "saros-ctrl-v2 started in background"
@30 sleep 5; echo "--- pidin sample 1 (~5 s)"; $P
@40 sleep 20; echo "--- pidin sample 2 (~25 s)"; $P
@40 sleep 20; echo "--- pidin sample 3 (~45 s)"; $P
@150 n=0; while pidin arg | grep -q "[s]aros-ctrl"; do sleep 1; n=\$((n+1)); [ \$n -gt 120 ] && break; done; echo "waited \$n s"; cat $G/i5b_$TAG.out
EOF
cp /tmp/i5b_cmds.txt "$E/guest_cmds.txt"
echo "starting saros-ctrl-v2 in the guest $(date -Is)"
python3 tools/qnx_serial.py run --sock $S --log "$E/guest_console.log" < /tmp/i5b_cmds.txt
wait $SIM; echo "sim_server exit code: $?" >> "$E/sim_server.log"
cat "$E/sim_server.log"
cd host
$PY -m saros.qnx_run_adapter --sim "../$E/sim" --guest-summary "../$E/guest_console.log" --out "../$E/ctrl"
echo "crosscheck exit code: $?" | tee "../$E/crosscheck_exit_code.txt"
$PY -m saros.verify_run --sim "../$E/sim" --ctrl "../$E/ctrl" --label "I5 rerun after priority fix: QNX saros-ctrl-v2 in QEMU (TCG) vs host MuJoCo SO-101, 100 Hz, 60 s, $TAG" --out "../$E/verify_report"
echo "verify_run exit code: $?" | tee "../$E/verify_exit_code.txt"
