# ed25519-only host key workaround (Option 3) result: partial. sshd now starts, SSH still fails

Date: 2026-12-13, ~05:41-05:48 UTC (~11:11-11:18 IST). Labels: [T] observed, [I] inference, [U] unverified.

**This is a workaround, not a root-cause fix.** The crash with the RSA host key (see `../diagnosis/DIAGNOSIS.md`) remains **unexplained**. The workaround also did **not** make SSH work.

## Procedure (all on a separate working copy)
1. `~/qnxvm_ed25519/output/` copied from `~/qnxvm_pristine` (hashes verified equal). Pristine never modified (re-verified OK at the end). [T]
2. Boot 4a, unmodified, `--cpu max`, TCG, 2 vCPU, 1 GB, user-mode net, `127.0.0.1:2222`: same `Memory fault (core dumped)` at `---> Starting sshd` (baseline reproduced on a fresh copy). [T] `qnx_console_boot4a.log`
3. `/system` is a writable qnx6 partition (touch test rc=0, removed). [T] `work_batch1.log`
4. Change in the guest, `work_batch2.log` [T]:
   - backup `/system/etc/ssh/sshd_config.orig` (728 B, 16 lines);
   - new `sshd_config` = original minus the single line `HostKey /data/var/ssh/ssh_host_rsa_key` (689 B, 15 lines; diff shows only that line removed);
   - no PAM, ASLR, or other config change;
   - `sshd -ddd -t` with the new config passes (`private host key #0: ssh-ed25519 SHA256:9swABY...`, `pack_config: done`).
   - `sync; sync`, then VM stopped.
5. Boot 4b (same disk, same QEMU args): the console shows `---> Starting sshd` with **no Memory fault**; `slog2info` shows
   `sshd[245776-1]: Server listening on 0.0.0.0 port 22` and `... on :: port 22` at 05:44:59. [T] `qnx_console_boot4b.log`, `work_batch3.log`

## SSH test (from Ubuntu-24.04), `ssh_test2.sh`
```
ssh -v -p 2222 -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=20 \
    -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=~/logs/known_hosts_qnx root@127.0.0.1 'uname -a'
```
Result [T]: exit 255,
```
debug1: Connection established.
kex_exchange_identification: Connection closed by remote host
Connection closed by 127.0.0.1 port 2222
```
(Boot 2 gave `Connection reset by peer`; this one is a clean close: `sshd` accepted the TCP connection then closed it.)

## Guest state immediately after the failed connection, `work_batch3.log` [T]
- `pidin arg`: **no sshd process** any more (only qconn).
- `/data/var/dumper/sshd.core` re-written at 05:46 (7,950,336 B, vs 7,884,800 B from the RSA crash): **sshd crashed again, this time when handling the incoming connection.**
- `netstat -an`: no listener on port 22 (only 8000, i.e. qconn).

## Interpretation
- The ed25519-only config stops the **startup** crash. [T]
- `sshd` now crashes on the **first connection** instead. Where it crashes (listener, `sshd-session`, `sshd-auth`, key exchange) is not established. [U]
- That two different `sshd` code paths fault under this setup makes a shared cause more likely than a single bad key [I, untested]: e.g. OpenSSL/OpenSSH code using a CPU feature emulated incorrectly by QEMU TCG `--cpu max`, or a defect in this QNX OpenSSH 10.4 / OpenSSL 3.0.22 build.

## Preserved
- `~/qnxvm_ed25519_preserved/` read-only copy of this disk including the connection-time `sshd.core` (SHA256SUMS copied here).
- `~/qnxvm_boot2_preserved/` (RSA-startup core), `~/qnxvm_pristine/` (verified), `~/qnxvm`, `~/qnxvm_test` unchanged by this step.
- VM stopped; port 2222 free.

## v0.0 status
NOT met: SSH does not work, so `uname -a` over SSH and Hello World in the guest were not attempted.
