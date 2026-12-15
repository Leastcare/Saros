#!/bin/bash
# Phase 2 integration run (I8): saros-rec (prio 20) + saros-ctrl-v02 -R (prio 50) in QNX vs host MuJoCo SO-101,
# 100 Hz, 60 s; pidin samples; download the recorder file; verify_rec (independent vs simulator logs),
# qnx_run_adapter cross-check, verify_run with the packet-derived AND the recorder-derived controller log,
# negative controls on tampered copies.
# Usage: scripts/p2_run.sh <vm-tag> <run-tag> [stall]   stall: SIGSTOP the recorder for 3 s at ~20 s (overflow test)
set -u
VT=${1:?vm tag}; TAG=${2:?run tag}; MODE=${3:-normal}
cd ~/saros
E=evidence/v0.2/step4_integration/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
PY=~/saros-venv/bin/python
S=runs/serial_$VT.sock
G=/data/home/root/saros
SHM=/saros_$TAG
CAP=1024; [ "$MODE" = stall ] && CAP=64
ss -lun | grep -qE '127\.0\.0\.1:50000\b' && { echo "ABORT: port 50000 in use"; exit 1; }
{ date -Is; echo "mode=$MODE shm=$SHM capacity=$CAP"; git rev-parse --abbrev-ref HEAD; } > "$E/00_env.txt"
cd host
$PY -m saros.sim_server --port 50000 --duration 120 --idle-timeout 40 --out "../$E/sim" > "../$E/sim_server.log" 2>&1 &
SIM=$!
cd ..
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
P='pidin | grep -E "^ +pid|[s]aros-(ctrl|rec)"'
STALL=""
if [ "$MODE" = stall ]; then
  STALL="@40 sleep 15; RP=\$(pidin -f an | awk '/saros-rec/{print \$1; exit}'); echo \"stalling recorder pid \$RP\"; kill -STOP \$RP; sleep 3; kill -CONT \$RP; echo resumed"
fi
cat > /tmp/p2_cmds_$TAG.txt <<EOF
rm -f $G/rec_$TAG.bin $G/rec_$TAG.out $G/ctrl_$TAG.out; ls /dev/shmem
( ( $G/saros-rec -n $SHM -o $G/rec_$TAG.bin -c $CAP -P 20 -t 20 -w 60 -i 10 > $G/rec_$TAG.out 2>&1; echo "saros-rec exit=\$?" >> $G/rec_$TAG.out ) & ); sleep 2; cat $G/rec_$TAG.out; ls -l /dev/shmem
( ( $G/saros-ctrl-v02 -d 60 -R $SHM > $G/ctrl_$TAG.out 2>&1; echo "saros-ctrl exit=\$?" >> $G/ctrl_$TAG.out ) & ); echo "saros-ctrl-v02 started"
@30 sleep 5; echo "--- pidin sample 1 (~5 s)"; $P
$STALL
@40 sleep 10; echo "--- pidin sample 2"; $P
@150 n=0; while pidin arg | grep -q "[s]aros-ctrl"; do sleep 1; n=\$((n+1)); [ \$n -gt 120 ] && break; done; echo "ctrl waited \$n s"; cat $G/ctrl_$TAG.out
EOF
sed -i '/^$/d' /tmp/p2_cmds_$TAG.txt
cp /tmp/p2_cmds_$TAG.txt "$E/guest_cmds.txt"
echo "starting guest run $(date -Is)"
python3 tools/qnx_serial.py run --sock $S --log "$E/guest_ctrl_console.log" < /tmp/p2_cmds_$TAG.txt > /dev/null
printf "@60 n=0; while pidin arg | grep -q \"[s]aros-rec\"; do sleep 1; n=\$((n+1)); [ \$n -gt 50 ] && break; done; echo \"rec waited \$n s\"; cat $G/rec_$TAG.out\nls -l $G/rec_$TAG.bin; ls /dev/shmem\n" | python3 tools/qnx_serial.py run --sock $S --log "$E/guest_rec_console.log" > /dev/null
wait $SIM; echo "sim_server exit code: $?" >> "$E/sim_server.log"
grep -A9 "saros-ctrl summary" "$E/guest_ctrl_console.log" | grep -v '^#'
grep -B1 -A3 "pidin sample\|stalling\|resumed" "$E/guest_ctrl_console.log" | grep -E "saros|stall|resumed|sample"
grep -A6 "saros-rec summary" "$E/guest_rec_console.log" | grep -v '^#'
echo "=== download"
python3 tools/qnx_serial.py get --sock $S --log "$E/get_rec.log" $G/rec_$TAG.bin "$E/rec_$TAG.bin"; echo "get exit: $?"
echo "=== verify_rec"
cd host
$PY -m saros.verify_rec --rec "../$E/rec_$TAG.bin" --sim "../$E/sim" --ctrl-console "../$E/guest_ctrl_console.log" \
   --rec-console "../$E/guest_rec_console.log" --out "../$E/rec" --label "I8 $TAG ($MODE): saros-rec file vs simulator logs"
echo "verify_rec exit code: $?" | tee "../$E/verify_rec_exit_code.txt"
$PY -m saros.qnx_run_adapter --sim "../$E/sim" --guest-summary "../$E/guest_ctrl_console.log" --out "../$E/pkt" > "../$E/crosscheck.log" 2>&1
echo "crosscheck exit code: $?" | tee "../$E/crosscheck_exit_code.txt"; grep Overall "../$E/crosscheck.log"
$PY -m saros.verify_run --sim "../$E/sim" --ctrl "../$E/rec" --label "I8 $TAG: controller log = saros-rec guest file (independent)" --out "../$E/verify_run_reclog" > /dev/null
echo "verify_run (recorder log) exit code: $?" | tee "../$E/verify_run_reclog_exit_code.txt"; grep -E "Overall|P3" "../$E/verify_run_reclog.md"
$PY -m saros.verify_run --sim "../$E/sim" --ctrl "../$E/pkt" --label "I8 $TAG: controller log = SRCM-derived (non-independent)" --out "../$E/verify_run_pktlog" > /dev/null
echo "verify_run (packet log) exit code: $?" | tee "../$E/verify_run_pktlog_exit_code.txt"
cd ..
if [ "$MODE" = normal ]; then
  echo "=== negative controls (tampered COPIES; each must FAIL)"
  mkdir -p "$E/negative"
  for k in bitflip swap_action obs_shift drop_record; do
    python3 tools/rec_tamper.py $k "$E/rec_$TAG.bin" "$E/negative/rec_$k.bin" > /dev/null
    ( cd host && $PY -m saros.verify_rec --rec "../$E/negative/rec_$k.bin" --sim "../$E/sim" --ctrl-console "../$E/guest_ctrl_console.log" \
        --rec-console "../$E/guest_rec_console.log" --out "../$E/negative/$k" --label "NEGATIVE CONTROL $k" > /dev/null )
    rc=$?; echo "$k: verify_rec exit $rc ($( [ $rc -ne 0 ] && echo 'FAILED as required' || echo 'PASSED - CONTROL BROKEN' )); failing checks: $(grep -o '| R[0-9]_[a-z_]* | FAIL' "$E/negative/${k}_verify_rec.md" | cut -d' ' -f2 | tr '\n' ' ')" | tee -a "$E/negative/summary.txt"
  done
fi
