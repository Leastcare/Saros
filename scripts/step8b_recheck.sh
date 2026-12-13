#!/bin/bash
# Re-check two items of the step 8b integrity output (append-only correction; nothing earlier is rewritten).
cd ~/saros
F=evidence/v0.1/integrity_check_after_step8b.txt
E=evidence/v0.1/step8b_priority_fix
{
  echo
  echo "# CORRECTION appended $(date -Is):"
  echo "# The line 'packet formats unchanged: ... see git diff' was a flaw in my check: the repo has no commit yet, so"
  echo "# 'git diff --cached' compares against an empty tree and always reports a difference. Proper check: last-modified"
  echo "# times of the protected files (all must be before step 8b started, 2026-12-13 10:40 UTC):"
  for f in qnx/common/saros_wire.h qnx/common/saros_wire.c host/saros/wire.py qnx/common/saros_limits.h qnx/common/saros_clamp.h qnx/common/saros_clamp.c host/saros/limits.py host/saros/demos.py host/saros/sim_server.py; do
    m=$(stat -c %Y "$f"); echo "#   $(date -u -d @$m +%Y-%m-%dT%H:%M:%SZ)  $f  $( [ $m -lt $(date -u -d '2026-12-13T10:40:00Z' +%s) ] && echo 'unchanged in step 8b' || echo 'MODIFIED IN STEP 8B')"
  done
  echo "# deploy_attempt1 directory contents:"
  find $E/deploy_attempt1_faultprio_binary_missing -type f -printf "#   %p (%s bytes)\n"
} >> "$F"
tail -16 "$F"
git add "$F"
