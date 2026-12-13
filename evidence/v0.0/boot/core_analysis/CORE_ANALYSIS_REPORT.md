# sshd core-dump analysis: root cause of both SSH crashes

Date: 2026-12-13 ~06:00-06:25 UTC (~11:30-11:55 IST). Labels: [T] observed on this machine, [V] verified against upstream source/commit, [I] inference not yet tested by experiment, [U] unverified.
Nothing was modified: the pristine image, all preserved images, both cores and the guest binaries have identical SHA-256 before and after (`results/*_hashes_before.txt`, `*_after.txt`). No VM was booted for this analysis. No fix was applied.

## 1. Method
- The cores live inside the qnx6 data partition of the preserved disks. Linux has no qnx6 driver here and the SDP has no extractor, so I wrote a small **read-only** reader (`tools_and_scripts/qnx6_read.py`, opens disks `rb`). Check: extracted file sizes equal the guest `ls` sizes byte for byte (7,884,800 and 7,950,336 for the cores, 695,384 for `sshd`). [T]
- The guest's `sshd`, `sshd-session`, `sshd-auth`, `ssh-keygen` are bit-identical to the SDP copies, so the SDP `.sym` files and libraries match what ran (`results/guest_bin_vs_sdp.txt`). [T]
- Analysis with `ntox86_64-gdb` 14.2 from the SDP, using `sshd.sym` and the SDP `libcrypto.so.3` (with symbols and source line info). [T]
- Core files are NOT copied into this evidence folder (they hold in-memory key-shielding data). Memory bytes printed by gdb are redacted in `results/gdb_*.txt`.

## 2. Findings
### Both cores are the same crash [T]
| | Core 1: RSA host key at start-up (boot 2) | Core 2: ed25519-only, on first connection (boot 4b) |
|---|---|---|
| Signal | SIGSEGV, `si_code` 1 = `SEGV_MAPERR` (checked in `sys/siginfo.h`) | same |
| Fault PC | `sha512_block_data_order_avx2+268` in `libcrypto.so.3` | same |
| Instruction | `vinserti128 $0x1,0x70(%r12),%ymm7,%ymm7` | same |
| Call path | `main` (sshd.c:1617) → `sshkey_shield_private` (sshkey.c:1672) → `ssh_digest_memory` → `EVP_Digest` → `SHA512_Update` → fault | `main` → `server_accept_loop` (sshd.c:1060) → `pack_hostkeys` (sshd.c:670) → `sshkey_private_serialize` → `sshkey_shield_private` → same chain |
| Hashed buffer | 16,384 bytes at `0x1e56fbb000` | 16,384 bytes at `0x493cb72000` |
| Fault address | `0x1e56fbf000` = buffer end | `0x493cb76000` = buffer end |

So the crash is in OpenSSL's AVX2 SHA-512 routine, called when `sshd` "shields" a private host key in memory (SHA-512 over a 16 KiB random prekey). Config, PAM and the RSA key are not involved. This explains why `ssh-keygen` handled the same key and why the ed25519-only config changed *when* the crash happened but not *whether*: with ed25519 only, start-up shielding happened to survive, then `pack_hostkeys` on the first connection shielded again and crashed.

### The faulting access is outside what the instruction should read [T]
- `vinserti128 $1, 0x70(%r12), …` has a 16-byte memory source. It should touch `r12+0x70 … r12+0x7f`.
- In both cores `r12 + 0x80` = fault address = the first byte after the 16 KiB buffer, and that byte's page is unmapped (gdb: `Cannot access memory at address …`; the mapped segment ends exactly at the buffer end in both cores, see `results/load_segments_*.txt`).
- gdb reads the 16 bytes the instruction should read without error; the last byte of the buffer is readable.
- So the instruction read **16 bytes more than its operand size**. Real hardware does not do that.

### Matching upstream QEMU bug [V]
- QEMU 8.2.2 (installed here) decodes `VINSERTx128` with a 256-bit memory operand (`W,qq`, `target/i386/tcg/decode-new.c.inc` line 667). A 256-bit memory operand is loaded by `gen_ldy_env_A0`, which loads two 16-byte halves, at `A0` and `A0+16` (`translate.c`). That is exactly a 16-byte over-read past `r12+0x70`.
- The same table in 10.1.0 and master says `W,dq` (128-bit). It reads `W,qq` in 8.2.2, 9.0.0, 9.1.0, 9.2.0 and 10.0.0.
- Upstream commit `feea87cd6b64` "target/i386: fix width of third operand of VINSERTx128" (Paolo Bonzini, 2025-07-24): says the Intel manual table lists the third operand as Wqq but it is a 128-bit value, and that the bug "is visible when W is a memory operand close to the end of the page". It fixes `79068477686` ("reimplement 0x0f 0x3a, add AVX", 2022) and was found through Linux's poly1305 kunit test.
- Ubuntu 24.04's `qemu-system-x86` is `1:8.2.2+ds-0ubuntu1.20`, the newest in noble/noble-updates/noble-security. Its changelog has no mention of this fix (`results/host_qemu_pkg.txt`). [T]

### Why it only shows now and varies [I]
The over-read faults only when the hashed buffer is the last thing before an unmapped page. That depends on heap layout, so it differs by key type and call site. `sshd` itself is not at fault.

## 3. Attribution
| Component | Verdict |
|---|---|
| QEMU 8.2.2 TCG x86 emulation (`VINSERTx128`) | **Most likely cause** [T]+[V]: observed over-read matches the upstream-confirmed bug exactly |
| OpenSSL 3.0.22 (QNX build) | Not at fault: the instruction is correct (`m128`) |
| OpenSSH 10.4 / `sshd` | Not at fault: correct, just a caller of SHA-512 |
| QNX kernel / ASLR / PAM / config | Not involved |
**Not yet proven by experiment.** The cores show the symptom and the upstream commit explains it, but I have not shown that `sshd` survives once AVX2 is hidden from the guest. That is the test proposed below.

## 4. Proposed fix (NOT applied)
Hide AVX2 from the guest: change `--cpu max` to `--cpu max,-avx2` in the launch command.
- `avx2` is a valid flag and `-cpu max,-avx2` parses in this QEMU (exit 124 = still running when `timeout` stopped it; bogus flag correctly rejected with exit 1). Syntax check only, no guest booted (`tools_and_scripts/cpu_syntax_check.sh`). [T]
- OpenSSL then should not select the AVX2 SHA-512 routine: the dispatcher at `sha512_block_data_order` tests the AVX2 capability bits first (`results/disasm_sha512_dispatch.txt`). The guest's capability word was `0x21dc43a9` (AVX2 bits set) [T]; the resulting path is [I].
- Changes only the QEMU command line. Stock image, stock `sshd_config` (RSA and ed25519), PAM and ASLR all unchanged. Fully reversible.
- Keeps everything else `max` provides, unlike `qemu64`, which gave no console output at all.
- Test plan: new copy of the pristine image, same command except `--cpu max,-avx2`, check boot, `sshd` running, SSH from Ubuntu, `uname -a`, `hello`. If the guest does not boot or `sshd` still crashes, stop and report; no further changes.

Alternatives: build QEMU >= 10.1 from source (not packaged for noble; large build on a 3.5 GB WSL, not advised before the deadline); stay on serial-console access (works today).
Caveat: AVX2 disabled means a different guest CPU than the default `max`. Mention this in the README next to the QEMU command.
