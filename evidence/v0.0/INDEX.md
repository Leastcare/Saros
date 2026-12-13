# v0.0 Evidence Index (QNX 8.0 environment bootstrap)

## Current status (2026-12-13 ~11:25 IST)
| v0.0 criterion | Status | Evidence |
|---|---|---|
| QNX 8.0 guest boots in QEMU (TCG `--cpu max`, 2 vCPU, 1 GB) | **Met** [T] | `serial_run/qnx_console_boot5.log`, `serial_run/qemu_command_boot5.txt` |
| `uname -a` from inside the guest | **Met** [T], via serial console | `uname.txt` |
| QNX-targeted executable built with qcc | **Met** [T] | `hello.log` |
| Executable runs inside the guest | **Met** [T]: SHA-256/SHA-1/MD5 match host; output `Hello from QNX!`, exit 0 | `hello.log`, `serial_run/run_batch3_verify_run.log` |
| SSH | **NOT met / unresolved** [T] | `boot/`, `boot/diagnosis/`, `boot/ed25519_workaround/` |

**Access channel for the test: QEMU serial console (host-local Unix socket), not SSH.**
**SSH remains unresolved:** stock image `sshd` crashes at start-up loading the RSA host key; with an ed25519-only host key (a workaround, not a root-cause fix) it starts but crashes on the first incoming connection. Root cause unknown. See `boot/diagnosis/DIAGNOSIS.md` and `boot/ed25519_workaround/RESULT.md`.

~~Status at 2026-12-13 ~10:40 IST: image BUILT; guest NOT yet booted; SSH NOT yet tested; Hello World NOT yet run in the guest. v0.0 is not complete.~~ (superseded by the table above)

Labels: [T] tested on this machine, [V] verified in installed docs/help, [I] inference, [U] unverified.

## Environment (Ubuntu-24.04 distro only; Ubuntu 26.04 and .wslconfig untouched)
| Item | Value | Label |
|---|---|---|
| Host | Windows 11, WSL2, Ubuntu 24.04.5 LTS (noble), user agnib, kernel 6.18.58.1-microsoft-standard-WSL2 | [T] |
| WSL memory | 3.5 GB RAM, 1 GB swap, no .wslconfig | [T] |
| QNX Software Center | 2.0.4, installer SHA-256 5695a0ec8a1fd91840753b2cba86a9325f6052d4f69c757166cc61b09bcbe507 | [T] |
| QNX SDP | 8.0 at /home/agnib/qnx800 (package set com.qnx.qnx800.*); "Build 141" per user report | [T] / [U] build number |
| qcc | targets incl. 12.2.0 gcc_ntox86_64 (default) | [T] |
| QEMU | 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.20) | [T] |
| gcc / make / git | 13.3.0 / 4.3 / 2.43.0 | [T] |
| WSL2 as QNX host | Not listed as supported in the mkqnximage docs (docs list Ubuntu + QEMU + x86-64) | [V] / [U] for WSL2 |

## Cross-compiled Hello World (NOT proof of execution in QNX)
- Source `~/qnx-test/hello.c` prints `Hello from QNX!`.
- `file`: ELF 64-bit x86-64, dynamically linked, interpreter `/usr/lib/ldqnx-64.so.2` (QNX loader), so it is a QNX-targeted binary and cannot run on Linux [T].
- SHA-256 095ee69618ffab158e7c4c7ae260f1c3cb08dcd900048708b1c78d2babf26d51 [T].
- Execution inside the guest: ~~not done yet~~ **done 2026-12-13 ~11:22 IST over the serial console; see `hello.log`.**

## Image build (stage 2)
- Directory `~/qnxvm` (new), key `~/.ssh/id_ed25519` (new, no passphrase, lab VM only; private key NOT stored here). Public key fingerprint: SHA256:SHctcpNlqHHxhaJdDoiActL141vEhBFQU/6T7wUeAw8 [T].
- Command: `mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub --hostname=qnxdr --ram=1G --cpu=2 --noprompt --build`. Exit code 0 [T]. No `--force`, `--wipe` or `--run` used.
- Outputs [T]: `output/ifs.bin` (10,930,920 B, SHA-256 aa9d9bbd5f4b88d5b58cafad0bb1050e3fcc751a181598f2f58e839a2fcbfbe5), `output/disk-qemu.vmdk` (descriptor, SHA-256 1948ec4e...a75d3) pointing at the 150 MiB flat file `output/disk-qemu` (relative path, so QEMU must run from `~/qnxvm`).
- Generated startup scripts show: io-sock with vtnet_pci (virtio-net), dhcpcd, sshd and qconn started at boot, serial console on ser1 [T, read from files].
- Default guest users: root, qnxuser, user1..user6 with password = username (documented as deliberately insecure) [V].

## Decisions recorded
- Run mode: TCG software emulation (`--cpu max`). `/dev/kvm` exists but is root:systemd-resolve 660 and not writable by agnib; KVM not enabled [T].
- Networking: the stock `mkqnximage --run` uses a QEMU bridge (br0/virbr0, dnsmasq, setuid helper, needs sudo). Not used. Direct QEMU launch with user-mode networking and `hostfwd=tcp:127.0.0.1:2222-:22` works at the network level: guest leased 10.0.2.15, default route via 10.0.2.2, QEMU listens on 127.0.0.1:2222 only [T]. Guest-to-host UDP not yet tested.
- Access: serial console on a host-local Unix socket (mode 600) is the working channel. SSH unresolved.

## Files
- `image_build/mkqnximage_build.log`, `build_verification.txt`, `mkqnximage_local_options.txt`
- `image_build/generated_startup.sh`, `generated_start_net.sh`, `generated_post_startup.sh`
- `image_build/stage2_build.sh`, `stage2_verify.sh` (exact commands run)
- `install_logs/apt_*.log`

- `boot/` boots 1 to 2 (stock image, sshd crash), `boot/diagnosis/` RSA crash isolation and qemu64 attempt (no boot), `boot/ed25519_workaround/` workaround attempt
- `serial_run/` Hello World transfer and execution over the serial console (boot 5), all commands and raw logs
- `uname.txt`, `hello.log` (required v0.0 files)

## Host-side image copies (WSL `~/`, not in the repo; each with SHA256SUMS)
- `qnxvm_pristine/` original build (verified unchanged after every step)
- `qnxvm/` boots 1 to 2; `qnxvm_boot2_preserved/` read-only disk with the RSA start-up `sshd.core`
- `qnxvm_test/` qemu64 attempt; `qnxvm_ed25519/` and `qnxvm_ed25519_preserved/` (connection-time `sshd.core`)
- `qnxvm_serialrun/` and `qnxvm_serialrun_preserved/` Hello World run

## ~~Still required for v0.0~~ (superseded)
~~1. Boot the guest in QEMU (TCG), capture console log. 2. `uname -a` from inside the guest -> `uname.txt`. 3. SSH login. 4. Copy `hello` into the guest and run it -> `hello.log`. 5. Record QEMU command line used.~~
Done except item 3 (SSH), which remains unresolved.
