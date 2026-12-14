#!/bin/bash
# Phase 3 quick integrity check (read-only): Phase 1/2 code, formats and historical evidence unchanged vs phase2 commit.
cd ~/saros
OUT=evidence/v0.3/integrity_check_phase3.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
echo "# Phase 3 integrity check $(date -Is), branch $(git rev-parse --abbrev-ref HEAD), base $(git rev-parse HEAD)"
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do
  ( cd ~/$p && sha256sum -c --quiet SHA256SUMS ) && echo "OK   $p hashes" || echo "FAIL $p"; done
d=$(git diff --name-only HEAD -- evidence/v0.0 evidence/v0.1 evidence/v0.2 third_party docs); [ -z "$d" ] && echo "OK   evidence v0.0/v0.1/v0.2, third_party, docs unchanged" || echo "FAIL changed: $d"
d=$(git diff --name-only HEAD -- qnx host/saros/wire.py host/saros/sim_server.py host/saros/verify_run.py host/saros/verify_rec.py host/saros/qnx_run_adapter.py host/saros/demos.py host/saros/limits.py tools); [ -z "$d" ] && echo "OK   QNX code, recorder format, simulator, Phase 1/2 verifiers, tools unchanged" || echo "FAIL changed: $d"
d=$(git ls-files --deleted); [ -z "$d" ] && echo "OK   no tracked file deleted" || echo "FAIL deleted: $d"
echo "modified tracked files: $(git diff --name-only HEAD | tr '\n' ' ')"
echo "new files: $(git ls-files --others --exclude-standard | wc -l)"; git ls-files --others --exclude-standard | grep -v '^evidence/v0.3/' | sed 's/^/  /'
echo "  + evidence/v0.3: $(git ls-files --others --exclude-standard -- evidence/v0.3 | wc -l) files, $(du -sh evidence/v0.3 | cut -f1)"
} | tee "$OUT"
