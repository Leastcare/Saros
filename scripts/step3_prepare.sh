#!/bin/bash
set -euo pipefail
cd ~/saros
mv host/tools_udp_echo.py tools/udp_echo.py
python3 -m py_compile tools/udp_echo.py tools/qnx_serial.py && echo "python syntax ok"
bash scripts/build_probes_logged.sh udp_probe
bash scripts/vm_prepare_v01.sh
ss -lun | grep -E ':5000[01]\b' && echo "PORT IN USE" || echo "UDP ports 50000/50001 free"
ss -ltn | grep -E ':2222\b' && echo "2222 IN USE" || echo "TCP 2222 free"
pgrep -a qemu || echo "no qemu running"
