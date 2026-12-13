#!/bin/bash
# SAROS test I1 (host only, no QNX): sim_server + fake_ctrl at 100 Hz for 60 s, then verify_run.
# Usage: scripts/run_i1.sh <run-tag>. Outputs: evidence/v0.1/step6_i1/<tag>/ (never overwritten).
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step6_i1/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
PY=~/saros-venv/bin/python
ss -lun | grep -qE '127\.0\.0\.1:50000\b' && { echo "ABORT: port 50000 in use"; exit 1; }
{ date -Is; uname -r; $PY -c "import mujoco,numpy;print('mujoco',mujoco.__version__,'numpy',numpy.__version__)"; nproc; free -m | head -2; } > "$E/00_env.txt" 2>&1
make -C qnx host-test > "$E/01_build.log" 2>&1 || { echo "build failed"; cat "$E/01_build.log"; exit 1; }
cd host
$PY -m saros.sim_server --port 50000 --duration 75 --idle-timeout 20 --out "../$E/sim" > "../$E/sim_server.log" 2>&1 &
SIM=$!
for i in $(seq 1 50); do ss -lun | grep -qE '127\.0\.0\.1:50000\b' && break; sleep 0.2; done
ss -lunp | grep 50000 >> "../$E/00_env.txt"
echo "sim_server pid $SIM listening; starting fake_ctrl $(date -Is)"
$PY -m saros.fake_ctrl --port 50000 --rate 100 --duration 60 --out "../$E/ctrl" > "../$E/fake_ctrl.log" 2>&1
echo "fake_ctrl exit code: $?" | tee -a "../$E/fake_ctrl.log"
wait $SIM; echo "sim_server exit code: $?" | tee -a "../$E/sim_server.log"
cat "../$E/sim_server.log" "../$E/fake_ctrl.log"
$PY -m saros.verify_run --sim "../$E/sim" --ctrl "../$E/ctrl" --label "I1 host-only $TAG (fake_ctrl, 100 Hz, 60 s)" --out "../$E/verify_report"
echo "verify_run exit code: $?" | tee "../$E/verify_exit_code.txt"
