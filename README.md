# SAROS

**QNX-based real-time robotic control and synchronized data recording.**

*Every Cycle. Every Action. Accounted For.*

SAROS runs a fixed-rate robot controller on **QNX 8.0** (in QEMU x86_64). The controller drives a simulated **SO-101** robot arm in **MuJoCo** on an Ubuntu 24.04 host over UDP. Later phases add a separate QNX recorder that captures every control cycle's action and observation, paired exactly by simulator step id, and host tools that export a LeRobot dataset with a quality record per episode.

> Formerly developed under the working name "Demo Recorder". The original planning documents are kept unchanged in `docs/context/` and `docs/spec/`.

## Status

| Phase | Scope | Status |
|---|---|---|
| v0.0 | QNX 8.0 boots in QEMU; qcc Hello World runs in the guest | **Achieved for boot and program execution.** SSH unresolved; the serial console is used instead. See `evidence/v0.0/INDEX.md` |
| v0.1 | MuJoCo SO-101 ↔ QNX `saros-ctrl` over UDP; scripted trajectory | **Done (Phase 1, steps 1–9).** Not yet committed. See `evidence/v0.1/INDEX.md` |
| v0.2 | QNX recorder (shared-memory ring + pulses) | **Implemented and tested in the QNX guest** (branch `phase2-recorder`, not yet committed). See `evidence/v0.2/INDEX.md` |
| v0.3 | LeRobot export, quality records, filter | **Implemented and tested** (branch `phase3-dataset`, not yet committed). See `evidence/v0.3/INDEX.md` |
| v0.4 | Comparison against a Linux/Python recorder under load | **Benchmark run and analysed** (branch `phase4-benchmark`, not yet committed). See `evidence/v0.4/REPORT.md` |
| v0.5 | Documentation, codelab, video | Not started |

## How control works (v0.1)

- **Scripted targets originate on the host.** `host/saros/demos.py` produces joint-space targets indexed by simulator step. The simulator sends each target to QNX inside the state packet.
- **QNX clamps and sends the commands.** `saros-ctrl` runs a periodic timer-pulse loop at 100 Hz (default). Each cycle it reads the newest state packet, clamps the target to the SO-101 joint limits, and sends the command back with the cycle number and the simulator step it was computed from.
- The simulator advances only when a valid command arrives (lockstep).

## Target platform and toolchain

| Item | Value |
|---|---|
| QNX | QNX SDP 8.0 (QNX Everywhere, non-commercial licence) |
| Target | QEMU x86_64 guest built with `mkqnximage --type=qemu --arch=x86_64` |
| Toolchain | `qcc -Vgcc_ntox86_64` (GCC 12.2.0) |
| Host | Windows 11 + WSL2, Ubuntu 24.04.5 LTS |
| Emulator | QEMU 8.2.2, TCG software emulation (no KVM) |

## Build and run (v0.1)

These instructions describe the setup SAROS v0.1 was verified on: one Windows 11 machine with WSL2 `Ubuntu-24.04`. Other hosts have not been tested. The scripts are not marked executable, so run them with `bash`. They assume these fixed paths: repository `~/saros`, QNX SDP `~/qnx800`, Python venv `~/saros-venv`, VM working copy `~/qnxvm_v01`. Every command runs inside the `Ubuntu-24.04` WSL distro as an ordinary user. Only `apt` needs sudo.

The blocks marked "checked in step 9" were extracted from this file and run unchanged on 13 Dec 2026, apart from the run tag (`T=demo1` was replaced by `T=step9_readme`). The output is in `evidence/v0.1/step9_final/readme_check_attempt2/`. Attempt 1 failed on a README error: the scripts were called without `bash`. That error is fixed; see `evidence/v0.1/step9_final/readme_check/NOTE.md`. The one-time setup blocks repeat the commands used in v0.0 and steps 4–5. They were not re-run in step 9; their original logs are referenced.

### 1. One-time prerequisites

