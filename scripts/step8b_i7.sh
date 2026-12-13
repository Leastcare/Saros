#!/bin/bash
# Priority fix: I7 error paths rerun with saros-ctrl-v2, plus the priority-check negative control (TEST-ONLY build).
# Usage: scripts/step8b_i7.sh <run-tag>
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step8b_priority_fix/i7_$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
S=runs/serial_v01c.sock
C=/data/home/root/saros/saros-ctrl-v2
F=/data/home/root/saros/saros-ctrl-faultprio-TESTONLY
guest() { python3 tools/qnx_serial.py run --sock $S --log "$E/$1.log"; }
ss -lun | grep -E ':50000 ' && { echo "ABORT: something listens on 50000"; exit 1; }

echo "=== I7p priority-check negative control: TEST-ONLY build (old pulse settings), no simulator. Expect PRIORITY CHECK FAILED, exit 3 ==="
printf '%s\n' "@30 $F -d 5; echo \"exit=\$?\"" | guest i7p_priority_negative_control

echo "=== I7a invalid arguments (expect exit 2) ==="
printf '%s\n' \
  "$C -H 999.1.1.1 -d 5; echo \"exit=\$?\"" \
  "$C -H notanip -d 5; echo \"exit=\$?\"" \
  "$C -p 0; echo \"exit=\$?\"" \
  "$C -r 0; echo \"exit=\$?\"" \
  "$C -d 5 extra_arg; echo \"exit=\$?\"" | guest i7a_invalid_args

echo "=== I7b simulator unavailable (expect HELLO only, 0 actions, exit 0) ==="
printf '%s\n' "@30 $C -d 5; echo \"exit=\$?\"" | guest i7b_sim_unavailable

echo "=== I7c bad magic / bad size replies only (expect rejected, 0 actions) ==="
python3 tools/fault_server.py --mode badmagic --duration 25 --out "$E/i7c_fault" > "$E/i7c_fault_server.log" 2>&1 &
P=$!; sleep 1
printf '%s\n' "@30 $C -d 5; echo \"exit=\$?\"" | guest i7c_bad_magic
wait $P; cat "$E/i7c_fault_server.log"

echo "=== I7d non-finite targets in valid states (expect filter_rejected>0, 0 non-finite actions received) ==="
python3 tools/fault_server.py --mode nonfinite --duration 30 --out "$E/i7d_fault" > "$E/i7d_fault_server.log" 2>&1 &
P=$!; sleep 1
printf '%s\n' "@40 $C -d 10; echo \"exit=\$?\"" | guest i7d_nonfinite
wait $P; cat "$E/i7d_fault_server.log"
