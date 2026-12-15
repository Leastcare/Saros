#!/bin/bash
# Phase 4 integrity check (read-only): Phase 1-3 code, formats, historical evidence unchanged vs the phase3 commit;
# the run-max range quoted in REPORT/README/INDEX matches per_run.json.
cd ~/saros
OUT=evidence/v0.4/integrity_check_phase4.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
echo "# Phase 4 integrity check $(date -Is), branch $(git rev-parse --abbrev-ref HEAD), base $(git rev-parse HEAD)"
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do
  ( cd ~/$p && sha256sum -c --quiet SHA256SUMS ) && echo "OK   $p hashes" || echo "FAIL $p"; done
d=$(git diff --name-only HEAD -- evidence/v0.0 evidence/v0.1 evidence/v0.2 evidence/v0.3 third_party docs); [ -z "$d" ] && echo "OK   evidence v0.0-v0.3, third_party, docs unchanged" || echo "FAIL changed: $d"
d=$(git diff --name-only HEAD -- qnx/common qnx/ctrl qnx/rec qnx/tests host/saros/wire.py host/saros/sim_server.py host/saros/verify_run.py host/saros/verify_rec.py host/saros/qnx_run_adapter.py host/saros/demos.py host/saros/limits.py host/saros/fake_ctrl.py host/saros/recfile.py host/saros/quality.py host/saros/export_lerobot.py host/saros/validate_lerobot.py tools host/tests host/tests_lerobot)
[ -z "$d" ] && echo "OK   Phase 1-3 code, packet/recorder formats, controller, recorder, verifiers, tests unchanged" || echo "FAIL changed: $d"
d=$(git ls-files --deleted); [ -z "$d" ] && echo "OK   no tracked file deleted" || echo "FAIL deleted: $d"
echo "modified tracked files: $(git diff --name-only HEAD | tr '\n' ' ')"
echo "new files outside evidence/v0.4:"; git ls-files --others --exclude-standard | grep -v '^evidence/v0.4/' | sed 's/^/  /'
echo "evidence/v0.4: $(git ls-files --others --exclude-standard -- evidence/v0.4 | wc -l) files, $(du -sh evidence/v0.4 | cut -f1)"
~/bench-venv/bin/python -c "
import json; r=json.load(open('evidence/v0.4/analysis/per_run.json'))['runs']; m=sorted((x['period_max_ms'],x['run_id']) for x in r)
print('run max range: %.2f (%s) .. %.2f (%s); runs %d' % (m[0][0], m[0][1], m[-1][0], m[-1][1], len(r)))"
} | tee "$OUT"
