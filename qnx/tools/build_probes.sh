#!/bin/bash
# Build QNX probe tools with qcc. Usage: qnx/tools/build_probes.sh  (from repo root)
set -euo pipefail
source ~/qnx800/qnxsdp-env.sh > /dev/null 2>&1
cd "$(dirname "$0")/../.."
mkdir -p qnx/build
CFLAGS="-Vgcc_ntox86_64 -std=gnu11 -O2 -Wall -Wextra -Werror"
for p in "$@"; do
  echo "\$ qcc $CFLAGS -o qnx/build/$p qnx/tools/$p.c -lsocket"
  qcc $CFLAGS -o qnx/build/$p qnx/tools/$p.c -lsocket
  file qnx/build/$p
  sha256sum qnx/build/$p
done
