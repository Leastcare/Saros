# PROGRESS_CONTEXT — Current State of the Demo Recorder Project

> **This is the hand-over file.** Any AI assistant or person picking up this project (Kiro, Claude Code, Antigravity, ChatGPT, a teammate) reads this file **first**, before doing anything. It records:
> - what state the project is in now;
> - what has been tried, and what worked or failed;
> - what was decided and why;
> - what to do next.
>
> Background (vision, architecture, rules) lives in `docs/context/00`–`10`. This file covers only **state and history**.

---

## Rules for maintaining this file (every agent must follow)
1. **Read this file at the start of every session.** Don't redo something listed under "Tried" without a new reason.
2. **Update it at the end of every work session, and whenever something important happens:** a milestone passes or fails, a command fails, a decision changes, or the environment changes.
3. **Only record facts you observed.** Write "ran X, got Y". Paste the key line of output, not the whole log. If something wasn't run, say "not run".
4. **Never delete history.** Strike through or mark entries as superseded; don't remove them.
5. **Keep "Current state" short and true.** It must describe the project as it is right now; you may overwrite it.
6. **Append to the logs** ("Session log", "Tried", "Decisions") with date and time in IST, and the tool or agent that did the work.
7. **Record exact versions and paths** when they matter: SDP version, Ubuntu version, QEMU version, MuJoCo/LeRobot versions, file paths, ports.
8. **Before ending a session, fill in "Next steps"** with the very next concrete action, so the next agent can start immediately.
9. **Commit this file to git** with the code changes it describes.

---

## 1. Current state (overwrite to keep current)
| Item | State |
|---|---|
| Last updated | ~~13 Dec 2026, ~17:20 IST (step 9)~~ 13 Dec 2026, ~20:15 IST (git checkpoint), by Kiro (SAROS chat). **This repo copy (`~/saros/docs/context/PROGRESS_CONTEXT.md`) is the maintained one from 13 Dec ~13:40 IST; the Windows original `C:\QNX HACKATHON\Context\PROGRESS_CONTEXT.md` is frozen as of ~12:00 IST** |
| Project name | **SAROS** (QNX-based real-time robotic control and synchronized data recording; "Every Cycle. Every Action. Accounted For."). Formerly "Demo Recorder" |
| Current milestone | **v0.1 (Phase 1) done: steps 1–9; A1–A11 met** (`evidence/v0.1/INDEX.md`). QNX saros-ctrl (priority-fixed) in QEMU drove the MuJoCo SO-101 for 60 s at 100 Hz at SCHED_FIFO 50 (pidin 50f, 6000/6000 in-process checks): verify_run PASS on all six joints, error paths PASS. Step 9: final integrity audit 28 OK / 0 FAIL; the README build/run procedure was run end to end from the README (attempt 2) and passed. QNX-run controller log is packet-derived (non-independent). ~~Not committed.~~ **Committed** 13 Dec ~20:04 IST as `33db2de2b0c8e66c8bebe978fccab7b0e729545c` (branch `main`); not pushed. v0.0 achieved for boot and execution; SSH unresolved. Phase 2 not started |
| Deadline | 16 Dec 2026 00:30 IST (15 Dec 2:00 PM ET); internal freeze 15 Dec 18:00 IST |
| QNX licence | Non-commercial QNX SDP 8.0 licence deployed (user-confirmed) |
| QNX SDP 8.0 | Installed at `/home/agnib/qnx800` in WSL distro `Ubuntu-24.04` |
| WSL2 Ubuntu | `Ubuntu-24.04` (24.04.5) used for the project. Default distro `Ubuntu` is 26.04.1 and is not used or modified |
| QEMU QNX image | Built with `mkqnximage`; pristine copy `~/qnxvm_pristine/` (SHA256SUMS). Boots under QEMU 8.2.2 TCG `--cpu max` |
| Guest access | **Serial console** on a host-local Unix socket works. **SSH does not work** (sshd SIGSEGV; root cause identified as a QEMU 8.2.2 TCG bug, fix not applied) |
| Repository | Local git repo `~/saros` (WSL `Ubuntu-24.04`, branch `main`). ~~**Nothing committed** (git identity pending). GitHub repo not created~~ **First commit `33db2de2b0c8e66c8bebe978fccab7b0e729545c`** (13 Dec ~20:04 IST, 522 files, "Initial SAROS v0.1: QNX robotic control and integration evidence"), followed by a docs-only commit recording it. Git identity **Agnibha Paul** `<245373298+Leastcare@users.noreply.github.com>`, configured **repo-local only** (`git config --local`; global config not set). Remote `origin` = `https://github.com/Leastcare/Saros.git`. **Not pushed yet** (push needs user approval and GitHub authentication) |
| Code written | `qnx/common/saros_wire.{h,c}`, `saros_limits.h`, `saros_clamp.{h,c}`; **`qnx/ctrl/saros_ctrl.c`** (~~built, not yet run~~ run in QNX in steps 8, 8b and 9); `host/saros/qnx_run_adapter.py`, `tools/fault_server.py`; `host/saros/{wire,limits,demos,sim_server,fake_ctrl,verify_run}.py`; probes `qnx/tools/{api_probe,udp_probe,wire_dump}.c`; tests; `tools/qnx_serial.py`, `tools/udp_echo.py`; `scripts/` (incl. `run_i1.sh`, `step7_build.sh`); SO-101 vendored in `third_party/so101/` |
| Blockers | None. SSH unavailable: guest access via serial console (`tools/qnx_serial.py`). ~~Git identity needed before the first commit~~ Resolved 13 Dec (local identity, first commit). Push pending: approval + GitHub authentication |

## 2. Milestone tracker
| Milestone | Status | Date | Evidence / notes |
|---|---|---|---|
| v0.0 Gate (QNX boots in QEMU, ssh, qcc hello world) | ~~⬜ not started~~ ✅ **achieved for boot and program execution** · ❌ **SSH unresolved** | 13 Dec ~11:22 IST | Boot, `uname -a`, qcc Hello World run in guest via serial console: `evidence/v0.0/uname.txt`, `evidence/v0.0/hello.log`, `evidence/v0.0/INDEX.md`. SSH: `evidence/v0.0/boot/` (diagnosis, workaround, core analysis) |
| v0.1 Link (MuJoCo SO-101 ↔ ctrl over UDP) | ~~⬜~~ ~~🟨 in progress (~~steps 1–4~~ ~~steps 1–5~~ ~~steps 1–6~~ ~~steps 1–7~~ ~~step 8 done with one open defect~~ steps 1–8b done)~~ ✅ **done (steps 1–9)**, not committed | 13 Dec ~17:20 IST | target 13 Dec 18:00. A1–A11 met (~~A8 not met~~ fixed in step 8b; A10, A11 in step 9). `evidence/v0.1/INDEX.md`, `evidence/v0.1/step9_final/RESULT.md` |
| v0.2 Record (ring + pulse + recorder, episodes) | ⬜ | — | target 13 Dec night |
| v0.3 Dataset (LeRobot export + quality + filter) | ⬜ | — | target 14 Dec 13:00 |
| v0.4 Proof (hog, Linux baseline, results table) | ⬜ | — | target 14 Dec 18:00 |
| v0.5 Ship (README, codelab, video, Devpost) | ⬜ | — | target 15 Dec 18:00 |
| Stretch (MCAP, camera, teleop, trace excerpt) | ⬜ | — | only after v0.5 |

