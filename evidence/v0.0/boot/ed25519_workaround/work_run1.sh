#!/bin/bash
# Generic runner: work_run.sh <cmdsfile> <outlog>  -> drives the working-copy VM serial console
SOCK=$HOME/logs/qnx_serial_work.sock
OUT=$HOME/logs/$2
if [ -e "$OUT" ]; then echo "ABORT: $OUT exists"; exit 40; fi
sed "s|^SOCK = .*|SOCK = \"$SOCK\"|" $HOME/logs/qnx_console.py > /tmp/qnx_console_work.py
python3 /tmp/qnx_console_work.py "$OUT" < $HOME/logs/$1
