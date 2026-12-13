# sshd crash diagnosis (boot 2, 2026-12-13 ~05:24-05:30 UTC = ~10:54-11:00 IST)

Labels: [T] tested/observed, [I] inference, [U] unverified. Setup: QEMU 8.2.2 TCG (`--cpu max`), 2 vCPU, 1 GB, user-mode networking, serial console on a host-local Unix socket. No fix, no PAM workaround, no ASLR change applied. Image options unchanged.

## Findings
1. `sshd` is not running after boot; `qconn`, `dumper`, `io-sock`, `ksh` are. [T] (batch1 #2)
2. Crash reproduces on every start, including `/system/bin/sshd -t -f /system/etc/ssh/sshd_config` (config-test mode, no network, no PAM auth). [T] (batch1 #10)
3. `sshd` binary itself runs: `sshd -h` prints usage, `OpenSSH_10.4p1, OpenSSL 3.0.22 25 Aug 2026`. [T] (batch2 #3)
4. `ssh-keygen` (same OpenSSH build) reads both host keys without crashing: ed25519 `-y`, RSA `-l` (3072-bit) and `-y`. [T] (batch2 #4, batch4 #1-2)
5. `sshd -t -f /dev/null` (no host keys) exits normally: "no hostkeys available". [T] (batch2 #5)
6. With `-ddd` and the real config, `sshd` parses all 16 config lines (last: `SshdAuthPath /system/bin/sshd-auth`), then crashes with no further output. [T] (batch3 #2)
7. Isolation: `sshd -t -f /dev/null -h <key>`:
   - ed25519 key only: passes (`private host key #0: ssh-ed25519 ...`, `pack_config: done`). [T] (batch4 #3)
   - **RSA key only: `Memory fault (core dumped)` immediately after config parse.** [T] (batch4 #4)
   - ed25519 + `-o UsePAM=yes`: passes. So PAM is not the cause of this crash. [T] (batch4 #5)
8. Core file written: `/data/var/dumper/sshd.core` (7,884,800 B, root:30), overwritten on each crash; not yet analysed (needs extraction to the host + `ntox86_64-gdb`). [T] (batch2 #1)
9. `slog2info` has no `sshd` crash message. It is dominated by a once-per-second `io-usb-otg` / `iousb0: IOUSB rw connect failed ... attach returned 6` retry loop from `io-sock` (unrelated; consumes some CPU under TCG). `dhcpcd` added default route via 10.0.2.2, so guest networking is up. [T] (batch1 #9, batch2 #2)
10. A manual foreground `sshd -D -e` needs an absolute path ("sshd requires execution with an absolute path"); with `/system/bin/sshd` it produced an empty log and exited (crash). [T] (batch2 #8, batch3 #1)

## Corrections to earlier statements
- I first read the `LD_DEBUG` trace as "crash right after `dlopen(libcrypto)`". Wrong: that `dlopen` is an early normal startup step (trace line 102 of 132); the crash is after config parsing. (batch3 #3-4)
- The old tutorial attributes the stock sshd crash to PAM. For this image and the `-t` path, finding 7 shows PAM is not involved.

## Root cause: not established
Crash is in `sshd`'s RSA host-key handling; why `ssh-keygen` handles the same key and `sshd` does not is unknown. Candidates [I, untested]:
- (a) an OpenSSL RSA/bignum code path using a CPU feature that TCG `--cpu max` emulates incorrectly;
- (b) a defect in this QNX build of OpenSSH 10.4 RSA host-key loading.
Neither is confirmed. The core dump backtrace would discriminate.
