#!/bin/bash
# Build probes and log to evidence/v0.1/build_<name>.log. Usage: scripts/build_probes_logged.sh <probe>...
cd "$(dirname "$0")/.."
for p in "$@"; do
  bash qnx/tools/build_probes.sh "$p" > "evidence/v0.1/build_$p.log" 2>&1
  rc=$?
  echo "exit code: $rc" >> "evidence/v0.1/build_$p.log"
  cat "evidence/v0.1/build_$p.log"
done
