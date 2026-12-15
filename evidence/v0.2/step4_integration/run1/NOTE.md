# I8 run1: NOT PERFORMED (harness failure), kept as evidence

- `scripts/p2_run.sh v02a run1`, 13 Dec 2026 ~21:25 IST.
- The guest was not running. QEMU had been started with `nohup` inside the earlier `p2_vm_up.sh` WSL call, and it did not outlive that call. `runs/console_v02a.log` ends with the last deploy command (`ls /dev/shmem` → `MKRD_4`).
- Result: `guest_ctrl_console.log` and `guest_rec_console.log` are empty; sim_server received 0 packets (0 commands, 0 states). The tool call was then interrupted by the user ("pause").
- No recorder or controller code ran, so this says nothing about v0.2 behaviour.
- Fix: keep QEMU in a persistent background process for the whole session (boot tag v02b), then rerun as run2.
