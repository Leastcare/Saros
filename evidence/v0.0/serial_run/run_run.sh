#!/bin/bash
# Runner for the serial-run VM: run_run.sh <cmdsfile> <outlog>
SOCK=$HOME/logs/qnx_serial_run.sock
OUT=$HOME/logs/$2
[ -e "$OUT" ] && { echo "ABORT: $OUT exists"; exit 40; }
sed "s|^SOCK = .*|SOCK = \"$SOCK\"|" $HOME/logs/qnx_console.py > /tmp/qnx_console_run.py
python3 /tmp/qnx_console_run.py "$OUT" < $HOME/logs/$1
