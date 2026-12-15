#!/bin/bash
# Phase 4: run one repeat of the 4-configuration matrix for one platform, in a rotated order.
# Usage: scripts/p4_matrix.sh <qnx|py> <rep 1..3> [vm-tag]   (rep r starts at configuration r: Latin rotation)
set -u
PLAT=${1:?qnx|py}; R=${2:?rep}; VT=${3:-v04a}
cd ~/saros
CFG=("c1:norec:noload" "c2:rec:noload" "c3:norec:load" "c4:rec:load")
for i in 0 1 2 3; do
  j=$(( (i + R - 1) % 4 ))
  IFS=: read c rec load <<< "${CFG[$j]}"
  ID=${PLAT}_${c}_${rec}_${load}_r$R
  echo "=== $(date -Is) $ID"
  if [ "$PLAT" = qnx ]; then bash scripts/p4_qnx_run.sh $VT $ID $rec $load 60; else bash scripts/p4_py_run.sh $ID $rec $load 60; fi
  echo "$(date -Is) $ID rc=$?" >> evidence/v0.4/runs/run_order.log
done
