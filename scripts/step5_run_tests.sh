#!/bin/bash
# SAROS step 5: build + run U4, U5, U6 (+ C unit tests and full regression of U1-U3, U7). Real outputs saved.
# Usage: scripts/step5_run_tests.sh <run-tag>
set -u
TAG=${1:?run tag}
cd ~/saros
E=evidence/v0.1/step5_tests/$TAG
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
mkdir -p "$E"
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
{ date -Is; gcc --version | head -1; qcc -V 2>&1 | grep default; ~/saros-venv/bin/python -c "import mujoco,numpy,hypothesis,pytest;print('mujoco',mujoco.__version__,'numpy',numpy.__version__,'hypothesis',hypothesis.__version__,'pytest',pytest.__version__)"; } > "$E/00_env.txt" 2>&1
cat "$E/00_env.txt"
echo "== build host ==" > "$E/01_build_host.log"; make -C qnx clean host-test >> "$E/01_build_host.log" 2>&1; echo "exit code: $?" >> "$E/01_build_host.log"; cat "$E/01_build_host.log"
echo "== C unit tests ==" > "$E/02_ctest.log"
./qnx/build/host/test_wire >> "$E/02_ctest.log" 2>&1; echo "test_wire exit code: $?" >> "$E/02_ctest.log"
./qnx/build/host/test_clamp >> "$E/02_ctest.log" 2>&1; echo "test_clamp exit code: $?" >> "$E/02_ctest.log"
cat "$E/02_ctest.log"
echo "== qcc portability ==" > "$E/03_build_qnx.log"
make -C qnx wire-qnx clamp-qnx >> "$E/03_build_qnx.log" 2>&1; echo "exit code: $?" >> "$E/03_build_qnx.log"
file qnx/build/qnx/*.o >> "$E/03_build_qnx.log" 2>&1; cat "$E/03_build_qnx.log"
echo "== pytest (U1-U6) ==" > "$E/04_pytest.log"
( cd host && ~/saros-venv/bin/python -m pytest -v -s -p no:cacheprovider tests ) >> "$E/04_pytest.log" 2>&1; echo "exit code: $?" >> "$E/04_pytest.log"
cat "$E/04_pytest.log"
