# Step 9: final integrity audit (A10), README build/run, evidence index and progress docs (A11)

Date: 13 Dec 2026, ~16:55–17:20 IST (11:25–11:50 UTC). Agent: Kiro (SAROS chat). Nothing committed. Git identity not set.

Labels: [T] tested on this machine, [R] run in the QNX guest. All timing is **QEMU TCG software emulation**.

## A10: final integrity audit: PASS (28 OK, 0 FAIL) [T]

Script `scripts/step9_integrity.sh`, output `01_integrity_A10.txt`. The baseline for "unchanged" inside the repo is the git index as staged at the end of step 8b. There is no commit yet, so the script uses `git diff` (working tree vs index), not `git diff --cached`.

- **VM images:**
  - `~/qnxvm_pristine` and the three `*_preserved` copies all match their own SHA256SUMS.
  - Those hashes equal the hash files recorded in `evidence/v0.0`.
  - `ifs.bin` is still `aa9d9bbd…fbe5`.
- **Windows originals:**
  - `evidence/v0.0` is identical to the Windows originals (106 files).
  - The copied docs are identical to their Windows originals: `docs/context` 15 files (the maintained PROGRESS_CONTEXT.md is excluded), `docs/context_root_legacy` 13 files, `docs/spec` 3 files.
  - The Windows PROGRESS_CONTEXT.md is still `38bc6b79…ccf4a`. No `.wslconfig` exists.
- **Vendored model:** the staging clone HEAD is `526cc497…`. The file set equals upstream (26 files), and every file is byte-identical to its upstream blob.
- **Historical evidence:**
  - No tracked evidence file was modified or deleted (323 tracked). `INDEX.md` is excluded because step 9 updates it.
  - Step 6 I1 run1 and step 8 I5 run2 data match their recorded hashes.
  - All failed and superseded run directories are present.
- **Code:**
  - No tracked code, script or licence file was modified since step 8b staging.
  - The SRST/SRCM sizes are 100/64 B, and the `wire.py` format strings are unchanged.
  - Joint limits, gains, tolerance and network source validation are unchanged (covered by the `qnx/` and `host/` diff check).
- **Processes:** no QEMU is running and UDP 50000 is free.
- **Manifest:** `02_evidence_manifest_SHA256SUMS.txt` holds SHA-256 hashes of all 369 evidence files at audit time. It does not cover this RESULT.md or the INDEX.md update, which were written after the audit.

## README build/run (A11, part 1) [T][R]

`README.md` now has a "Build and run (v0.1)" section with exact prerequisites, a results table and limitations. Its runnable blocks are marked `<!-- readme-check -->`. `scripts/step9_readme_check.sh` extracts those blocks and runs them unchanged, in order, in one bash shell with `-e`. The only substitution is the run tag: `T=demo1` becomes `T=step9_readme`.

| Attempt | Result | Evidence |
|---|---|---|
| 1 | **FAILED (README error):** `scripts/run_i1.sh: Permission denied`. The scripts are mode 644, and every earlier step ran them as `bash <script>`. The make/C tests (2502/2502, 161/161) and pytest 34/34 passed before the failure. Nothing else ran | `readme_check/` (NOTE.md) |
| 2 | README fixed (calls the scripts with `bash`; file modes not changed). **All 6 blocks exit 0** | `readme_check_attempt2/` |

Attempt 2 details:
- C tests 2502/2502 and 161/161. pytest 34 passed.
- I1 host-only PASS (`evidence/v0.1/step6_i1/step9_readme/`): all six joints, max hold error 0.57 mrad.
- QNX build reproduced `saros-ctrl` `d1328d38…0da4` and stripped `99c695e6…2355`, the same as step 8b.
- VM boot reached `Startup complete`. Upload `MATCH`.
- QNX run [R]:
  - guest summary `cycles=6000`, all error counters 0, `missed_state_total=3`;
  - `priority: ... checks_passed=6000 first_pulse_current=50 current_min=50 current_max=50`;
  - `saros-ctrl exit=0`.
- Cross-check 10/10 PASS. verify_run P1–P6 PASS on all six joints, max hold error 0.57 mrad.
- The QEMU guest was stopped after sync.

Timing in the attempt 2 QNX run [QEMU TCG emulation]:
- period min/mean/max 3.994 / 10.0024 / 22.784 ms;
- overrun max 14.4 ms, 155 overruns ≥ 1 ms, 144 cycles late by ≥ 1 period;
- 3 missed states; P3 found 3 actions computed from an older state.

This is worse than the step 8b run (max 13.178 ms, 0 missed), with the same binary and commands. It shows TCG run-to-run variation, and the README now states it.

Python environment [T]: `venv_fresh_install/` holds `pip install -r host/requirements.txt` into a new scratch venv (`~/logs/step9_venv_fresh`; `~/saros-venv` was not touched). The installed set equals the pins exactly, and pytest passed 34/34 with that venv.

Not re-run in step 9: apt installs, SDP install, `mkqnximage`, the pristine copy and `vm_prepare_v01.sh`. The README lists them with the commands and logs from v0.0 and steps 4–5.

## Evidence index and progress docs (A11, part 2)

- `evidence/v0.1/INDEX.md`: added the step 9 row and an acceptance-criteria table.
- `docs/context/PROGRESS_CONTEXT.md` (repo copy):
  - updated current state, milestone, Tried, Decisions, Known issues, Results (section 7, previously "None yet"), Next steps and Session log;
  - the stale "Code written" entry (`saros_ctrl.c` "not yet run") is corrected.

## Limitations carried forward

- The QNX-run controller log is derived from SRCM packets and is **not independent**. Two-sided P3 is not claimed as independently verified for QNX runs. The independent guest evidence is the exit summary cross-check.
- All timing comes from QEMU TCG emulation on WSL2 and varies from run to run (13.2 ms vs 22.8 ms max period). There is no real-time claim.
- SSH is unresolved; the serial console is used.
- Results come from one machine.
- The definitions of A1–A11 are in the approved Phase 1 plan from the chat, which is not stored in the repo. The status table in INDEX.md records the result for each criterion, as reported at the end of each step.
