#!/bin/bash
# saros-rec was missing on the guest disk after the unsynced VM stop (run1); re-upload with SHA-256 check, then sync.
set -u
cd ~/saros
E=evidence/v0.2/step3_deploy/v02b_reverify
S=runs/serial_v02b.sock
python3 tools/qnx_serial.py put --sock $S --log $E/put_rec_again.log qnx/build/upload/saros-rec /data/home/root/saros/saros-rec | tail -1
printf 'sync; sync; ls -l /data/home/root/saros/saros-rec /data/home/root/saros/saros-ctrl-v02\n' | python3 tools/qnx_serial.py run --sock $S --log $E/sync.log | grep -E 'saros-(rec|ctrl)'
echo "saros-rec was missing after the unsynced VM stop (it was written last and not flushed); re-uploaded above, then sync" >> $E/result.txt
