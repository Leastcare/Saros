#!/bin/bash
# Phase 4 (read-only): which QNX runs have the controller / recorder in pidin times samples A and B?
cd ~/saros/evidence/v0.4/runs
for d in qnx_*; do
  [ -f $d/ctrl_console.log ] || continue
  a=$(awk '/--- cpu sample A/{f=1;next} /^MKRD/{f=0} f' $d/ctrl_console.log)
  b=$(awk '/--- cpu sample B/{f=1;next} /^MKRD/{f=0} f' $d/ctrl_console.log)
  printf '%-28s A: ctrl=%d rec=%d load=%d   B: ctrl=%d rec=%d load=%d\n' $d \
    $(echo "$a" | grep -c saros-ctrl) $(echo "$a" | grep -c saros-rec) $(echo "$a" | grep -c saros-load) \
    $(echo "$b" | grep -c saros-ctrl) $(echo "$b" | grep -c saros-rec) $(echo "$b" | grep -c saros-load)
done
