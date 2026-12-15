#!/bin/bash
# Phase 4: one QNX benchmark run (verified v0.2 binaries, unchanged: saros-ctrl-v02 SCHED_FIFO 50, saros-rec prio 20).
# Usage: scripts/p4_qnx_run.sh <vm-tag> <run-id> <rec|norec> <load|noload> [dur_s]
# Load = saros-load in the guest: LOAD_W workers (default 2 = guest vCPUs) at LOAD_D % (default 75) in 10 ms windows,
# inheriting the shell priority (10), started 3 s before the controller. CPU: pidin times at ~5 s and ~55 s after the
# controller start (delta over the window). QEMU host-process CPU from /proc/<pid>/stat over the guest session.
# Output: evidence/v0.4/runs/<run-id>/ (never overwritten). Timing = QEMU TCG emulation under WSL2.
set -u
VT=${1:?vm tag}; ID=${2:?run id}; REC=${3:?rec|norec}; LOAD=${4:?load|noload}; DUR=${5:-60}
LOAD_W=${LOAD_W:-2}; LOAD_D=${LOAD_D:-75}
cd ~/saros
D=evidence/v0.4/runs/$ID
[ -e "$D" ] && { echo "ABORT: $D exists"; exit 1; }
mkdir -p "$D"
PY=~/saros-venv/bin/python
S=runs/serial_$VT.sock; G=/data/home/root/saros
QP=$(cat runs/qemu_$VT.pid)
ss -lun | grep -qE '127\.0\.0\.1:50000\b' && { echo "ABORT: port 50000 in use"; exit 1; }
cat > "$D/config.json" <<EOF
{"run_id": "$ID", "platform": "qnx_qemu_tcg", "recorder": "$REC", "load": "$LOAD", "duration_s": $DUR, "rate_hz": 100,
 "load_workers": $( [ "$LOAD" = load ] && echo $LOAD_W || echo 0 ), "load_duty_pct": $( [ "$LOAD" = load ] && echo $LOAD_D || echo 0 ),
 "load_window_ms": 10, "load_priority": "inherited from ksh (10)", "controller_sched": "SCHED_FIFO 50 (saros-ctrl-v02)",
 "recorder_sched": "SCHED_FIFO 20 (saros-rec)", "clock": "guest CLOCK_MONOTONIC, QEMU TCG emulation under WSL2",
 "vm_tag": "$VT", "started": "$(date -Is)"}
EOF
{ date -Is; uname -a; qemu-system-x86_64 --version | head -1; cat runs/qemu_command_$VT.txt; cat /proc/loadavg; } > "$D/00_env.txt" 2>&1
( cd host && exec $PY -m saros.sim_server --port 50000 --duration $((DUR + 60)) --idle-timeout 40 --out "../$D/sim" > "../$D/sim_server.log" 2>&1 ) &
SIM=$!
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
SHM=/saros_$ID
P='pidin times | grep -E "^ +pid|[s]aros-(ctrl|rec|load)"'
{
  echo "rm -f $G/b_$ID.*; ls /dev/shmem"
  [ "$REC" = rec ] && echo "( ( $G/saros-rec -n $SHM -o $G/b_$ID.rec -c 1024 -P 20 -t 20 -w 60 -i 10 > $G/b_$ID.recout 2>&1; echo \"saros-rec exit=\$?\" >> $G/b_$ID.recout ) & ); sleep 2; cat $G/b_$ID.recout"
  [ "$LOAD" = load ] && echo "( ( $G/saros-load -w $LOAD_W -d $LOAD_D -p 10 -t $((DUR + 10)) > $G/b_$ID.load 2>&1 ) & ); sleep 3"
  if [ "$REC" = rec ]; then RA="-R $SHM"; else RA=""; fi
  echo "( ( $G/saros-ctrl-v02 -d $DUR $RA > $G/b_$ID.ctrl 2>&1; echo \"saros-ctrl exit=\$?\" >> $G/b_$ID.ctrl ) & ); echo started"
  echo "@30 sleep 5; echo '--- cpu sample A (~5 s)'; $P"
  echo "@70 sleep 50; echo '--- cpu sample B (~55 s)'; $P"
  echo "@150 n=0; while pidin arg | grep -q \"[s]aros-ctrl\"; do sleep 1; n=\$((n+1)); [ \$n -gt 120 ] && break; done; echo \"ctrl waited \$n s\"; cat $G/b_$ID.ctrl"
} > "$D/guest_cmds.txt"
read -r _ _ _ _ _ _ _ _ _ _ _ _ _ u0 s0 _ < /proc/$QP/stat; w0=$(date +%s.%N)
python3 tools/qnx_serial.py run --sock $S --log "$D/ctrl_console.log" < "$D/guest_cmds.txt" > /dev/null
read -r _ _ _ _ _ _ _ _ _ _ _ _ _ u1 s1 _ < /proc/$QP/stat; w1=$(date +%s.%N)
echo "{\"qemu_utime_ticks\": $((u1 - u0)), \"qemu_stime_ticks\": $((s1 - s0)), \"clk_tck\": $(getconf CLK_TCK), \"wall_s\": $(echo "$w1 - $w0" | bc)}" > "$D/qemu_host_cpu.json"
{
  echo "@60 n=0; while pidin arg | grep -q \"[s]aros-(rec|load)\"; do sleep 1; n=\$((n+1)); [ \$n -gt 50 ] && break; done; echo \"waited \$n s\""
  [ "$REC" = rec ] && echo "cat $G/b_$ID.recout; ls -l $G/b_$ID.rec"
  [ "$LOAD" = load ] && echo "cat $G/b_$ID.load"
  echo "ls /dev/shmem"
} > "$D/guest_cmds2.txt"
python3 tools/qnx_serial.py run --sock $S --log "$D/rec_console.log" < "$D/guest_cmds2.txt" > /dev/null
wait $SIM
grep -E "timing|publish|recorder:|exit=" "$D/ctrl_console.log" | grep -v '^#'
[ "$REC" = rec ] && grep -E "rec_written|integrity" "$D/rec_console.log"
[ "$LOAD" = load ] && grep -E "busy_fraction" "$D/rec_console.log"
if [ "$REC" = rec ]; then
  python3 tools/qnx_serial.py get --sock $S --log "$D/get_rec.log" $G/b_$ID.rec "$D/rec_$ID.bin" | tail -1
  bash scripts/p4_post.sh "$D" "$D/ctrl_console.log" "$D/rec_console.log" "$D/rec_$ID.bin"
else
  bash scripts/p4_post.sh "$D" "$D/ctrl_console.log"
fi
printf 'rm -f %s/b_%s.rec; sync\n' "$G" "$ID" | python3 tools/qnx_serial.py run --sock $S --log "$D/cleanup.log" > /dev/null
