#!/bin/bash
# Priority fix: rebuild saros-ctrl (+ test-only negative-control build) with -Werror, inspect, run all regressions.
# Usage: scripts/step8b_build.sh <run-tag>
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step8b_priority_fix/build_$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
B=qnx/build/qnx/saros-ctrl; BF=qnx/build/qnx/saros-ctrl-faultprio
echo "previous (step 7/8) saros-ctrl sha256: $(sha256sum $B 2>/dev/null | cut -d' ' -f1)" | tee "$E/00_previous.txt"
{ date -Is; rm -f $B $BF; make -C qnx ctrl-qnx ctrl-faultprio-qnx; echo "exit code: $?"; } > "$E/01_build.log" 2>&1
cat "$E/01_build.log"
[ -x $B ] && [ -x $BF ] || { echo "BUILD FAILED"; exit 1; }
{
  for x in $B $BF; do
    echo "=== $x"; file $x; sha256sum $x; stat -c "size %s bytes" $x
    ntox86_64-readelf -lW $x | grep "program interpreter"
    ntox86_64-readelf -dW $x | grep NEEDED
    echo "forbidden APIs: $(ntox86_64-nm -D --undefined-only $x | grep -c -E -w 'epoll_create|epoll_ctl|epoll_wait|timerfd_create|signalfd|sched_setaffinity|ClockPeriod|ClockPeriod_r')"
    echo "TEST-ONLY banner string present: $(ntox86_64-strings $x | grep -c 'TEST-ONLY BUILD')"
  done
  echo "=== new priority strings in the normal build"
  ntox86_64-strings $B | grep -E "PRIORITY CHECK FAILED|start-up scheduling check|checks_passed"
} > "$E/02_binary.txt" 2>&1
cat "$E/02_binary.txt"
{ make -C qnx clean host-test > /dev/null 2>&1 && echo "host build ok"; ./qnx/build/host/test_wire; echo "exit $?"; ./qnx/build/host/test_clamp; echo "exit $?"
  make -C qnx wire-qnx clamp-qnx ctrl-qnx 2>&1 | grep -E "qcc|rror"; echo "qcc exit ${PIPESTATUS[0]}"
  echo "saros-ctrl after clean rebuild: $(sha256sum $B | cut -d' ' -f1)"; } > "$E/03_ctest.log" 2>&1
cat "$E/03_ctest.log"
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests ) > "$E/04_pytest.log" 2>&1; echo "exit code: $?" >> "$E/04_pytest.log"
tail -2 "$E/04_pytest.log"
bash scripts/run_i1.sh "after_step8b_$TAG" 2>&1 | grep -E "exit code|Overall|\| P[1-6]" > "$E/05_i1.log"
cat "$E/05_i1.log"
