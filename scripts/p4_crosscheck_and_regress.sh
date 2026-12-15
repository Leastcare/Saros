#!/bin/bash
# Phase 4: (1) cross-check the analysis against each controller's OWN exit-summary timing (independent computation on
# the same clock), (2) Phase 1-3 regression tests. Output: evidence/v0.4/analysis/crosscheck_vs_ctrl_summary.txt,
# evidence/v0.4/regression/
set -u
cd ~/saros
R=evidence/v0.4/regression
[ -e $R ] && { echo "ABORT: $R exists"; exit 1; }
mkdir -p $R
~/bench-venv/bin/python - <<'EOF' | tee evidence/v0.4/analysis/crosscheck_vs_ctrl_summary.txt
import json, re
runs = json.load(open("evidence/v0.4/analysis/per_run.json"))["runs"]
print("# analysis (sim_cmd.csv t_cycle_ns, consecutive action cycles) vs controller exit summary (all cycles incl. the first HELLO cycle)")
ok = 0
for m in runs:
    txt = open("evidence/v0.4/runs/%s/ctrl_console.log" % m["run_id"], errors="replace").read()
    s = re.search(r"period_ms min=([0-9.]+) mean=([0-9.]+) max=([0-9.]+)", txt[txt.rfind("saros-ctrl summary"):])
    mn, me, mx = map(float, s.groups())
    good = abs(mx - m["period_max_ms"]) < 0.002 and abs(me - m["period_mean_ms"]) < 0.001
    ok += good
    print("%-26s max summary %.3f analysis %.3f | mean summary %.4f analysis %.4f | min summary %.3f analysis %.3f | %s" % (
        m["run_id"], mx, m["period_max_ms"], me, m["period_mean_ms"], mn, m["period_min_ms"], "MATCH" if good else "DIFF"))
print("max and mean agree in %d/%d runs (min may differ: the summary includes the HELLO-to-first-action period)" % (ok, len(runs)))
EOF
{ make -C qnx clean test; echo "exit code: $?"; } > $R/01_c_tests.log 2>&1; grep -E "checks|exit code" $R/01_c_tests.log
make -C qnx bench-host > /dev/null 2>&1 && echo "bench-host rebuilt (libsaros_ring.so, saros-load)"
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests ) > $R/02_pytest_host.log 2>&1; echo "exit code: $?" >> $R/02_pytest_host.log; tail -2 $R/02_pytest_host.log
( PYTHONPATH=host ~/lerobot-venv/bin/python -m pytest -q -p no:cacheprovider host/tests_lerobot 2>&1 | grep -v -E 'Map:|torchcodec|Could not load' ) > $R/03_pytest_lerobot.log; echo "exit code: ${PIPESTATUS[0]}" >> $R/03_pytest_lerobot.log; tail -2 $R/03_pytest_lerobot.log
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
{ make -C qnx ctrl-qnx rec-qnx load-qnx; sha256sum qnx/build/qnx/saros-ctrl qnx/build/qnx/saros-rec; echo "exit code: $?"; } > $R/04_qnx_build.log 2>&1
grep -E "^[0-9a-f]{64}|exit code" $R/04_qnx_build.log
echo "expected (Phase 2 build, deployed as stripped saros-ctrl-v02 / saros-rec): 91b9b486...d094 / c59834b1...112c"