| Item | Version used | How it was installed | Evidence |
|---|---|---|---|
| Windows 11 + WSL2 distro `Ubuntu-24.04` | Ubuntu 24.04.5 LTS, 3.5 GB RAM in WSL | Existing | `evidence/v0.0/INDEX.md` |
| Host packages | QEMU 8.2.2, gcc 13.3.0, make 4.3, git 2.43.0, Python 3.12.3 | `sudo apt install qemu-system-x86 bridge-utils build-essential python3-venv python3-pip git` (bridge-utils is installed but not used) | `evidence/v0.0/install_logs/apt_install.log` |
| `libsecret-1-0` | 0.21.4-1build3 | `sudo apt install libsecret-1-0` (needed by the QNX Software Center credential plugin) | `evidence/v0.0/install_logs/apt_libsecret.log` |
| QNX SDP 8.0 | Installed to `~/qnx800` with QNX Software Center 2.0.4 (GUI) | Needs a myQNX account and a free non-commercial licence | `evidence/v0.0/INDEX.md` |
| Python packages | mujoco 4.1.0, numpy 2.5.5, pytest 9.2.0, hypothesis 6.173.2 | Pinned in `host/requirements.txt` (block below) | `evidence/v0.1/step5_model/`, `evidence/v0.1/step9_final/venv_fresh_install/` |

Python venv. This exact install was repeated into a fresh scratch venv in step 9, and the full pytest suite passed with it:

```bash
python3 -m venv ~/saros-venv
~/saros-venv/bin/pip install -r ~/saros/host/requirements.txt
```

QNX image (v0.0, `evidence/v0.0/image_build/stage2_build.sh`). This creates `~/qnxvm` and an SSH key, although SSH does not work in this setup (see Known limitations):

```bash
mkdir ~/qnxvm && cd ~/qnxvm
source ~/qnx800/qnxsdp-env.sh
mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub --hostname=qnxdr --ram=1G --cpu=2 --noprompt --build
```

Pristine copy (v0.0, `evidence/v0.0/boot/stage3_prep.sh`) and the v0.1 working copy. `vm_prepare_v01.sh` checks the pristine hashes and refuses to overwrite an existing `~/qnxvm_v01`. The pristine copy is only read, never booted:

```bash
mkdir ~/qnxvm_pristine
cp -p ~/qnxvm/output/ifs.bin ~/qnxvm/output/disk-qemu ~/qnxvm/output/disk-qemu.vmdk ~/qnxvm_pristine/
( cd ~/qnxvm_pristine && sha256sum ifs.bin disk-qemu disk-qemu.vmdk > SHA256SUMS )
bash ~/saros/scripts/vm_prepare_v01.sh
```

### 2. Host build, unit tests and the host-only loop test (I1)

<!-- readme-check -->
```bash
cd ~/saros
T=demo1   # pick a new run tag; the scripts refuse to overwrite an existing run
make -C qnx clean test
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests )
bash scripts/run_i1.sh "$T"
```

Expected results:
- `test_wire`: 2502/2502 checks pass. `test_clamp`: 161/161 pass.
- pytest: `34 passed`.
- `run_i1.sh` runs the MuJoCo simulator against `fake_ctrl.py`, a host Python controller that uses the same C filter, at 100 Hz for 60 s. It writes `evidence/v0.1/step6_i1/<tag>/` and should end with `Overall: PASS` and `verify_run exit code: 0`.

### 3. Build `saros-ctrl` for QNX

<!-- readme-check -->
```bash
source ~/qnx800/qnxsdp-env.sh
make -C qnx ctrl-qnx
mkdir -p qnx/build/upload
ntox86_64-strip -o qnx/build/upload/saros-ctrl qnx/build/qnx/saros-ctrl
sha256sum qnx/build/qnx/saros-ctrl qnx/build/upload/saros-ctrl
```

With the v0.1 sources this build reproduced `d1328d38…0da4` (unstripped) and `99c695e6…2355` (stripped), the binaries tested in step 8b. The build uses `-Wall -Wextra -Werror` and links `-lsocket -lm`. `-lm` is required because QNX `isfinite()` calls `__isfinitef` in `libm.so.3`.

### 4. Boot the QNX guest

<!-- readme-check -->
```bash
nohup bash scripts/vm_boot.sh ~/qnxvm_v01 "$T" > "runs/vm_boot_$T.out" 2>&1 &
timeout 600 bash -c "until grep -q 'Startup complete' runs/console_$T.log 2>/dev/null; do sleep 5; done"
```

`vm_boot.sh` runs QEMU 8.2.2 with TCG `--cpu max`, 2 vCPUs, 1 GB RAM and user-mode networking, and puts the serial console on a Unix socket, `runs/serial_<tag>.sock` (mode 600). The guest reaches the host as `10.0.2.2`. The script refuses to start if another QEMU is running.