Status key: ⬜ not started · 🟨 in progress · ✅ done · ❌ failed/blocked · ⏭️ skipped.

## 3. Environment facts (record exact values when known)
| Item | Value |
|---|---|
| Host OS | Windows 11 Home (build 10.0.26300); 7.3 GB RAM; ~~40 GB free on C:~~ 89.2 GB free on C: (13 Dec); virtualization enabled (checked 11 Dec). WSL 2.4.13.0, WSLg 1.0.65 |
| WSL distro / version | ~~Ubuntu / ?~~ **`Ubuntu-24.04`**: Ubuntu 24.04.5 LTS (noble), user `agnib`, kernel 6.18.58.1-microsoft-standard-WSL2, 3.5 GB RAM + 1 GB swap, no `.wslconfig`. (Distro `Ubuntu` = 26.04.1, not used) |
| Host packages (24.04) | gcc 13.3.0, make 4.3, git 2.43.0, Python 3.12.3, `libsecret-1-0` 0.21.4-1build3 |
| QNX Software Center | 2.0.4, installer `qnx-setup-2.0.4-202501021438-linux.run`, SHA-256 `5695a0ec…bcbe507` |
| SDP path / version | `/home/agnib/qnx800`, QNX SDP 8.0 (package set `com.qnx.qnx800.*`); "Build 141" per user report [unverified build number] |
| qcc version | `qcc -V`: 12.2.0, default target `gcc_ntox86_64` |
| QEMU version | 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.20), newest available in noble |
| QNX guest `uname -a` | `QNX qnxdr 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64` |
| QEMU command (working) | Run from the image dir: `qemu-system-x86_64 -smp 2 --cpu max -m 1G -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 -device virtio-net-pci,netdev=net0,mac=52:54:00:b8:cc:0f -display none -monitor none -kernel output/ifs.bin -chardev socket,id=ser0,path=<sock>,server=on,wait=off,logfile=<log> -serial chardev:ser0 -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0` (TCG; no KVM) |
| SSH to guest | ~~? (expected `ssh -p 2222 root@localhost`)~~ **Not working.** Forward `127.0.0.1:2222` listens, but guest sshd crashes (see Known issues) |
| Serial console | Works: Unix socket (mode 600), root shell on `/dev/ser1`; driven by ~~`~/logs/qnx_console.py`~~ `~/saros/tools/qnx_serial.py` (`run`, `put` with in-guest SHA-256 check) |
| Host IP seen from guest | ~~? (expected `10.0.2.2`)~~ Guest leased 10.0.2.15, default route via 10.0.2.2 (`dhcpcd` log). ~~Guest→host UDP not yet tested~~ **Guest→host UDP works**: guest → 10.0.2.2:port arrives at host 127.0.0.1:port (source 127.0.0.1), replies reach the guest; 100/100 echoed (13 Dec) |
| Python / MuJoCo / LeRobot versions | Python 3.12.3; venv `~/saros-venv`: pytest 9.2.0, hypothesis 6.173.2, ~~MuJoCo not installed~~ **mujoco 4.1.0** (+ mujoco-core/studio/studio-wasm 4.1.0, glfw 2.11.1, pyopengl 3.1.10, websockets 17.4), numpy 2.5.5 (`host/requirements.txt`); LeRobot not installed |
| SO-101 model | `third_party/so101/` = MuJoCo Menagerie `robotstudio_so101` @ `526cc497b73413ecd990200b926be9357c6e6b26`, unmodified, Apache-2.0 (upstream SO-ARM100 also Apache-2.0). Timestep 0.005 s (2 steps per 10 ms cycle), implicitfast, 6 position actuators kp 998.22 kv 2.731 forcerange ±2.94; ctrlrange = `02_ARCHITECTURE.md` table; no keyframes |
| Working VM copy (v0.1) | `~/qnxvm_v01` (copy of pristine, 13 Dec); probes in its `/data/home/root/saros/` |
| GitHub repo URL | ~~? (not created)~~ `https://github.com/Leastcare/Saros.git` (configured as `origin` 13 Dec; nothing pushed yet) |

