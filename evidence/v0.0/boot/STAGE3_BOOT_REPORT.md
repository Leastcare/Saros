# Stage 3 boot report (2026-12-13, boot started 05:15:56 UTC = 10:45:56 IST)

Labels: [T] tested, [V] verified in installed files, [I] inference, [U] unverified.

## Result
| Check | Result | Label |
|---|---|---|
| QNX 8.0 guest boots under QEMU 8.2.2 TCG (`--cpu max`, 2 vCPU, 1 GB) | **Yes.** Console reaches `Startup complete`. | [T] |
| Guest `uname -a` | `QNX qnxdr 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64` | [T] |
| Source of that line | The guest's own IFS boot script runs `uname -a` after `Startup complete` (`output/build/ifs.build` line 43). It is real guest output captured on the serial console. It was NOT obtained over SSH. | [V] |
| QEMU forward | Listening only on 127.0.0.1:2222 (`ss -ltnp`) | [T] |
| SSH | **Fails.** TCP connects to QEMU, then `kex_exchange_identification: read: Connection reset by peer` | [T] |
| Cause (observed) | Console shows `---> Starting sshd` followed by `Memory fault (core dumped)`. No sshd is listening on guest port 22. | [T] |
| Root cause of the memory fault | Not yet known. The old tutorial attributes the stock sshd crash to PAM on 8.0, but that is not verified for this image. | [U] |
| Console warning | `System behaves poorly without PCID support.` (TCG `--cpu max`) | [T] |

## Not done
- No SSH workaround applied. Generated image not modified (pristine copies and SHA-256 in `pristine_image_SHA256SUMS.txt`). The running guest writes to `~/qnxvm/output/disk-qemu` at run time.
- Hello World not copied or run in the guest.

## Files
- `qnx_console_boot1.log` serial console, `qemu_command.txt` exact QEMU command, `ssh_test_attempt1.log` verbose ssh output
- `stage3_prep.sh`, `stage3_boot.sh` scripts used
