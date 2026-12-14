#!/bin/bash
# Phase 4: one Linux/Python baseline benchmark run. Usage: scripts/p4_py_run.sh <run-id> <rec|norec> <load|noload> [dur_s]
# Output: evidence/v0.4/runs/<run-id>/ (never overwritten). Load = saros-load, LOAD_W workers (default = nproc) at
# LOAD_D % duty (default 75) in 10 ms windows, nice 0 (same as the controller), started 3 s before the controller.
set -u
ID=${1:?run id}; REC=${2:?rec|norec}; LOAD=${3:?load|noload}; DUR=${4:-60}
LOAD_W=${LOAD_W:-$(nproc)}; LOAD_D=${LOAD_D:-75}
cd ~/saros
D=evidence/v0.4/runs/$ID
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 1; }
mkdir -p "$D"
PY=~/saros-venv/bin/python
ss -lun | grep -qE '127\.0\.0\.1:50000\b' && { echo "ABORT: port 50000 in use"; exit 1; }
pgrep -f qemu-system-x86_64 > /dev/null && { echo "ABORT: QEMU running (host must be idle for Linux runs)"; exit 1; }
cat > "$D/config.json" <<EOF
{"run_id": "$ID", "platform": "linux_python", "recorder": "$REC", "load": "$LOAD", "duration_s": $DUR, "rate_hz": 100,
 "load_workers": $( [ "$LOAD" = load ] && echo $LOAD_W || echo 0 ), "load_duty_pct": $( [ "$LOAD" = load ] && echo $LOAD_D || echo 0 ),
 "load_window_ms": 10, "controller_sched": "SCHED_OTHER nice $(nice)", "recorder_nice": 10,
 "clock": "host CLOCK_MONOTONIC (Linux, WSL2)", "started": "$(date -Is)"}
EOF
{ date -Is; uname -a; nproc; grep 'model name' /proc/cpuinfo | head -1; free -m | head -2; cat /proc/loadavg
  $PY -c "import sys,mujoco,numpy;print('python',sys.version.split()[0],'mujoco',mujoco.__version__,'numpy',numpy.__version__)"; } > "$D/00_env.txt" 2>&1
( cd host && exec $PY -m saros.sim_server --port 50000 --duration $((DUR + 60)) --idle-timeout 20 --out "../$D/sim" > "../$D/sim_server.log" 2>&1 ) &
SIM=$!
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
LP=""
if [ "$LOAD" = load ]; then
  ./qnx/build/host/saros-load -w $LOAD_W -d $LOAD_D -p 10 -t $((DUR + 10)) > "$D/load.log" 2>&1 &
  LP=$!; sleep 3
fi
RP=""; RARGS=()
if [ "$REC" = rec ]; then
  NAME=saros_py_$ID; SOCK=/dev/shm/saros_py_$ID.sock
  ( cd host && exec $PY -m saros.py_rec --name $NAME --sock $SOCK --out "../$D/rec_$ID.bin" --nice 10 > "../$D/rec_console.log" 2>&1 ) &
  RP=$!
  until [ -S $SOCK ]; do sleep 0.1; done
  RARGS=(--rec-name $NAME --rec-sock $SOCK)
fi
cat /proc/loadavg > "$D/loadavg_start.txt"
( cd host && $PY -m saros.py_ctrl --duration $DUR "${RARGS[@]}" --cycles-out "../$D/ctrl" > "../$D/ctrl_console.log" 2>&1 )
echo "py_ctrl exit=$?" >> "$D/ctrl_console.log"
cat /proc/loadavg > "$D/loadavg_end.txt"
[ -n "$RP" ] && wait $RP
wait $SIM
[ -n "$LP" ] && { kill $LP 2>/dev/null; wait $LP 2>/dev/null; }
grep -E "timing|cpu:|publish|recorder:" "$D/ctrl_console.log"
[ -n "$RP" ] && grep -E "rec_written|integrity" "$D/rec_console.log"
if [ "$REC" = rec ]; then bash scripts/p4_post.sh "$D" "$D/ctrl_console.log" "$D/rec_console.log" "$D/rec_$ID.bin"
else bash scripts/p4_post.sh "$D" "$D/ctrl_console.log"; fi
