# Option 2 result: CPU model qemu64 instead of max (boot 3, started ~05:33 UTC = ~11:03 IST)

Labels: [T] observed, [I] inference, [U] unverified.

## What was done
- Flushed the boot-2 guest (`sync; sync`, marker returned), stopped it, preserved its disk (contains `/data/var/dumper/sshd.core`) read-only in `~/qnxvm_boot2_preserved/` (SHA256SUMS saved as `boot2_preserved_disk_SHA256SUMS.txt`). [T]
- `~/qnxvm_pristine/` unmodified: ifs.bin, disk-qemu, disk-qemu.vmdk all match their original SHA-256. [T]
- New test dir `~/qnxvm_test/output/` copied from pristine; hashes identical to pristine before boot. [T]
- Booted from `~/qnxvm_test` with the only change `-cpu qemu64` (was `--cpu max`). Still TCG, 2 vCPU, 1 GB, user-mode networking, `hostfwd=tcp:127.0.0.1:2222-:22`, serial on a host-local Unix socket. Exact command: `qemu_command_boot3.txt`. [T]
- No rebuild, no config change, no ASLR/PAM change.

## Result: the guest did not boot at all, so the sshd question is untested
| Observation | Value | Label |
|---|---|---|
| Serial console output after 3m03s | 0 bytes (`qnx_console_boot3_qemu64.log` is empty) | [T] |
| Same image, `--cpu max` | first console line within seconds, "Startup complete" in ~40 s | [T] (boot 1 and 2) |
| QEMU process | running, ~99.5% of one host CPU (normal for TCG), 3m02s CPU time | [T] |
| Passive probe (one CR sent to console socket, 8 s read) | 0 bytes back, no shell | [T] |
| sshd | never reached; cannot say whether it would crash | n/a |

Interpretation [I, untested]: the QNX x86_64 kernel/startup likely needs CPU features that the `qemu64` model does not provide, so it stalls before printing anything. Not confirmed; no QEMU error text was available (the background process output was not retrievable).

## Stopped, per instruction
Test VM stopped with SIGTERM (nothing to preserve in it). Port 2222 free, no QEMU running. No further workaround tried.

## State of directories
- `~/qnxvm` : boot-1/2 working copy (contains the core), unchanged by this step
- `~/qnxvm_pristine` : original build, verified
- `~/qnxvm_boot2_preserved` : read-only disk with `sshd.core`
- `~/qnxvm_test` : test copy used for the qemu64 attempt
