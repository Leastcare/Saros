#!/bin/bash
# Phase 2: build + host tests + QNX builds (-Wall -Wextra -Werror) + binary inspection + v0.1 regression.
# Usage: scripts/p2_build.sh <run-tag>   Output: evidence/v0.2/step2_build/<tag>/ (never overwritten)
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.2/step2_build/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
{ date -Is; git rev-parse --abbrev-ref HEAD; git rev-parse HEAD; gcc --version | head -1; qcc -V 2>&1 | grep default; } > "$E/00_env.txt" 2>&1
{ make -C qnx clean test; echo "exit code: $?"; } > "$E/01_host_tests.log" 2>&1
grep -E "checks|info:|FAIL|exit code" "$E/01_host_tests.log"
{ make -C qnx wire-qnx clamp-qnx ring-qnx ctrl-qnx ctrl-faultprio-qnx rec-qnx; echo "exit code: $?"; } > "$E/02_qnx_build.log" 2>&1
grep -E "qcc|rror|arning|exit code" "$E/02_qnx_build.log" | cut -c1-220
{
  for x in qnx/build/qnx/saros-ctrl qnx/build/qnx/saros-rec qnx/build/qnx/saros-ctrl-faultprio; do
    echo "=== $x"; [ -x $x ] || { echo MISSING; continue; }
    file $x; sha256sum $x; stat -c "size %s bytes" $x
    ntox86_64-readelf -lW $x | grep "program interpreter"
    ntox86_64-readelf -dW $x | grep NEEDED
    echo "undefined dynamic symbols:"; ntox86_64-nm -D --undefined-only $x | awk '{print $2}' | tr '\n' ' '; echo
    echo "forbidden (Linux-only) APIs: $(ntox86_64-nm -D --undefined-only $x | grep -c -E -w 'epoll_create|epoll_ctl|epoll_wait|eventfd|timerfd_create|signalfd|futex|sched_setaffinity|inotify_init|memfd_create')"
  done
} > "$E/03_binaries.txt" 2>&1
cat "$E/03_binaries.txt"
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests ) > "$E/04_pytest.log" 2>&1; echo "exit code: $?" >> "$E/04_pytest.log"
tail -2 "$E/04_pytest.log"
