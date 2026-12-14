#!/bin/bash
# Phase 4: correctness post-processing for one benchmark run directory (both platforms):
#   qnx_run_adapter cross-check + verify_run P1-P6 (packet-derived log); if a recorder file exists: verify_rec R1-R8
#   (independent vs simulator logs) + v0.3 quality reports. Usage: scripts/p4_post.sh <run dir> <ctrl console log>
#   [<rec console log> <rec file>]
set -u
D=$1; CC=$2; RC=${3:-}; RF=${4:-}
PY=~/saros-venv/bin/python
cd ~/saros/host
$PY -m saros.qnx_run_adapter --sim "../$D/sim" --guest-summary "../$CC" --out "../$D/pkt" > "../$D/crosscheck.log" 2>&1
echo "crosscheck=$?" > "../$D/post_status.txt"
$PY -m saros.verify_run --sim "../$D/sim" --ctrl "../$D/pkt" --label "$D (packet-derived ctrl log)" --out "../$D/verify_run" > /dev/null 2>&1
echo "verify_run=$?" >> "../$D/post_status.txt"
if [ -n "$RF" ] && [ -f "../$RF" ]; then
  $PY -m saros.verify_rec --rec "../$RF" --sim "../$D/sim" --ctrl-console "../$CC" --rec-console "../$RC" --out "../$D/rec" --label "$D" > /dev/null 2>&1
  echo "verify_rec=$?" >> "../$D/post_status.txt"
  $PY -m saros.quality --rec "../$RF" --out "../$D/quality" --verify-rec-json "../$D/rec_verify_rec.json" > "../$D/quality.log" 2>&1
  echo "quality=$?" >> "../$D/post_status.txt"
fi
tr '\n' ' ' < "../$D/post_status.txt"; echo