## 4. Decisions (append; newest at bottom)
| Date (IST) | Decision | Why | By |
|---|---|---|---|
| 11 Dec | Rejected AEGIS RT (safety supervisor) | 15+ duplicate entries in the hackathon | research |
| 11 Dec | Rejected IPCScope (trace → Perfetto) | kevscope, QNX Trace Studio, qtrace exist | research |
| 12 Dec | Rejected UA-Bridge (OPC UA) | Verified open62541 QNX 8.0 port already submitted | research |
| 12 Dec | **Chose Demo Recorder**, category Robotics & Medical | No QNX robot-learning dataset recorder found; fits QNX's Physical AI push | team |
| 12 Dec | Headline = exact action/observation pairing + per-episode quality + Linux comparison; **not** "a separate recorder drops less" | Last Second already did the separate-recorder pattern | research |
| 12 Dec | New repo `qnx-demo-recorder` (Apache-2.0), not a fork; reuse the Menagerie SO-101 model and LeRobot API | No suitable base repo exists | research |
| 12 Dec | Simulation only (MuJoCo SO-101), QEMU x86_64, start the loop at 100 Hz | No hardware; WSL2 machine | research |
| 12 Dec | Zero-cost requirement: only free/open-source tools and services | User requirement | user |
| 12 Dec | Use WSL distro `Ubuntu-24.04`; leave `Ubuntu` (26.04) and `.wslconfig` untouched | 24.04 is a supported SDP host; user instruction | user / Kiro (setup chat) |
| 12 Dec | Install `libsecret-1-0` before running the Software Center | Its credential plugin needed `libsecret-1.so.0` (`ldd`: not found) | user / Kiro (setup chat) |
| 13 Dec | Build the image with `mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub --hostname=qnxdr --ram=1G --cpu=2 --noprompt --build`; no `--force`, `--wipe` or `--run` | Supported options per installed docs | user / Kiro (setup chat) |
| 13 Dec | Run QEMU directly (TCG, user-mode networking, forward bound to 127.0.0.1) instead of `mkqnximage --run` | Stock run script needs a root-configured bridge (setuid helper, br0, dnsmasq); `/dev/kvm` not accessible to `agnib` | user / Kiro (setup chat) |
| 13 Dec | Never modify `~/qnxvm_pristine/`; every test uses a fresh copy; preserve each test disk read-only | Keep evidence and a known-good image | user |
| 13 Dec | Prove v0.0 program execution over the **serial console** (base64 transfer, hash check, run) | SSH unavailable | user |
| 13 Dec | **Defer SSH troubleshooting; proceed to v0.1 planning.** Proposed AVX2 workaround (`--cpu max,-avx2`) **not applied** | User priority; serial console is sufficient for now | user |
| 13 Dec ~12:30 | Official project name **SAROS**; repo/binary/package names `saros`, `saros-ctrl`, `saros`; packet magics `SRST`/`SRCM` | User decision (D2, D3) | user |
| 13 Dec ~12:30 | Repo at `~/saros` in WSL `Ubuntu-24.04`; docs, spec and v0.0 evidence **copied** (originals untouched); copied docs/evidence excluded from git line-ending conversion | Native filesystem, no space in path; keep evidence byte-identical | user (D1) / Kiro |
| 13 Dec ~12:30 | SRCM = `<4sQQQIII6f` = **64 bytes, no padding** (adds t_cycle_ns, loop_overrun_us, missed_state_total, flags); SRST = `<4sQQ18fII` = 100 bytes | User correction of Kiro's arithmetic (D4) | user |
| 13 Dec ~12:30 | VM working copy `~/qnxvm_v01`; 100 Hz default (no 50 Hz without approval); verify licences before vendoring; scripted targets originate on the host, QNX clamps and sends | User decisions (D5, D6) | user |
| 13 Dec ~13:40 | Maintain this repo copy of PROGRESS_CONTEXT.md; Windows original frozen | User decision | user |
| 13 Dec ~13:40 | Python float32 signaling-NaN quieting accepted as a documented limitation of the Python codec; C codec is bit-exact. ~~Rejecting non-finite targets left to step 5/7 (needs approval)~~ Decided 13 Dec ~13:50, see next row | Valid joint values are never NaN; wire compatibility unaffected | Kiro, ~~pending user review~~ approved by user |
| 13 Dec ~13:50 | **Non-finite target rule:** reject the whole six-joint target if any value is NaN/+Inf/−Inf; hold the last valid command; increment a rejection counter; initialise the hold value from a validated initial robot state; never send non-finite commands | Safety of the command path | user |
| 13 Dec ~14:00 | MuJoCo installed only in `~/saros-venv`; SO-101 vendored only after licence verification; exact commit recorded | User restriction | user |
| 13 Dec ~14:10 | Clamp uses the actuator **ctrlrange** (MJCF lines 255–260), not the joint `range` (differs ≤ 3.7e-6 rad); limits unchanged from the MJCF; initial hold = validated state clamped to ctrlrange | ctrlrange is the command limit and matches the approved table | Kiro (within approved scope) |
| 13 Dec ~14:15 | `demos.py` trajectory part written in step 5 (needed for U6); sim/network parts stay in step 6 | U6 requires the trajectory generator | Kiro (within approved scope) |
| 13 Dec ~14:35 | Lockstep sim: 1 command = 2 physics steps (10 ms); SHUTDOWN never applied; stale cycles dropped; episodes of 1460 steps back to back; fake_ctrl uses the C filter via ctypes (same code as QNX) | Determinism; identical filter behaviour on host and QNX | Kiro (within approved scope) |
| 13 Dec ~14:48 | verify_run P3 strengthened (v2) after a negative control exposed a gap; I1 run1 data re-verified unchanged and I1 repeated (run2) | A verifier must fail on corrupted data | Kiro (within approved scope; thresholds unchanged) |
| 13 Dec ~15:20 | saros-ctrl: accept states only from the configured host:port; drain ≤ 64 datagrams per cycle; retry filter init on each new state until finite (HELLO meanwhile); extra finiteness check before every send; filter error or MsgReceivePulse error → SHUTDOWN + summary + exit 1 | Network-facing input handled defensively; never send non-finite commands | Kiro (within approved scope) |
| 13 Dec ~15:30 | Link QNX saros-ctrl with `-lm` (libm.so.3, in the guest IFS) | QNX `isfinite()` needs `__isfinitef` | Kiro (build fix; no code logic changed) |
| 13 Dec ~15:40 | For QNX runs, verify_run's controller log is derived from SRCM packets received by the simulator (labelled, not independent); independent guest evidence = saros-ctrl exit summary, cross-checked against simulator counters | saros-ctrl keeps no per-cycle log (v0.2 recorder scope) | Kiro (within approved scope) |
| 13 Dec ~15:50 | Cross-check expectation corrected to states_sent−1 ≤ states_rx ≤ states_sent (v1 output kept) | Last reply arrives after the final cycle (same in I1 and I7) | Kiro (check definition; no threshold changed) |
| 13 Dec ~15:50 | Priority defect **not** fixed in step 8 | User: stop after the integration test and report | Kiro |
| 13 Dec ~16:05 | **Priority fix approved:** timer pulse priority = cfg.prio, channel `_NTO_CHF_FIXED_PRIORITY`, SCHED_FIFO 50 kept, verify the actual (current) priority after every pulse, fail clearly (exit 3) if lost | Defect found in I6 | user |
| 13 Dec ~16:12 | TEST-ONLY negative-control build (`-DSAROS_FAULT_PRIO_INHERIT`, separate binary, banner) to prove the check fails | A check must be shown to fail | Kiro (within approved scope) |
| 13 Dec ~16:50 | Step 9 approved: final integrity audit, README build/run, evidence index/progress docs; no Phase 2, no commit, no push, no git identity change | User | user |
| 13 Dec ~16:55 | README runnable blocks are marked `<!-- readme-check -->` and executed verbatim by `scripts/step9_readme_check.sh` (only the run tag substituted); the final integrity audit checks the blocks did not change afterwards | "No untested claims in the README" | Kiro (within approved scope) |
| 13 Dec ~17:00 | README calls scripts with `bash scripts/…`; script file modes (644) **not** changed | Matches how every step ran them; smallest change (found by README check attempt 1) | Kiro (within approved scope) |
| 13 Dec ~17:00 | Step 9 integrity baseline = the git index staged at the end of step 8b (`git diff`, working tree vs index); evidence manifest of 369 files written | No commit exists yet | Kiro (within approved scope) |
| 13 Dec ~19:50 | Copied `evidence/v0.0` (106) and `docs/` (33) files staged as 100644 instead of 100755 (`chmod 644` + `git add`); contents and blob ids unchanged | Executable bits came from `/mnt/c` (mode 777), not intended | user |
| 13 Dec ~20:00 | Git identity **Agnibha Paul** `<245373298+Leastcare@users.noreply.github.com>`, **repo-local only**; remote `origin` = `https://github.com/Leastcare/Saros.git`; branch `main` | User approval; global git config left untouched | user |
| 13 Dec ~20:04 | First commit `33db2de2b0c8e66c8bebe978fccab7b0e729545c` ("Initial SAROS v0.1: QNX robotic control and integration evidence"); commits are never amended; no force-push; push only after approval | v0.1 checkpoint | user |

