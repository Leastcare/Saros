#!/bin/bash
# Re-verify the UNCHANGED I1 run1 data with verify_run v2 (stronger P3). New report files; run1 data not modified.
set -u
cd ~/saros/host
R=../evidence/v0.1/step6_i1/run1
sha256sum $R/sim_cmd.csv $R/sim_state.csv $R/ctrl_ctrl.csv | tee $R/data_SHA256SUMS_before_reverify.txt
~/saros-venv/bin/python -m saros.verify_run --sim $R/sim --ctrl $R/ctrl --label "I1 host-only run1, re-verified with verify_run v2 (two-sided pairing)" --out $R/verify_report_v2
echo "verify_run v2 exit code: $?" | tee $R/verify_v2_exit_code.txt
sha256sum -c $R/data_SHA256SUMS_before_reverify.txt
