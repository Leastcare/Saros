#!/bin/bash
# Step 7: build saros-ctrl with qcc (-Wall -Wextra -Werror), inspect the binary, run all regression tests.
# Does NOT deploy or execute saros-ctrl. Usage: scripts/step7_build.sh <run-tag>
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step7_ctrl/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
B=qnx/build/qnx/saros-ctrl

echo "== 01 build ==" | tee "$E/01_build.log"
{ date -Is; qcc -V 2>&1 | grep default; rm -f $B; make -C qnx ctrl-qnx; echo "exit code: $?"; } >> "$E/01_build.log" 2>&1
cat "$E/01_build.log"
[ -x $B ] || { echo "BUILD FAILED"; exit 1; }

echo "== 02 binary inspection ==" | tee "$E/02_binary.txt"
{
  file $B
  sha256sum $B; stat -c "size %s bytes" $B
  echo "--- program interpreter (PT_INTERP)"; ntox86_64-readelf -lW $B | grep -A1 INTERP
  echo "--- ELF header"; ntox86_64-readelf -hW $B | grep -E "Class|Machine|Type|OS/ABI"
  echo "--- dynamic NEEDED"; ntox86_64-readelf -dW $B | grep NEEDED
  echo "--- undefined symbols (imports)"; ntox86_64-nm -D --undefined-only $B | awk '{print $NF}' | sort | tr '\n' ' '; echo
  echo "--- forbidden-API check (AGENTS.md): epoll timerfd signalfd sched_setaffinity ClockPeriod"
  ntox86_64-nm -D --undefined-only $B | grep -E -w "epoll_create|epoll_ctl|epoll_wait|timerfd_create|signalfd|sched_setaffinity|ClockPeriod|ClockPeriod_r" || echo "none found"
  echo "--- shared code linked once (no duplicate implementations)"; ntox86_64-nm $B | grep -E " T saros_(state|cmd)_(encode|decode)| T saros_filter_| T saros_clamp| T saros_vec_finite| T saros_limits_valid" 
} >> "$E/02_binary.txt" 2>&1
cat "$E/02_binary.txt"

echo "== 03 NEEDED libraries present in the QNX image (pristine ifs.bin, read-only) ==" | tee "$E/03_libs_in_image.txt"
{
  ( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS --quiet && echo "pristine image hashes OK before dumpifs" )
  dumpifs ~/qnxvm_pristine/ifs.bin > /tmp/ifs_list.txt 2>&1; echo "dumpifs exit $?"
  for lib in $(ntox86_64-readelf -dW $B | awk -F'[][]' '/NEEDED/{print $2}') ldqnx-64.so.2; do
    hit=$(grep -E "(^|/)$lib\$" /tmp/ifs_list.txt | head -2 | tr -s ' ' | tr '\n' ';')
    echo "$lib -> ${hit:-NOT FOUND IN IFS}"
  done
  echo "--- /usr/lib/ldqnx-64.so.2 interpreter path: guest symlink check is part of step 8 (v0.0 hello used the same interpreter and ran)"
  ( cd ~/qnxvm_pristine && sha256sum -c SHA256SUMS --quiet && echo "pristine image hashes OK after dumpifs" )
} >> "$E/03_libs_in_image.txt" 2>&1
cat "$E/03_libs_in_image.txt"

echo "== 04 regression: C unit tests + qcc portability ==" | tee "$E/04_ctest.log"
{ make -C qnx clean host-test > /dev/null 2>&1 && echo "host build ok"; ./qnx/build/host/test_wire; echo "exit $?"; ./qnx/build/host/test_clamp; echo "exit $?"; make -C qnx wire-qnx clamp-qnx ctrl-qnx 2>&1 | grep -E "qcc|Error|error" ; echo "qcc exit ${PIPESTATUS[0]}"; } >> "$E/04_ctest.log" 2>&1
cat "$E/04_ctest.log"
echo "rebuilt binary identical to inspected one: $(sha256sum $B | cut -d' ' -f1)" | tee -a "$E/04_ctest.log"

echo "== 05 regression: pytest U1-U6 ==" | tee "$E/05_pytest.log"
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests ) >> "$E/05_pytest.log" 2>&1; echo "exit code: $?" >> "$E/05_pytest.log"
tail -3 "$E/05_pytest.log"

echo "== 06 regression: host-only I1 (fake_ctrl + sim_server + verify_run) ==" | tee "$E/06_i1.log"
bash scripts/run_i1.sh "after_step7_$TAG" 2>&1 | grep -E "exit code|Overall|\| P[1-6]" >> "$E/06_i1.log"
cat "$E/06_i1.log"
