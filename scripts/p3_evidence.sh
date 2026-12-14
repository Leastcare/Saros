#!/bin/bash
# Phase 3 evidence: regressions (C, host pytest, LeRobot pytest), sample exports of real recordings + a corrupted
# copy, LeRobot-load validation logs. Usage: scripts/p3_evidence.sh <run-tag>   Output: evidence/v0.3/step2_tests/<tag>/,
# evidence/v0.3/step3_export/<tag>/  (never overwritten). Sources in evidence/v0.2 are read only.
set -u
TAG=${1:?run tag}
cd ~/saros
T=evidence/v0.3/step2_tests/$TAG; X=evidence/v0.3/step3_export/$TAG
for d in $T $X; do [ -e "$d" ] && { echo "ABORT: $d exists"; exit 1; }; done
mkdir -p $T $X/inputs
F='Map:|torchcodec|Could not load'
{ date -Is; git rev-parse --abbrev-ref HEAD; git rev-parse HEAD; ~/saros-venv/bin/python -c "import numpy;print('saros-venv numpy',numpy.__version__)"
  ~/lerobot-venv/bin/python -c "import lerobot,torch,pyarrow,numpy;print('lerobot-venv lerobot',lerobot.__version__,'torch',torch.__version__,'pyarrow',pyarrow.__version__,'numpy',numpy.__version__)" 2>&1 | grep -v -E "$F"; } > $T/00_env.txt
cat $T/00_env.txt
{ make -C qnx clean test; echo "exit code: $?"; } > $T/01_c_tests.log 2>&1; grep -E "checks|exit code" $T/01_c_tests.log
( cd host && ~/saros-venv/bin/python -m pytest -v -p no:cacheprovider tests ) > $T/02_pytest_host.log 2>&1; echo "exit code: $?" >> $T/02_pytest_host.log; tail -2 $T/02_pytest_host.log
( PYTHONPATH=host ~/lerobot-venv/bin/python -m pytest -v -s -p no:cacheprovider host/tests_lerobot 2>&1 | grep -v -E "$F" ) > $T/03_pytest_lerobot.log; echo "exit code: ${PIPESTATUS[0]}" >> $T/03_pytest_lerobot.log; tail -2 $T/03_pytest_lerobot.log
# sample exports
SRC=evidence/v0.2/step4_integration
python3 tools/rec_tamper.py bitflip $SRC/run2/rec_run2.bin $X/inputs/rec_run2_bitflip.bin > /dev/null
sha256sum $SRC/run2/rec_run2.bin $SRC/run3_stall/rec_run3_stall.bin $X/inputs/rec_run2_bitflip.bin > $X/inputs/SHA256SUMS_inputs.txt
for case in "run2:$SRC/run2/rec_run2.bin:$SRC/run2/rec_verify_rec.json" "run3_stall:$SRC/run3_stall/rec_run3_stall.bin:$SRC/run3_stall/rec_verify_rec.json" "corrupt_bitflip:$X/inputs/rec_run2_bitflip.bin:"; do
  IFS=: read name rec vr <<< "$case"
  args=(--rec "$rec" --out "$X/$name")
  [ -n "$vr" ] && args+=(--verify-rec-json "$vr")
  ( PYTHONPATH=host ~/lerobot-venv/bin/python -m saros.export_lerobot "${args[@]}" 2>&1 | grep -v -E "$F" ) > $X/${name}_export.log
  echo "$name export exit ${PIPESTATUS[0]}: $(tail -1 $X/${name}_export.log)"
  for w in accepted rejected; do
    [ -d "$X/$name/$w" ] || continue
    ( PYTHONPATH=host ~/lerobot-venv/bin/python -m saros.validate_lerobot --export "$X/$name" --which $w --out "$X/${name}_validate_$w.json" 2>&1 | grep -v -E "$F" ) > "$X/${name}_validate_$w.log"
    echo "  $w: $(tail -1 $X/${name}_validate_$w.log); $(grep V3_counts $X/${name}_validate_$w.log | cut -c1-120)"
  done
done
sha256sum $SRC/run2/rec_run2.bin $SRC/run3_stall/rec_run3_stall.bin | diff - <(head -2 $X/inputs/SHA256SUMS_inputs.txt) > /dev/null && echo "inputs unchanged after export"
du -sh $X | cut -f1