### 5. Deploy over the serial console

<!-- readme-check -->
```bash
printf 'mkdir -p /data/home/root/saros\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/mkdir_$T.log"
python3 tools/qnx_serial.py put --sock "runs/serial_$T.sock" --log "runs/put_$T.log" qnx/build/upload/saros-ctrl /data/home/root/saros/saros-ctrl-v01
```

`put` uploads the file as base64, then checks its SHA-256 inside the guest with `openssl dgst -sha256`. It exits non-zero unless the output ends with `MATCH`.

### 6. Run QNX `saros-ctrl` against the MuJoCo SO-101 (I5)

<!-- readme-check -->
```bash
mkdir -p "runs/$T"
( cd host && exec ~/saros-venv/bin/python -m saros.sim_server --port 50000 --duration 120 --idle-timeout 40 --out "../runs/$T/sim" > "../runs/$T/sim_server.log" 2>&1 ) &
SIM=$!
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
printf '@120 /data/home/root/saros/saros-ctrl-v01 -d 60; echo "saros-ctrl exit=$?"\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/$T/guest_console.log"
wait "$SIM"
( cd host && ~/saros-venv/bin/python -m saros.qnx_run_adapter --sim "../runs/$T/sim" --guest-summary "../runs/$T/guest_console.log" --out "../runs/$T/ctrl" )
( cd host && ~/saros-venv/bin/python -m saros.verify_run --sim "../runs/$T/sim" --ctrl "../runs/$T/ctrl" --label "QNX saros-ctrl in QEMU (TCG) vs MuJoCo SO-101, 100 Hz, 60 s, $T" --out "../runs/$T/verify_report" )
```

The guest prints a `saros-ctrl summary:` block. Check these values:
- `cycles=6000`, and all error counters are 0.
- `priority: policy=SCHED_FIFO expected=50 checks_passed=6000 ... current_min=50 current_max=50`.
- `saros-ctrl exit=0`.

`qnx_run_adapter` cross-checks that guest summary against the simulator's counters. `verify_run` writes `runs/<tag>/verify_report.md` and should end with `Overall: PASS`. Options: `saros-ctrl [-H host=10.0.2.2] [-p port=50000] [-r rate_hz=100] [-d duration_s=60] [-P prio=50]`. Exit codes: 0 normal, 1 error, 2 usage, 3 priority check failed.

### 7. Stop the guest

<!-- readme-check -->
```bash
printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/sync_$T.log"
kill -TERM "$(cat "runs/qemu_$T.pid")"
```

Run outputs in `runs/` are not tracked by git. Copy anything you want to keep into `evidence/`.

## Results (v0.1)

Results are from one machine. Every timing number below comes from **QEMU TCG software emulation** on a WSL2 host, and none of them is a real-time performance claim. Details are in `evidence/v0.1/INDEX.md`.

| Test | Result | Evidence |
|---|---|---|
| Wire format SRST 100 B / SRCM 64 B, C and Python byte-compatible | C 2502/2502, pytest 19/19 (34/34 with step 5) | `evidence/v0.1/step4_wire/run3/` |
| Command filter and clamp (non-finite targets rejected and the last valid command held) | C 161/161, pytest 34/34 | `evidence/v0.1/step5_tests/run1/` |
| I1 host-only loop, 100 Hz, 60 s | PASS on all six joints, hold-window error max 0.57 mrad (tolerance 50 mrad) | `evidence/v0.1/step6_i1/` |
| I5 QNX `saros-ctrl` in QEMU vs MuJoCo SO-101, 100 Hz, 60 s | verify_run P1–P6 PASS on all six joints, max hold error 0.57 mrad; guest-summary cross-check 10/10 | `evidence/v0.1/step8b_priority_fix/i5_run1/` |
| I6 priority | `pidin` shows `50f` at about 5, 25 and 45 s; 6000/6000 in-process checks at SCHED_FIFO 50 | same |
| Priority check negative control (TEST-ONLY build) | Fails as intended: `assigned=10 current=10`, exit 3 | `evidence/v0.1/step8b_priority_fix/i7_run1/` |
| I7 error paths (bad arguments, no simulator, bad packets, NaN/Inf targets) | All PASS; 0 non-finite commands sent out of 999 actions | `evidence/v0.1/step8b_priority_fix/i7_run1/` |
| Loop timing in I5 [QEMU TCG emulation] | period min/mean/max 6.932 / 10.0000 / 13.178 ms; overrun max 3.1 ms; 0 missed states | `evidence/v0.1/step8b_priority_fix/i5_run1/guest_console.log` |
| README procedure rerun (step 9, blocks 2–7 above) | Build reproduced both hashes. I1 PASS. QNX run: verify_run P1–P6 PASS, cross-check 10/10, priority 6000/6000 at 50 | `evidence/v0.1/step9_final/readme_check_attempt2/` |
| Loop timing in the step 9 rerun [QEMU TCG emulation] | period min/mean/max 3.994 / 10.0024 / 22.784 ms; overrun max 14.4 ms; 144 cycles late by ≥ 1 period; 3 missed states | same, `run/guest_console.log` |

