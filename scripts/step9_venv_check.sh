#!/bin/bash
# Step 9: check the README venv instructions by installing host/requirements.txt into a NEW scratch venv
# (~/logs/step9_venv_fresh; the working ~/saros-venv is not touched), comparing installed versions with the
# pins, and running the full pytest suite with that venv. Output: evidence/v0.1/step9_final/venv_fresh_install/
set -u
cd ~/saros
E=evidence/v0.1/step9_final/venv_fresh_install
V=~/logs/step9_venv_fresh
[ -e "$E" ] && { echo "ABORT: $E exists"; exit 1; }
[ -e "$V" ] && { echo "ABORT: $V exists"; exit 1; }
mkdir -p "$E"
{ date -Is; python3 --version; echo "venv: $V (scratch; README path is ~/saros-venv)"; } > "$E/00_env.txt"
python3 -m venv "$V" > "$E/01_venv.log" 2>&1; echo "exit code: $?" >> "$E/01_venv.log"
"$V/bin/pip" install -r host/requirements.txt > "$E/02_pip_install.log" 2>&1; echo "exit code: $?" >> "$E/02_pip_install.log"
tail -3 "$E/02_pip_install.log"
"$V/bin/pip" list --format=freeze 2>/dev/null | sort > "$E/03_installed.txt"
sort host/requirements.txt > /tmp/step9_req_sorted.txt
if diff /tmp/step9_req_sorted.txt "$E/03_installed.txt" > "$E/04_diff_vs_requirements.txt"; then
  echo "installed set == host/requirements.txt (exact)" | tee -a "$E/04_diff_vs_requirements.txt"
else
  echo "installed set differs from host/requirements.txt (see diff above)" | tee -a "$E/04_diff_vs_requirements.txt"
fi
make -C qnx host-test > /dev/null 2>&1 || echo "host-test build failed" | tee -a "$E/05_pytest.log"
( cd host && "$V/bin/python" -m pytest -q -p no:cacheprovider tests ) >> "$E/05_pytest.log" 2>&1; echo "exit code: $?" >> "$E/05_pytest.log"
tail -3 "$E/05_pytest.log"
