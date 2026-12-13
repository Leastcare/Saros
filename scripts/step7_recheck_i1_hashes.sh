#!/bin/bash
# Re-check the step 6 I1 run1 data hashes from the directory the checksum paths are relative to (host/),
# and append a correction to the step 7 integrity file (append only; nothing earlier is rewritten).
set -u
cd ~/saros
F=evidence/v0.1/integrity_check_after_step7.txt
echo "--- what the step7_finish check saw (run from the repo root):"
sha256sum -c evidence/v0.1/step6_i1/run1/data_SHA256SUMS_before_reverify.txt 2>&1 | head -4
echo "--- correct check (from host/):"
( cd host && sha256sum -c ../evidence/v0.1/step6_i1/run1/data_SHA256SUMS_before_reverify.txt ) 2>&1 | tee /tmp/recheck.txt
{
  echo
  echo "# CORRECTION appended $(date -Is):"
  echo "# The line 'step 6 I1 run1/run2 data unchanged: 3 mismatching lines' above was a path error in my check:"
  echo "# the checksum file's paths are relative to host/, but the check ran from the repo root, so the files were not found."
  echo "# Re-run from host/:"
  cat /tmp/recheck.txt
} >> "$F"
git add "$F"
echo "--- tail of $F:"; tail -7 "$F"