The two QNX runs used the same binary and the same commands, yet their worst-case timing differs by a factor of about 1.7. This is the run-to-run variation of TCG emulation on a shared WSL2 host. It is one reason no real-time claim is made.

## Recorder (v0.2)

`saros-rec` is a separate QNX process at SCHED_FIFO 20, below the controller's 50. It owns a shared-memory single-producer/single-consumer ring. `saros-ctrl -R /name` publishes one 168-byte record per action: cycle, echoed sim step, timestamp, the full observation the action was computed from, the action, and a CRC-32. Each record is followed by a `MsgSendPulse` notification. Publishing never blocks: if the ring is full, the record is dropped and counted. All file I/O happens in the recorder. `host/saros/verify_rec.py` checks the guest file against the simulator's own logs.

Tested in the QNX 8.0 guest at 100 Hz for 60 s [QEMU TCG emulation]:
- **Normal run:** 5999/5999 actions recorded, 0 drops. Every action is bit-exact against the simulator. Every observation matches the state the simulator sent (q/qd within 1 float32 ulp). `pidin` showed ctrl 50f and rec 20f.
- **Stalled recorder:** 240 records dropped. Every drop was counted and accounted for, and the controller kept its 100 Hz loop through the drop window.

Details, failed attempts and limitations are in `evidence/v0.2/INDEX.md`.

Start the recorder first, then the controller. The exact guest commands of the verified run are in `evidence/v0.2/step4_integration/run2/guest_cmds.txt`, and the host side is `scripts/p2_run.sh`.

## Dataset export and quality (v0.3)

`host/saros/quality.py` writes one quality JSON per simulator episode. Each report covers frames, missing records, CRC integrity, pairing, non-finite values, joint limits, timestamps and completeness, with an ACCEPT/REJECT status and reasons. Thresholds are configurable, and rejected episodes are kept.

`host/saros/export_lerobot.py` writes accepted and rejected episodes as separate LeRobot datasets using LeRobot 0.7.1's own writer (format v3.0). A corrupt or incomplete recording produces no dataset. `host/saros/validate_lerobot.py` loads the result with LeRobot's `LeRobotDataset` and compares every frame with the recording.

Results:
- **QNX run 2:** 4 episodes accepted (5840 frames). The last, partial episode is rejected as incomplete.
- **Stalled-recorder run:** the episode with 240 dropped records is rejected.
- **Loaded back with LeRobot:** all values match the recording bit-exactly, and repeated exports are byte-identical.

Compatibility was tested only with lerobot 0.7.1, loading from a local directory. Commands and results are in `evidence/v0.3/INDEX.md`.

```bash
python3 -m venv ~/lerobot-venv
~/lerobot-venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
~/lerobot-venv/bin/pip install 'lerobot[dataset]==0.7.1'
~/lerobot-venv/bin/pip install --force-reinstall --no-deps torchvision --index-url https://download.pytorch.org/whl/cpu
cd ~/saros && PYTHONPATH=host ~/lerobot-venv/bin/python -m saros.export_lerobot --rec <rec.bin> --out <new_dir>
PYTHONPATH=host ~/lerobot-venv/bin/python -m saros.validate_lerobot --export <new_dir> --which accepted --out <report.json>
```
These are the install commands that were run (`evidence/v0.3/step1_lerobot/`). The third line replaces the PyPI torchvision that the second line installs, which does not work with the CPU torch.

## Benchmark (v0.4)

