# ---- README checked block 1
cd ~/saros
T=step9_readme   # pick a new run tag; the scripts refuse to overwrite an existing run
make -C qnx clean test
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests )
bash scripts/run_i1.sh "$T"
# ---- README checked block 2
source ~/qnx800/qnxsdp-env.sh
make -C qnx ctrl-qnx
mkdir -p qnx/build/upload
ntox86_64-strip -o qnx/build/upload/saros-ctrl qnx/build/qnx/saros-ctrl
sha256sum qnx/build/qnx/saros-ctrl qnx/build/upload/saros-ctrl
# ---- README checked block 3
nohup bash scripts/vm_boot.sh ~/qnxvm_v01 "$T" > "runs/vm_boot_$T.out" 2>&1 &
timeout 600 bash -c "until grep -q 'Startup complete' runs/console_$T.log 2>/dev/null; do sleep 5; done"
# ---- README checked block 4
printf 'mkdir -p /data/home/root/saros\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/mkdir_$T.log"
python3 tools/qnx_serial.py put --sock "runs/serial_$T.sock" --log "runs/put_$T.log" qnx/build/upload/saros-ctrl /data/home/root/saros/saros-ctrl-v01
# ---- README checked block 5
mkdir -p "runs/$T"
( cd host && exec ~/saros-venv/bin/python -m saros.sim_server --port 50000 --duration 120 --idle-timeout 40 --out "../runs/$T/sim" > "../runs/$T/sim_server.log" 2>&1 ) &
SIM=$!
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
printf '@120 /data/home/root/saros/saros-ctrl-v01 -d 60; echo "saros-ctrl exit=$?"\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/$T/guest_console.log"
wait "$SIM"
( cd host && ~/saros-venv/bin/python -m saros.qnx_run_adapter --sim "../runs/$T/sim" --guest-summary "../runs/$T/guest_console.log" --out "../runs/$T/ctrl" )
( cd host && ~/saros-venv/bin/python -m saros.verify_run --sim "../runs/$T/sim" --ctrl "../runs/$T/ctrl" --label "QNX saros-ctrl in QEMU (TCG) vs MuJoCo SO-101, 100 Hz, 60 s, $T" --out "../runs/$T/verify_report" )
# ---- README checked block 6
printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/sync_$T.log"
kill -TERM "$(cat "runs/qemu_$T.pid")"
