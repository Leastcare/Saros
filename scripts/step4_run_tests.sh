#!/bin/bash
# SAROS step 4: build + run wire-format tests U1, U2, U3, U7. Saves real outputs under evidence/v0.1/step4_wire/.
# Usage: scripts/step4_run_tests.sh <run-tag>   (tag keeps earlier outputs; nothing is overwritten)
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step4_wire/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1

echo "== env ==" | tee "$E/00_env.txt"
{ date -Is; gcc --version | head -1; qcc -V 2>&1 | grep default; ~/saros-venv/bin/python --version; ~/saros-venv/bin/pip freeze; } >> "$E/00_env.txt" 2>&1
cat "$E/00_env.txt"

echo "== U7 build (host gcc) ==" | tee "$E/01_build_host.log"
make -C qnx clean host-test >> "$E/01_build_host.log" 2>&1; echo "exit code: $?" >> "$E/01_build_host.log"
cat "$E/01_build_host.log"

echo "== U7 run: C unit tests ==" | tee "$E/02_ctest.log"
./qnx/build/host/test_wire >> "$E/02_ctest.log" 2>&1; echo "exit code: $?" >> "$E/02_ctest.log"
cat "$E/02_ctest.log"

echo "== QNX portability: compile saros_wire.c with qcc ==" | tee "$E/03_build_qnx_wire.log"
make -C qnx wire-qnx >> "$E/03_build_qnx_wire.log" 2>&1; echo "exit code: $?" >> "$E/03_build_qnx_wire.log"
file qnx/build/qnx/saros_wire.o >> "$E/03_build_qnx_wire.log" 2>&1
cat "$E/03_build_qnx_wire.log"

echo "== U1 + U2 + U3: pytest ==" | tee "$E/04_pytest.log"
cd host && ~/saros-venv/bin/python -m pytest -v -s -p no:cacheprovider tests >> "../$E/04_pytest.log" 2>&1; echo "exit code: $?" >> "../$E/04_pytest.log"
cd ..
cat "$E/04_pytest.log"
