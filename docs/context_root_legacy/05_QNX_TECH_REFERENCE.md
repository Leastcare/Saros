# 05 — QNX 8.0 Technical Reference (verified facts)

## Official QNX 8.0 APIs read directly [V]
| API | Key facts | Doc |
|---|---|---|
| `MsgSend(int coid, const void* smsg, size_t sbytes, void* rmsg, size_t rbytes)` | `<sys/neutrino.h>`, libc. Sender becomes SEND- then REPLY-blocked. The receiver's effective priority may change (priority inheritance) | https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html |
| `MsgReceive()` | Returns rcvid > 0 for a message, 0 for a pulse. Messages are queued in priority order. The rcvid encodes the sender thread and connection | .../m/msgreceive.html |
| `ChannelCreate(unsigned flags)` | Flags include `_NTO_CHF_FIXED_PRIORITY` (disables priority inheritance), `_NTO_CHF_UNBLOCK`, `_NTO_CHF_DISCONNECT`, `_NTO_CHF_PRIVATE`. By default the receiver inherits the sender's priority | .../c/channelcreate.html |
| `MsgSendPulse(int coid, int priority, int code, long value)` | Non-blocking. priority -1 = caller's. Use codes `_PULSE_CODE_MINAVAIL`..`_PULSE_CODE_MAXAVAIL`. Identical pulses may be compressed | .../m/msgsendpulse.html |
| `tracelogger` | Root only; needs instrumented `procnto` (QNX ships only instrumented). `-w` wide mode (priorities), `-s` seconds, `-f` file, `-F` class filters | .../utilities/t/tracelogger.html |
| `traceprinter` | Runs on QNX, Linux, Windows. Thread states include THSEND/THRECEIVE/THREPLY/THMUTEX/THSEM. **Checks for a valid QNX licence** | .../utilities/t/traceprinter.html |

## To verify against SDP headers before use [U]
`timer_create`/`timer_settime` with `SIGEV_PULSE_INIT`, `pthread_setschedparam`/`SchedSet`, `shm_open`/`mmap`, `ClockCycles()`, `name_attach()`/`name_open()`, `ConnectAttach()` (seen in real traces as `CONNECT_ATTACH/39` [V]).

## Kernel trace facts (from a real QNX 8.0.0 x86_64 QEMU trace, kevlint fixtures) [V]
- `SND_MESSAGE`, `REC_MESSAGE` and `MSG_REPLYV` share `rcvid`. `REPLY_MESSAGE` names the client pid/tid.
- Wide mode prints `priority:` and `policy:` on every THREAD event (policy 1 = FIFO, 2 = RR).
- `info->*` in `MSG_RECEIVEV` is sometimes all zero, so don't rely on it.
- Timestamps are CPU cycles. Read `TRACE_CYCLES_PER_SEC` from each file's header.
- User string events lose text when the length is a multiple of 8 and cut at 255 chars (kevlint quirks doc).

## Build and run facts (third-party tutorial, author-replayed 9 Nov 2026) [V/S]
- Compile: `qcc -Vgcc_ntox86_64 -o out file.c`.
- Image: `mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub --build`.
- `uname -a` in the guest showed `QNX ... 8.0.0 ... x86pc x86_64`.
- QNX SDP 8.0's compiler is GCC 12.2 per competitor write-ups [S].

## Host-side libraries
| Library | Use | Licence | State |
|---|---|---|---|
| MuJoCo (Python `mujoco`) | Simulate SO-101 | Apache-2.0 [S] | Read LICENSE |
| SO-101 MJCF, MuJoCo Menagerie `robotstudio_so101` | Robot model (`so101.xml`, `scene.xml`, `scene_box.xml`); needs MuJoCo ≥ 3.1.3 | Apache-2.0 [V README] | https://github.com/google-deepmind/mujoco_menagerie/tree/main/robotstudio_so101 |
| TheRobotStudio SO-ARM100 | Upstream URDF/MJCF | BSD-3-Clause per a Menagerie issue [S] | Credit in NOTICE |
| LeRobot (`lerobot`) | Dataset writer: `LeRobotDataset.create(...)`, `add_frame(dict with 'task')`, `save_episode()`, `finalize()` (required or parquet is invalid) | Apache-2.0 [S] | API [V] https://huggingface.co/docs/lerobot/main/en/api/datasets |
| MCAP (Python `mcap`, C++ header-only) | Optional Foxglove export | MIT [S] | C++ deps lz4/zstd optional; both have QNX ports [V]; not built on QNX by anyone found |

## Timing honesty
QEMU under WSL2 has no KVM, so the CPU is software-emulated (TCG). Never claim real-time numbers from it. Claim only: same setup, same load, design X vs design Y.
