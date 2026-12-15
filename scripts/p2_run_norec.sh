#!/bin/bash
# Phase 2 regression: v0.2 saros-ctrl binary WITHOUT -R (v0.1 behaviour) vs host MuJoCo, 100 Hz, 60 s; verify_run with
# the SRCM-derived (non-independent) controller log + guest-summary cross-check, exactly as v0.1 I5.
# Usage: scripts/p2_run_norec.sh <vm-tag> <run-tag>
set -u
VT=${1:?vm tag}; TAG=${2:?run tag}
cd ~/saros
E=evidence/v0.2/step4_integration/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
PY=~/saros-venv/bin/python
S=runs/serial_$VT.sock
G=/data/home/root/saros
ss -lun | grep -qE '127\.0\.0\.1:50000\b' && { echo "ABORT: port 50000 in use"; exit 1; }
date -Is > "$E/00_env.txt"
( cd host && exec $PY -m saros.sim_server --port 50000 --duration 120 --idle-timeout 40 --out "../$E/sim" > "../$E/sim_server.log" 2>&1 ) &
SIM=$!
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
printf '@120 %s/saros-ctrl-v02 -d 60; echo "saros-ctrl exit=$?"\n' "$G" | python3 tools/qnx_serial.py run --sock $S --log "$E/guest_console.log" > /dev/null
wait $SIM
grep -A8 "saros-ctrl summary" "$E/guest_console.log" | grep -v '^#'
cd host
$PY -m saros.qnx_run_adapter --sim "../$E/sim" --guest-summary "../$E/guest_console.log" --out "../$E/ctrl" > "../$E/crosscheck.log" 2>&1
echo "crosscheck exit code: $?" | tee "../$E/crosscheck_exit_code.txt"
$PY -m saros.verify_run --sim "../$E/sim" --ctrl "../$E/ctrl" --label "v0.2 regression $TAG: saros-ctrl-v02 without -R" --out "../$E/verify_report" > /dev/null
echo "verify_run exit code: $?" | tee "../$E/verify_exit_code.txt"; grep -E "Overall|P[1-6]" "../$E/verify_report.md" | cut -c1-160
