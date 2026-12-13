#!/bin/bash
# Step 6: regression (C + pytest) and verify_run negative controls on corrupted COPIES of I1 run1 logs.
set -u
TAG=${1:-run1}
cd ~/saros
E=evidence/v0.1/step6_i1/regression_$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
PY=~/saros-venv/bin/python
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
{ ./qnx/build/host/test_wire; echo "exit $?"; ./qnx/build/host/test_clamp; echo "exit $?"; make -C qnx wire-qnx clamp-qnx 2>&1 | tail -2; echo "qcc exit ${PIPESTATUS[0]}"; } > "$E/01_ctest_and_qcc.log" 2>&1
cat "$E/01_ctest_and_qcc.log"
( cd host && $PY -m pytest -q -p no:cacheprovider tests ) > "$E/02_pytest.log" 2>&1; echo "exit code: $?" >> "$E/02_pytest.log"
tail -3 "$E/02_pytest.log"

echo "=== verify_run negative controls (corrupted copies in /tmp; originals untouched) ===" | tee "$E/03_negative_controls.log"
SRC=evidence/v0.1/step6_i1/run1
T=$(mktemp -d)
run_case() { # name, python-edit
  local name=$1 code=$2 d=$T/$1
  mkdir -p $d; cp $SRC/sim_cmd.csv $SRC/sim_state.csv $SRC/sim_summary.json $SRC/ctrl_ctrl.csv $SRC/ctrl_ctrl_summary.json $d/
  $PY -c "$code" $d
  ( cd host && $PY -m saros.verify_run --sim $d/sim --ctrl $d/ctrl --label "negative control: $name" --out $d/report ) > $d/out.txt 2>&1
  rc=$?
  echo "--- $name: verify_run exit $rc (expected 1 = FAIL)" | tee -a "$E/03_negative_controls.log"
  grep -E "^\*\*Overall|\| P[1-6] .*FAIL" $d/out.txt | tee -a "$E/03_negative_controls.log"
}
EDIT='
import csv,sys
d=sys.argv[1]; p=d+"/sim_cmd.csv"
rows=list(csv.reader(open(p))); h=rows[0]
'
run_case cmd_out_of_limits "$EDIT
i=h.index('cmd_elbow_flex'); rows[2000][i]='1.75'
csv.writer(open(p,'w',newline='')).writerows(rows)"
run_case pairing_broken "$EDIT
i=h.index('echo_sim_step'); rows[3000][i]=str(int(rows[3000][i])-7)
csv.writer(open(p,'w',newline='')).writerows(rows)"
run_case tracking_error "$EDIT
i=h.index('q_after_wrist_flex'); e=h.index('echo_sim_step')
import importlib; sys.path.insert(0,'host'); from saros import demos
w=demos.hold_windows()[3]; ep=demos.EPISODE_STEPS
for r in rows[1:]:
    s=int(r[e])%ep
    if w[0]+40<=s<=w[0]+45: r[i]=str(float(r[i])+0.06)
csv.writer(open(p,'w',newline='')).writerows(rows)"
rm -rf "$T"
echo "originals unchanged: $(sha256sum $SRC/sim_cmd.csv | cut -c1-16)…" | tee -a "$E/03_negative_controls.log"