**Method.** The verified QNX controller and recorder (Phase 2 binaries, unchanged) are compared with a Linux/Python baseline, `py_ctrl.py` / `py_rec.py`. The baseline uses the same simulator, trajectory, packets and C filter, and the same C SPSC ring and recorder file format. Each of 4 configurations (load on/off × recorder on/off) ran 3 times for 60 s at 100 Hz, in rotated order. Loop periods are computed with the same method for both platforms, from each controller's own CLOCK_MONOTONIC timestamps, and the two clocks are never combined.

**Environment.**
- QNX: QEMU 8.2.2 TCG, 2 vCPU, on WSL2. The controller runs SCHED_FIFO 50 and the recorder 20.
- Linux: Ubuntu 24.04.5 on WSL2, 12 logical CPUs (Ryzen 5 5600H). Python 3.12.3, SCHED_OTHER, because real-time priority isn't available without root.
- Load: the same C load generator on both. 2 guest workers at priority 10 achieved about 65 % busy; 12 host workers at nice 0 achieved about 74 %.

**Results** (QNX = QEMU TCG emulation under WSL2):
- **Correctness:** all 24 runs pass P1–P6, and all 12 recorder runs pass integrity and the independent pairing check with 0 dropped records.
- **No load:** both controllers keep a 10.000 ms mean, with deadline misses (>11 ms) below 0.07 %. QNX has the lower p99 (10.38 vs 10.52 ms) and Python the lower mean jitter (0.08 vs 0.12 ms).
- **CPU load with recorder:** Python reaches p99 12.0 ms with 1.42 % deadline misses, against QNX 10.29 ms with 0.16 %, in 9/9 run pairs (exact p = 0.10).
- **Per-run maximum periods:** 10.85–28.83 ms, on both platforms.
- **Recorder publish cost:** QNX mean 39–60 µs, Python mean 76–122 µs.

**Limitations.**
- An emulated guest is compared with a native process.
- The scheduling classes differ (SCHED_FIFO in the guest, no real-time priority on Linux), and the loads differ.
- QNX `pidin times` CPU values are not reliable.
- One machine, 3 repeats per configuration. No claim is made about QNX on physical hardware.

Reproduction commands and the full results are in `evidence/v0.4/REPORT.md`.

## Known limitations

- **SSH to the guest does not work** with QEMU 8.2.2 TCG `--cpu max`: the guest `sshd` crashes in OpenSSL's AVX2 SHA-512 code. The likely cause is a QEMU 8.2.2 decoder bug (`VINSERTx128`), fixed upstream in QEMU 10.1. See `evidence/v0.0/boot/core_analysis/CORE_ANALYSIS_REPORT.md`. No workaround is applied. The guest is reached through the serial console.
- **The QNX-run controller log is not independent.** `saros-ctrl` keeps no per-cycle log; that is v0.2 recorder work. For QNX runs, `qnx_run_adapter.py` derives the controller log from the SRCM packets the simulator received. So `verify_run`'s two-sided P3 echo comparison is **not** independently verified for QNX runs. It is independent only in the host-only I1 test. The independent evidence from the guest is the `saros-ctrl` exit summary, which is cross-checked against the simulator's counters.
- **Timing comes from emulation only.** QEMU TCG on WSL2 has no KVM and runs alongside other host load. Stalls happen: one I7d run had a stall of about 29 ms, and the step 9 rerun had a 22.8 ms period with 3 missed states. The v0.1 numbers show the loop's behaviour in this emulator, not on QNX hardware.
- The priority check (SCHED_FIFO 50 verified after every pulse) was verified only in this QEMU guest.
- The Python wire codec sets the quiet bit of a signaling NaN when it re-encodes the value. The C codec is bit-exact. This does not matter for valid data, because the filter rejects any non-finite target.
- Tested on one machine and one host OS (WSL2 Ubuntu 24.04.5). The scripts assume the fixed paths listed under Build and run.
- Simulation only. No safety, medical or certification claims.

## Prior art and credits

- **Last Second** (Devpost): QNX crash flight recorder with a separate recorder process.
- **rt-arm** (Devpost): QNX controller in QEMU driving MuJoCo over UDP.
- **LeRobot** (Hugging Face): dataset format.
- **MuJoCo Menagerie** `robotstudio_so101` (Apache-2.0), derived from The Robot Studio **SO-ARM100** (Apache-2.0): SO-101 model, vendored unmodified in `third_party/so101/` (commit `526cc497`, see `third_party/SO101_PROVENANCE.md`).

Third-party sources and licences are listed in `NOTICE`.

## Licence

Apache License 2.0. See `LICENSE`.
