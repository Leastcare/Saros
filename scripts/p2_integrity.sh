#!/bin/bash
# Phase 2 quick integrity check (read-only): pristine VM images, historical evidence (v0.0, v0.1) and vendored model
# unchanged vs the v0.1 commit; list everything changed on phase2-recorder. Output: evidence/v0.2/integrity_check_phase2.txt
cd ~/saros
OUT=evidence/v0.2/integrity_check_phase2.txt
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 1; }
{
echo "# Phase 2 integrity check $(date -Is), branch $(git rev-parse --abbrev-ref HEAD), base $(git rev-parse HEAD)"
for p in qnxvm_pristine qnxvm_boot2_preserved qnxvm_ed25519_preserved qnxvm_serialrun_preserved; do
  ( cd ~/$p && sha256sum -c --quiet SHA256SUMS ) && echo "OK   $p hashes" || echo "FAIL $p"; done
d=$(git diff --name-only HEAD -- evidence/v0.0 evidence/v0.1 third_party docs/spec docs/context_root_legacy); [ -z "$d" ] && echo "OK   evidence/v0.0, evidence/v0.1, third_party, copied docs unchanged vs HEAD" || echo "FAIL changed: $d"
d=$(git ls-files --deleted); [ -z "$d" ] && echo "OK   no tracked file deleted" || echo "FAIL deleted: $d"
d=$(git diff --name-only HEAD -- qnx/common/saros_wire.h qnx/common/saros_wire.c host/saros/wire.py qnx/common/saros_limits.h qnx/common/saros_clamp.c qnx/common/saros_clamp.h host/saros/sim_server.py host/saros/verify_run.py host/saros/qnx_run_adapter.py); [ -z "$d" ] && echo "OK   packet formats, limits, filter, simulator, verify_run, adapter unchanged" || echo "FAIL changed: $d"
echo "modified tracked files:"; git diff --name-only HEAD | sed 's/^/  /'
echo "new files: $(git ls-files --others --exclude-standard | wc -l)"; git ls-files --others --exclude-standard | grep -v '^evidence/v0.2/' | sed 's/^/  /'
echo "  + evidence/v0.2: $(git ls-files --others --exclude-standard -- evidence/v0.2 | wc -l) files"
echo "qemu running: $(pgrep -c -f qemu-system-x86_64 || true); commits on branch beyond main: $(git rev-list --count main..HEAD)"
} | tee "$OUT"