## 5. Tried (append; include failures, they matter most)
| Date (IST) | What was tried | Command / file | Result | Next |
|---|---|---|---|---|
| 11 Dec | Probe local QNX setup | PowerShell `Get-Command qcc,...`, `wsl -l -v` | No SDP, no QEMU; WSL Ubuntu present | Install SDP |
| — | — | — | — | — |
| 12 Dec | Environment check (Kiro) | `wsl -l -v`; `cat /etc/os-release`; `free -m`; `curl` | Two distros: `Ubuntu` 26.04.1 and `Ubuntu-24.04` 24.04.5. 3.5 GB RAM in WSL. qnx.com reachable (HTTP 301), apt mirror OK (Release HTTP 200) | Use `Ubuntu-24.04` |
| 12 Dec | Install host deps (user, sudo) | `apt install qemu-system-x86 bridge-utils build-essential python3-venv python3-pip git` | QEMU 8.2.2, gcc 13.3.0, make 4.3, git 2.43.0 | — |
| 12 Dec | Inspect installer without running it | `.run --info`, `--list`, `--noexec --target /tmp/...`; read `start.sh` | Makeself 2.2.0, "All good"; installs to `~/qnx/qnxsoftwarecenter`, writes `~/.qnx`; bundled JRE 17; `-Xmx4096m` | — |
| 12 Dec | Check installer native deps | `ldd` on bundled `.so` files | `libsecret-1.so.0 => not found` (credential plugin) | Installed `libsecret-1-0`; `ldd` then resolved |
| 12 Dec | SDP 8.0 install + qcc test (user) | QNX Software Center GUI; `qcc -Vgcc_ntox86_64 hello.c` | SDP at `~/qnx800`; `~/qnx-test/hello` = ELF x86-64, interpreter `/usr/lib/ldqnx-64.so.2` | Build image |
| 13 Dec ~10:39 | Build QEMU image | `mkqnximage ... --build` (see Decisions) | Exit 0; `output/ifs.bin` 10,930,920 B, `disk-qemu` 150 MiB | Boot |
| 13 Dec ~10:45 | Boot 1: TCG `--cpu max`, serial to file | `qemu-system-x86_64 ... -serial file:...` | Boots to `Startup complete`; `uname -a` printed by boot script; `---> Starting sshd` → `Memory fault (core dumped)` | Diagnose sshd |
| 13 Dec ~10:46 | SSH test | `ssh -p 2222 root@127.0.0.1 uname -a` | `kex_exchange_identification: read: Connection reset by peer` | — |
| 13 Dec ~10:55 | Boot 2: serial console on Unix socket; isolate crash | `sshd -t`, `sshd -ddd -t -f /dev/null -h <key>` | Crashes even in `-t`. ed25519 key only: passes; RSA key only: crashes; ed25519 + `UsePAM=yes`: passes (PAM not the cause) | — |
| 13 Dec ~11:03 | Boot 3: `-cpu qemu64` (fresh copy) | same command, `-cpu qemu64` | **No console output after 3 min**, guest did not boot | Stopped; not retried |
| 13 Dec ~11:15 | Workaround: ed25519-only host key (fresh copy, removed one `HostKey` line) | edit `/system/etc/ssh/sshd_config` in guest, reboot | sshd starts (`Server listening on 0.0.0.0 port 22`) but **crashes on first connection**; ssh: `Connection closed by remote host` | Not pursued further |
| 13 Dec ~11:22 | Run Hello World via serial console (fresh copy) | base64 161 lines → `/data/home/root/hello.b64`; `base64 -d`; `openssl dgst -sha256`; run | SHA-256 `095ee696…badf26d51` matches host; output `Hello from QNX!`, exit 0 | **v0.0 execution proven** |
| 13 Dec ~11:30–11:55 | Core-dump analysis (read-only) | custom read-only qnx6 reader extracts cores; `ntox86_64-gdb` 14.2 with SDP `sshd.sym` + `libcrypto.so.3` | Both cores: SIGSEGV `SEGV_MAPERR` at `sha512_block_data_order_avx2+268` (`vinserti128 $1,0x70(%r12)`) called from `sshkey_shield_private`; fault address = r12+0x80 = first byte past a 16 KiB buffer (unmapped page) → instruction read 16 B too many | Matches upstream QEMU bug (see Known issues) |
| 13 Dec | Syntax check only for proposed fix | `timeout 4 qemu-system-x86_64 -machine pc -cpu max,-avx2 -S ...` (no disk, no guest) | Accepted (exit 124 = stopped by timeout); bogus flag rejected (exit 1) | Fix **not applied** (user decision) |
| 13 Dec ~12:30 | v0.1 step 1: create repo, copy docs/evidence | `scripts` in `~/logs/saros_step1_*.sh` | 16 + 13 + 4 + 106 files copied, SHA-256 identical; LICENSE = official Apache-2.0 (11,358 B); git init, 154 files staged, not committed (no identity) | — |
| 13 Dec ~12:40 | v0.1 step 2: API check | `qnx/tools/api_grep.sh`; `qcc ... -Werror api_probe.c -lsocket` | All APIs found in SDP 8.0 headers (file:line in `evidence/v0.1/api_verification.md`); build exit 0, no warnings | Run in guest |
| 13 Dec ~13:08 | api_probe in guest (`~/qnxvm_v01`) | `api_probe 10 200 50` via serial console | SCHED_FIFO prio 50 set; FIFO range 1..253; non-blocking recvfrom → EWOULDBLOCK; 200 pulses, interval min 9.028 / mean 9.999 / max 10.948 ms [QEMU TCG emulation] | — |
| 13 Dec ~13:09 | UDP gate run 1 | `udp_probe 10.0.2.2 50001 100 500` | **Invalid**: echo server never started (IDE refused it as a background server via plain execute; `ss -lun` showed no listener); 0/100 | Rerun with server confirmed listening |
| 13 Dec ~13:10 | **UDP gate run 2** | echo server via background-process tool, bound 127.0.0.1:50001; negative control on 50009 | **PASS: 100/100 echoed**, 0 timeouts; host saw source 127.0.0.1:41625; RTT min 0.618 / mean 2.157 / max 3.287 ms [QEMU TCG emulation]; control 0/5 (correct) | Step 4 |
| 13 Dec ~13:36 | v0.1 step 4 run1 | `scripts/step4_run_tests.sh run1` | C 2500/2500; pytest 10 pass, 6 fail: Python quiets signaling NaN on re-encode (5), wire_dump could not send a 0-byte packet (1) | Tests adjusted transparently |
| 13 Dec ~13:37 | step 4 run2 | same, run2 | 16 pass, 2 fail (Hypothesis `filter_too_much` on new sNaN tests) | Construct sNaN directly |
| 13 Dec ~13:37 | **step 4 run3** | same, run3 | **C 2502/2502; qcc compile of wire code OK; pytest 19/19 pass** (U1, U2, U3, U7) | Step 5 after approval |
| 13 Dec ~13:53 | step 5: pip install MuJoCo | `scripts/step5_install.sh` | mujoco 4.1.0, numpy 2.5.5 + 6 dependencies installed; all licences permissive (`step5_model/02_package_licences.txt`). Script's own licence-listing loop errored (exit 1) after install succeeded | Re-listed licences with a Python script |
| 13 Dec ~13:55 | Fetch Menagerie SO-101 to staging | shallow sparse clone, commit `526cc497…` | 26 files, 19 MB; LICENSE Apache-2.0; README/root LICENSE Apache-2.0 | Checked upstream SO-ARM100: Apache-2.0 (3 commits) |
| 13 Dec ~13:58 | Model check, attempt 1 | `scripts/step5_model_check.py` | Script error: `mujoco.mjtGain` not iterable in MuJoCo 4.1 | Fixed with `mjtGain(value).name` |
| 13 Dec ~13:59 | Model check, attempt 2 | same | Joint/actuator names and order OK; position actuators; ctrlrange = doc table; timestep 0.005; no keyframes | Vendor |
| 13 Dec ~13:59 | Vendor SO-101 | `scripts/step5_vendor.sh` | 26 files, 0 mismatches vs upstream git blobs | — |
| 13 Dec ~14:21 | **step 5 tests run1** | `scripts/step5_run_tests.sh run1` | **C test_clamp 161/161, test_wire 2502/2502; qcc wire+clamp OK; pytest 34/34 (U1–U6)** | Step 6 after approval |
| 13 Dec ~14:44 | **I1 run1** (host only) | `scripts/run_i1.sh run1` (sim_server + fake_ctrl 100 Hz 60 s + verify_run) | **PASS**: 5999 commands, 0 bad packets, exact pairing, 29/29 hold windows within 0.05 rad on all 6 joints (max 0.57 mrad shoulder_lift), movement 100 %; host timing: 1 stall of ~17 ms, 2 states reused [host Python, not QNX] | Regression + negative controls |
| 13 Dec ~14:46 | Verifier negative controls v1 | `scripts/step6_regression.sh run1` | Out-of-limit cmd: FAIL (correct). Tracking error: FAIL (correct). **Echo moved 7 steps back in a hold window: PASS (verifier gap)** | Strengthen P3 |
| 13 Dec ~14:48 | verify_run v2 (echo monotonic, not future, sim-vs-ctrl two-sided) | `scripts/step6_reverify.sh`; `step6_regression.sh run2` | run1 data re-verified unchanged: PASS; all 3 negative controls FAIL (correct); regression C + pytest 34/34 | Repeat I1 |
| 13 Dec ~14:50 | **I1 run2** | `scripts/run_i1.sh run2` | **PASS**; hold-window tracking identical to run1; 0 missed states; host period 8.875–11.134 ms [host Python, not QNX] | Step 7 after approval |
| 13 Dec ~15:26 | saros-ctrl build run1 | `scripts/step7_build.sh run1` (`qcc ... -Werror ... -lsocket`) | **Link failed**: undefined reference to `__isfinitef` (QNX `isfinite()` → libm.so.3) | Locate symbol |
| 13 Dec ~15:29 | Investigate | `ntox86_64-nm` on target libs; `math.h`; `dumpifs` pristine IFS (read-only) | `__isfinitef` exported by `libm.so.3`; `libm.so.3` in IFS `/proc/boot/` | Link `-lm` |
| 13 Dec ~15:30 | **saros-ctrl build run2** | same + `-lm` | **exit 0, no warnings**; 23,744 B PIE, interpreter `/usr/lib/ldqnx-64.so.2`; NEEDED libsocket.so.4, libm.so.3, libc.so.6, libgcc_s.so.1, all in IFS; no forbidden APIs; regression C + pytest 34/34 + I1 PASS | Step 8 after approval |
| 13 Dec ~15:41 | Deploy saros-ctrl to `~/qnxvm_v01` (boot tag v01b) | `scripts/step8_upload.sh` (serial `put`) | 322 lines; guest SHA-256 = host `c374eb58…b27722` (MATCH); `-h` → usage, exit 2 | I5 |
| 13 Dec ~15:42 | **I5 run1** | `scripts/step8_i5.sh run1` | **Harness failure**: `ksh: syntax error: ';' unexpected` (background `&` followed by the tool's `; echo marker`); saros-ctrl never started; sim 0 packets | Launch as `( ( … ) & )` |
| 13 Dec ~15:43 | **I5 run2** | same, fixed launch | **verify_run PASS** (P1–P6, all 6 joints, max hold err 0.57 mrad); guest summary: 5999 actions, foreign_rx 0, all error counters 0; timing [QEMU TCG emulation] mean 10.0105 ms, max 54.6 ms, overrun max 67.7 ms. Cross-check v1 FAIL (states_rx 5999 vs 6000: wrong expectation) | Cross-check v2; priority |
| 13 Dec ~15:43 | **I6 pidin** | `pidin` during I5 run2 | **`10f RECEIVE`**, not 50f | Read docs |
| 13 Dec ~15:46 | Priority root cause | `sys/siginfo.h`, ChannelCreate/MsgReceivePulse docs | `SIGEV_PULSE_PRIO_INHERIT` = priority at which the process was created (10, from ksh); channel without `_NTO_CHF_FIXED_PRIORITY` → receiver takes the pulse priority. **Defect in saros-ctrl** | Fix pending approval |
| 13 Dec ~15:48 | **I7 error paths** | `scripts/step8_i7.sh run1` + `tools/fault_server.py` | invalid args exit 2 (5 cases); no simulator: 500 HELLO, 0 actions; bad magic/size: 333 + 166 rejected, 0 actions; NaN/Inf targets: 99 rejected, server got 0 non-finite of 999 actions. **All PASS** | — |
| 13 Dec ~15:50 | Cross-check v2 on unchanged I5 run2 data | `qnx_run_adapter.py` (expect states_sent−1 ≤ states_rx ≤ states_sent; regex accepts digits) | **PASS** 10/10; data hashes unchanged; VM stopped after sync | Report; step 8 fix needs approval |
| 13 Dec ~16:08 | Docs/headers for the fix | `scripts/fix_prio_docs.sh`, `fix_prio_header*.sh` | sigevent/ChannelCreate/sched_param docs confirm the approach; `sched_curpriority` exists (macro, `target_nto.h:353`; first literal grep found nothing) | Code |
| 13 Dec ~16:14 | Priority-fix build | `scripts/step8b_build.sh run1` | qcc -Werror OK (saros-ctrl `d1328d38…0da4`, TEST-ONLY `12832e7f…2040`); C + pytest 34/34 + I1 PASS | Deploy |
| 13 Dec ~16:17 | Deploy attempt 1 | `step8b_upload.sh` | **Not performed**: TEST-ONLY binary deleted by the build script's `make clean` | Rebuild if missing |
| 13 Dec ~16:18 | Deploy attempt 2 | same | Both SHA-256 MATCH (`99c695e6…2355`, `c4b35283…4b63`); TEST-ONLY rebuild reproduced its hash | I5 |
| 13 Dec ~16:20 | **I5 + I6 rerun** | `scripts/step8b_i5.sh run1` | **PASS**; pidin **50f** ×3; priority checks 6000/6000; cross-check 10/10; timing [QEMU TCG emulation] max period 13.2 ms (step 8 at prio 10: 54.6 ms) | I7 |
| 13 Dec ~16:23 | **I7 rerun + negative control** | `scripts/step8b_i7.sh run1` | Negative control: PRIORITY CHECK FAILED assigned=10 current=10, exit 3; I7a–d PASS (0 actions without valid state; 0 non-finite of 999 actions) | Report |
| 13 Dec ~16:55 | Fresh venv from `host/requirements.txt` | `scripts/step9_venv_check.sh` (scratch venv `~/logs/step9_venv_fresh`) | pip exit 0; installed set == pins exactly; pytest 34/34 | README check |
| 13 Dec ~16:58 | **README check attempt 1** | `scripts/step9_readme_check.sh` (no tag) | **FAILED, README error**: `scripts/run_i1.sh: Permission denied` (scripts are mode 644). C 2502/2502, 161/161 and pytest 34/34 passed before it. VM not booted | Fix README (`bash scripts/…`) |
| 13 Dec ~17:00 | **README check attempt 2** | `scripts/step9_readme_check.sh attempt2` | **All 6 blocks exit 0**: C + pytest 34/34; I1 PASS; build hashes reproduced (`d1328d38…`, `99c695e6…`); boot; upload MATCH; QNX run verify_run P1–P6 PASS, cross-check 10/10, priority 6000/6000 at 50, exit 0; timing [QEMU TCG emulation] max period 22.784 ms, overrun max 14.4 ms, 3 missed states; VM stopped | Integrity |
| 13 Dec ~17:11 | **Final integrity audit (A10)** | `scripts/step9_integrity.sh` | **28 OK, 0 FAIL** (VM images, Windows originals and doc copies, SO-101 vs upstream, evidence unchanged/undeleted, code unchanged since 8b staging, packet sizes, README blocks unchanged, no QEMU) | Docs, stage |

## 6. Known issues and workarounds (append)
| Issue | Workaround | Source |
|---|---|---|
| ~~Stock sshd in the mkqnximage image crashes (PAM)~~ **Superseded 13 Dec:** on this machine the crash is not PAM-related (see next rows) | ~~Custom sshd config with `UsePAM no`; add sshd-auth snippets and rebuild~~ Not applied; not needed for the observed cause | WSL2 tutorial (see `06_ENVIRONMENT_SETUP.md`) |
| `mkqnximage --run` gives a link-local IP under WSL | Run `qemu-system-x86_64` directly with `-netdev user,hostfwd=tcp::2222-:22` (used with `127.0.0.1:2222`; works at network level) | Same |
| `mkqnximage --build` erases `/data` | Re-copy binaries and sshd config after a rebuild | Same |
| `traceprinter` needs a valid licence | Commit decoded traces for judges | QNX docs |
| **sshd SIGSEGV in the guest** (start-up with RSA host key; first connection with ed25519-only) | **None applied.** Use the serial console. Proposed (untested): `--cpu max,-avx2` so OpenSSL avoids its AVX2 SHA-512 path | `evidence/v0.0/boot/core_analysis/CORE_ANALYSIS_REPORT.md` |
| Root cause of the sshd crash: QEMU 8.2.2 TCG decodes `VINSERTx128` with a 256-bit memory operand (reads 32 B instead of 16 B); faults when the operand is near the end of a page. Fixed upstream in commit `feea87cd6b64` (Jul 2025; present in 10.1.0, absent through 10.0.0). Ubuntu noble's QEMU (1:8.2.2+ds-0ubuntu1.20) does not include it | See previous row. Alternative: QEMU ≥ 10.1 built from source (not advised before the deadline) | Core analysis + upstream source/commit |
| `-cpu qemu64`: guest prints nothing and does not boot | Use `--cpu max` | `evidence/v0.0/boot/diagnosis/OPTION2_RESULT.md` |
| `/dev/kvm` exists but is `root:systemd-resolve 660`; `agnib` cannot use it, so QEMU runs in TCG software emulation | Accept TCG; label all timings "QEMU TCG emulation" | 13 Dec check |
| WSL stops an idle distro and clears `/tmp` | Keep scripts and logs in `~/logs/` | 13 Dec observation |
| Nested quoting in `wsl -e bash -c '...'` from PowerShell breaks | Write scripts to files and run `wsl -d Ubuntu-24.04 -e bash <script>` | 12–13 Dec observation |
| Guest `/dev/shmem` is mounted `noexec`; `/tmp` → `/data/var/tmp` | Put executables in `/data/home/root/` | 13 Dec observation |
| Guest has no `sha256sum` | Use `openssl dgst -sha256`, plus toybox `sha1sum`/`md5sum` | 13 Dec observation |
| `io-sock` / `io-usb-otg` retry loop logs `iousb0: IOUSB rw connect failed` about once per second | Unrelated to the project; filter it from `slog2info` | 13 Dec observation |
| Kiro IDE refuses to start a host server (e.g. `udp_echo.py`) with a plain background execute | Start servers with the background-process tool and confirm with `ss -lunp` before testing | 13 Dec, UDP gate run 1 |
| CPython float32 round trip sets the quiet bit of a signaling NaN (Python decode → re-encode not bit-exact for sNaN only) | Documented in `host/saros/wire.py`; pinned by tests; C codec preserves all bits | 13 Dec, step 4 |
| `/data/home/root/saros` on the v0.1 VM copy holds uploaded binaries; it persists across reboots of that copy only | Re-upload after making a new copy from pristine | 13 Dec |
| Copied planning docs list SO-ARM100 licence as "BSD-3-Clause [S]" | Wrong: verified Apache-2.0 (`evidence/v0.1/step5_model/05_licence_record.md`); copied docs left unedited | 13 Dec, step 5 |
| MuJoCo 4.1 Python enums (`mjtGain`, …) are not iterable | Use `mujoco.mjtGain(value).name` | 13 Dec, step 5 |
| ~~SO-101 actuators: kp 998.22 with forcerange ±2.94 → force saturates at ~2.9 mrad error~~ **Resolved 13 Dec (I1):** not a problem for this trajectory; max hold error 0.57 mrad | ~~Possible steady tracking error on gravity-loaded joints; to be measured in step 6~~ Measured in I1 | 13 Dec, model check; I1 |
| verify_run v1 could not detect a wrong echo_sim_step inside a hold window (targets identical) | verify_run v2: echo monotonic, never future, sim-vs-controller two-sided echo check; negative controls in `step6_regression.sh` | 13 Dec, step 6 |
| QNX `isfinite()` calls `__isfinitef` from `libm.so.3`; host gcc inlines it. Compile-only checks (`-c`) do not catch the missing library | Link QNX binaries that use `saros_clamp.c` with `-lm`; QNX checks should link, not only compile | 13 Dec, step 7 |
| saros-ctrl accepts states only from the configured host:port; ~~assumes QEMU NAT presents replies as from 10.0.2.2:50000 (not yet verified)~~ **verified in I5: foreign_rx = 0** | ~~Check `foreign_rx` in the step 8 summary~~ No change needed | 13 Dec, step 7 [I] → step 8 [T] |
| **saros-ctrl runs at priority 10, not 50, after the first timer pulse** (`pidin` 10f): `SIGEV_PULSE_PRIO_INHERIT` delivers the pulse at the process's creation priority and the channel inherits it | ~~**Open, fix pending approval**~~ **Resolved 13 Dec (step 8b):** pulse priority = cfg.prio + `_NTO_CHF_FIXED_PRIORITY`; per-pulse check of `sched_curpriority` (exit 3 on loss); `pidin` 50f ×3; negative control exits 3 | 13 Dec, step 8 [T][V] → step 8b [T] |
| `sched_param.sched_priority` is the *assigned* priority; the running priority is `sched_curpriority` (generated by a macro in `sys/target_nto.h`, so a literal grep for it finds nothing) | Check `sched_curpriority` for run-time priority | 13 Dec, step 8b [V] |
| `make -C qnx clean` deletes all QNX build outputs (incl. the TEST-ONLY binary) | Rebuild needed targets after `clean` (upload script does this) | 13 Dec, step 8b |
| `git diff --cached` without any commit compares against an empty tree (every file "changed") | Use file times or recorded hashes for "unchanged" checks until the first commit | 13 Dec, step 8b |
| `tools/qnx_serial.py` appends `; echo marker`: a guest command ending in `&` is a ksh syntax error | Launch background jobs as `( ( cmd ) & )` | 13 Dec, step 8 |
| The simulator's reply to the controller's last action arrives after the controller's final cycle (states_rx = states_sent − 1) | Expected; cross-check v2 allows exactly this | 13 Dec, step 8 |
| `ls /usr/lib/ldqnx-64.so.2` says "No such file" in the guest, yet binaries with that interpreter run | Observation only; loader is `/proc/boot/ldqnx-64.so.2` | 13 Dec, step 8 |
| Scripts in `scripts/` are mode 644; `scripts/x.sh` fails with "Permission denied" | Run them as `bash scripts/x.sh` (README does) | 13 Dec, step 9 README check attempt 1 |
| QNX loop timing under QEMU TCG varies run to run with the same binary and commands: max period 13.178 ms (step 8b) vs 22.784 ms with 3 missed states (step 9) | Report each run's numbers; no real-time claims; compare only runs under identical conditions | 13 Dec, step 9 |

## 7. Results so far (only measured values; label QEMU emulation)
~~_None yet._ (No timing measurements taken. v0.0 results are functional only; see `evidence/v0.0/INDEX.md`.)~~ (superseded 13 Dec, step 9; v0.0 results remain functional only)

| Run | Result | Timing [QEMU TCG emulation unless stated] | Evidence |
|---|---|---|---|
| UDP gate (step 3) | 100/100 echoed | RTT min/mean/max 0.618 / 2.157 / 3.287 ms | `evidence/v0.1/step3_udp_gate/` |
| api_probe pulses (step 2) | 200 pulses at prio 50 | interval min/mean/max 9.028 / 9.999 / 10.948 ms | `evidence/v0.1/api_verification.md` |
| I1 host-only (steps 6–9) | PASS, max hold error 0.57 mrad | host Python, not QNX | `evidence/v0.1/step6_i1/` |
| I5 step 8 (prio 10, defect) | PASS | period max 54.6 ms, overrun max 67.7 ms | `evidence/v0.1/step8_integration/i5_run2/` |
| I5 step 8b (prio 50) | PASS, cross-check 10/10, priority 6000/6000 | period 6.932 / 10.0000 / 13.178 ms, overrun max 3.1 ms, 0 missed | `evidence/v0.1/step8b_priority_fix/i5_run1/` |
| QNX run from README, step 9 (prio 50) | PASS, cross-check 10/10, priority 6000/6000 | period 3.994 / 10.0024 / 22.784 ms, overrun max 14.4 ms, 3 missed states | `evidence/v0.1/step9_final/readme_check_attempt2/` |
| I7d NaN/Inf targets (step 8b) | 0 non-finite sent of 999; 99 rejected | one stall of about 29 ms | `evidence/v0.1/step8b_priority_fix/i7_run1/` |

The QNX-run controller log is packet-derived (not independent), so two-sided P3 is not independently verified for QNX runs.

## 8. Open questions (move to Decisions when answered)
- Control rate final value (100 Hz start)?
- Record every cycle and downsample on export, or record at dataset fps?
- Exact alignment metric definition (see `10_RISKS_AND_OPEN_QUESTIONS.md`)?
- Team size and roles?
- rt-arm repo URL and licence (research task R1)?
- Apply the `--cpu max,-avx2` SSH fix later, or stay on serial console for the whole project? (13 Dec)
- ~~Repo location: scaffold inside `C:\QNX HACKATHON` or a separate `c:\qnx-demo-recorder\`? (13 Dec)~~ Answered: `~/saros` in WSL (see Decisions)
- ~~Does guest→host UDP to 10.0.2.2 work under QEMU user networking (research task R5)? (13 Dec)~~ Answered: yes, 100/100 (see Tried)
- ~~Git identity (name, email; repo-local or global) for the first commit? (13 Dec)~~ Answered 13 Dec: Agnibha Paul, noreply email, repo-local (see Decisions)
- ~~Should `saros-ctrl` reject non-finite (NaN/inf) targets before clamping? (13 Dec, step 5/7)~~ Answered: yes, whole-vector rejection with hold (see Decisions)

## 9. Next steps (overwrite at end of each session)
1. **User approves the push** of `main` (first commit `33db2de2…` + docs commit) to `origin` `https://github.com/Leastcare/Saros.git`, after GitHub authentication is set up. No force-push.
2. Phase 2 (v0.2 recorder) planning only after explicit approval.

## 10. Session log (append; one entry per session)
| Date / time (IST) | Agent / person | What was done | Files changed |
|---|---|---|---|
| 11–12 Dec | Kiro (research chat) | Rules verified, competitors analysed, idea chosen, context pack written | `docs/context/*` |
| 12 Dec ~21:00 – 13 Dec ~12:00 | Kiro (setup chat) + user | Spec written (requirements, design, tasks). WSL 24.04 verified; host deps, `libsecret-1-0`, Software Center and SDP 8.0 installed (user). Image built, guest booted under QEMU TCG. sshd crash diagnosed (QEMU 8.2.2 `VINSERTx128` bug), fix not applied. Hello World run in guest over the serial console with hash verification. v0.0 achieved for boot and execution; SSH unresolved | `.kiro/specs/demo-recorder/*`, `evidence/v0.0/**`, `Context/PROGRESS_CONTEXT.md`; WSL: `~/qnxvm*`, `~/coreanalysis/`, `~/logs/` |
| 13 Dec ~12:15 – ~13:40 | Kiro (SAROS chat) + user | Phase 1 plan approved (SAROS name). Steps 1–4: repo `~/saros` with byte-identical copies; QNX API verification (headers, qcc, guest run); UDP gate PASS (100/100); wire format SRST 100 B / SRCM 64 B in C and Python, C↔Python byte-compatible; tests U1, U2, U3, U7 pass (run3). Not committed | `~/saros/**` (new), `docs/context/PROGRESS_CONTEXT.md` (this copy); WSL: `~/qnxvm_v01`, `~/saros-venv` |
| 13 Dec ~19:30 – ~20:15 | Kiro (SAROS chat) + user | Git checkpoint: read-only staging audit (522 files; no private keys, tokens, credentials, ELF binaries, VM images or core dumps; `.gitignore`/`.gitattributes` working); 139 copied files restaged 100755 → 100644 (contents and blob ids unchanged; integrity re-check OK); repo-local identity Agnibha Paul; `origin` added; **first commit `33db2de2b0c8e66c8bebe978fccab7b0e729545c`** (522 files, tree == staged index); this docs-only commit records it. Not pushed | `docs/context/PROGRESS_CONTEXT.md`, `evidence/v0.1/INDEX.md` (docs commit); file modes of `evidence/v0.0/**`, `docs/{context,context_root_legacy,spec}/**` (first commit); `.git/config` (local) |
| 13 Dec ~16:50 – ~17:20 | Kiro (SAROS chat) + user | Step 9: fresh-venv install check (exact pins, pytest 34/34); README "Build and run" section with checked blocks; README check attempt 1 failed (scripts called without `bash`, README fixed), attempt 2 passed end to end incl. QNX run (P1–P6 PASS, priority 6000/6000, hashes reproduced; TCG max period 22.784 ms, 3 missed states); final integrity audit 28 OK / 0 FAIL; INDEX acceptance table (A1–A11 met); this file updated (state, results, decisions, tried, known issues). Not committed | `README.md`, `scripts/step9_{venv_check,readme_check,integrity}.sh`, `evidence/v0.1/step9_final/**`, `evidence/v0.1/step6_i1/step9_readme/`, `evidence/v0.1/INDEX.md`, this file |
| 13 Dec ~16:05 – ~16:30 | Kiro (SAROS chat) + user | Step 8b: docs/headers verified; saros-ctrl priority fix + per-pulse `sched_curpriority` check + exit 3; TEST-ONLY negative-control build; -Werror build; regression C + pytest 34/34 + I1; deploy attempt 1 not performed (binary removed by `make clean`), attempt 2 SHA-256 MATCH ×2; I5 PASS with pidin 50f ×3 and 6000/6000 checks; I7 PASS; negative control exit 3. Not committed | `qnx/ctrl/saros_ctrl.c`, `qnx/Makefile`, `scripts/{fix_prio_*,step8b_*}.sh`, `evidence/v0.1/step8b_priority_fix/**`, `evidence/v0.1/step6_i1/after_step8b_run1/` |
| 13 Dec ~15:38 – ~15:55 | Kiro (SAROS chat) + user | Step 8: deployed saros-ctrl (SHA-256 match); I5 run1 harness failure, run2 PASS (all six joints, exact pairing, foreign_rx 0); cross-check v1 FAIL (my expectation) → v2 PASS; I6 pidin 10f → root cause SIGEV_PULSE_PRIO_INHERIT (defect, unfixed); I7 error paths PASS incl. NaN/Inf. New `qnx_run_adapter.py`, `fault_server.py`; verify_run prints the controller-log source note. Not committed | `host/saros/{qnx_run_adapter,verify_run}.py`, `tools/fault_server.py`, `scripts/step8_*.sh`, `evidence/v0.1/step8_integration/**` |
| 13 Dec ~15:15 – ~15:35 | Kiro (SAROS chat) + user | Step 7: `qnx/ctrl/saros_ctrl.c` (verified APIs only, shared wire + filter code), Makefile `ctrl-qnx`; build run1 link failure (`__isfinitef`), run2 clean with `-lm`; binary inspected (interpreter, NEEDED libs in IFS, imports, no forbidden APIs); regression C + pytest 34/34 + I1 PASS. Not deployed, not run. Not committed | `qnx/ctrl/saros_ctrl.c`, `qnx/Makefile`, `scripts/step7_*.sh`, `evidence/v0.1/step7_ctrl/**`, `evidence/v0.1/step6_i1/after_step7_run2/` |
| 13 Dec ~14:30 – ~14:55 | Kiro (SAROS chat) + user | Step 6: `sim_server.py`, `fake_ctrl.py`, `verify_run.py` (v2), `run_i1.sh`; I1 host-only 100 Hz 60 s PASS twice (all 6 joints < 0.05 rad, max 0.57 mrad; exact pairing; 0 bad packets); verifier negative controls; regression 34/34 + C. Not committed | `~/saros/host/saros/*`, `scripts/{run_i1,step6_*}.sh`, `evidence/v0.1/step6_i1/**` |
| 13 Dec ~13:50 – ~14:25 | Kiro (SAROS chat) + user | Step 5: MuJoCo 4.1.0 in `~/saros-venv`; SO-101 licence chain verified (Apache-2.0), vendored unmodified @ `526cc497`; model verified; `saros_limits.h`, command filter/clamp (non-finite rejection rule), `limits.py`, `demos.py` (trajectory only); C test_clamp 161/161; pytest 34/34 (U1–U6). Not committed | `~/saros/{qnx/common,host/saros,host/tests,third_party,NOTICE,README.md,.gitattributes,evidence/v0.1/step5_*}`; WSL: `~/saros-staging/` |
