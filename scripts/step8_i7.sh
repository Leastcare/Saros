#!/bin/bash
# Step 8 I7: saros-ctrl error paths in the QNX guest (unchanged binary). Usage: scripts/step8_i7.sh <run-tag>
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step8_integration/i7_$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
S=runs/serial_v01b.sock
C=/data/home/root/saros/saros-ctrl
guest() { python3 tools/qnx_serial.py run --sock $S --log "$E/$1.log"; }

echo "=== I7a invalid arguments (expect exit 2, no network activity) ==="
printf '%s\n' \
  "$C -H 999.1.1.1 -d 5; echo \"exit=\$?\"" \
  "$C -H notanip -d 5; echo \"exit=\$?\"" \
  "$C -p 0; echo \"exit=\$?\"" \
  "$C -r 0; echo \"exit=\$?\"" \
  "$C -d 5 extra_arg; echo \"exit=\$?\"" | guest i7a_invalid_args

echo "=== I7b simulator unavailable: nothing listening on 127.0.0.1:50000 (expect HELLO only, 0 actions, exit 0) ==="
ss -lun | grep -E ':50000 ' && echo "WARNING: something is listening on 50000" | tee -a "$E/i7b_note.txt"
printf '%s\n' "@30 $C -d 5; echo \"exit=\$?\"" | guest i7b_sim_unavailable

echo "=== I7c bad magic / bad size replies only (expect bad_magic>0, bad_size>0, 0 actions, never initialised) ==="
python3 tools/fault_server.py --mode badmagic --duration 25 --out "$E/i7c_fault" > "$E/i7c_fault_server.log" 2>&1 &
F=$!; sleep 1
printf '%s\n' "@30 $C -d 5; echo \"exit=\$?\"" | guest i7c_bad_magic
wait $F; cat "$E/i7c_fault_server.log"

echo "=== I7d (additional) non-finite targets in valid states (expect filter_rejected>0, 0 non-finite actions received) ==="
python3 tools/fault_server.py --mode nonfinite --duration 30 --out "$E/i7d_fault" > "$E/i7d_fault_server.log" 2>&1 &
F=$!; sleep 1
printf '%s\n' "@40 $C -d 10; echo \"exit=\$?\"" | guest i7d_nonfinite
wait $F; cat "$E/i7d_fault_server.log"
