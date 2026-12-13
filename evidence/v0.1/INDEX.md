# SAROS v0.1 evidence index

Labels: [T] tested on this machine, [V] verified in installed headers/docs, [R] run in the QNX guest. All timing numbers are **QEMU TCG software emulation**.

| Step | Status | Evidence |
|---|---|---|
| 1. Repo `~/saros`, docs and v0.0 evidence **copied** (originals untouched, byte-identical), Apache-2.0 LICENSE, README/NOTICE, git init | Done [T]. ~~**Not committed:** no git identity configured~~ Committed 13 Dec ~20:04 IST (see "Repository checkpoint" below) | `integrity_check_after_step3.txt` |
| 2. QNX API verification against SDP 8.0 headers + qcc build + guest run | Done [V][T][R] | `api_verification.md`, `api_headers.txt`, `build_api_probe.log` |
| 3. Guest → host UDP gate | **PASS** [T]: 100/100 echoed | `step3_udp_gate/RESULT.md` |
| 4. Wire format SRST (100 B) / SRCM (64 B), C + Python; tests U1, U2, U3, U7 | **Done [T]**: run3 C 2502/2502, pytest 19/19, qcc compile OK. run1/run2 failures kept and explained | `step4_wire/RESULT.md`, `step4_wire/run1..run3/` |
| 5. MuJoCo 4.1.0 install, SO-101 licence verified (Apache-2.0) and vendored unmodified @ `526cc497`, model verified, limits, command filter/clamp; tests U4, U5, U6 | **Done [T][V]**: C test_clamp 161/161, pytest 34/34 (U1–U6) | `step5_model/RESULT.md`, `step5_tests/run1/` |
| 6. Host-only sim_server + fake_ctrl + verify_run; test I1 (100 Hz, 60 s) | **PASS [T]** twice: all 6 joints track within 0.05 rad (max 0.57 mrad), exact pairing, 0 bad packets; verifier negative controls fail correctly (after one verifier gap was found and fixed) | `step6_i1/RESULT.md`, `step6_i1/run1/`, `run2/`, `regression_run1/`, `regression_run2/` |
| 7. saros-ctrl implementation + qcc build (-Wall -Wextra -Werror) + binary inspection + regression | **Built [T]** (run2; run1 link failure `__isfinitef` fixed with `-lm`); interpreter `/usr/lib/ldqnx-64.so.2`, NEEDED libs all in the guest IFS; regression C + pytest 34/34 + I1 PASS. **Not executed** | `step7_ctrl/RESULT.md`, `step7_ctrl/run1/`, `run2/` |
| 8. Deploy via serial, full QNX run (I5), priority (I6), error paths (I7) | Deploy **PASS**; I5 **PASS** (run2; run1 harness failure kept); cross-check v2 PASS (v1 FAIL: my wrong expectation, kept); I7 **PASS**; **I6 priority NOT MET: pidin shows 10f** (defect: SIGEV_PULSE_PRIO_INHERIT; fix pending approval) | `step8_integration/RESULT.md` |
| 9. Integrity, README, index | ~~Not started~~ **Done [T][R]** (row moved below 8b) | — |

| 8b. Priority fix (pulse priority = cfg.prio, `_NTO_CHF_FIXED_PRIORITY`, per-pulse check of current priority, exit 3 on loss) + reruns | **PASS [T]**: `pidin` 50f ×3, 6000/6000 in-process checks; I5 PASS; cross-check PASS; I7 PASS; negative control exits 3. Failed deploy attempt 1 kept | `step8b_priority_fix/RESULT.md` |

| 9. Final integrity audit (A10); README build/run section, run end to end from the README (A11); this index and PROGRESS_CONTEXT (A11) | **Done [T][R]**: integrity 28 OK / 0 FAIL. README check attempt 1 **failed on a README error** (scripts called without `bash`, kept). Attempt 2: all 6 blocks exit 0; hashes reproduced (`d1328d38…`, `99c695e6…`); I1 PASS; QNX run verify_run P1–P6 PASS, cross-check 10/10, priority 6000/6000 at 50; timing [QEMU TCG emulation] max period 22.784 ms, 3 missed states (worse than step 8b's 13.178 ms). Fresh venv from `host/requirements.txt`: exact pins, pytest 34/34 | `step9_final/RESULT.md`, `step9_final/01_integrity_A10.txt`, `step9_final/02_evidence_manifest_SHA256SUMS.txt`, `step9_final/readme_check/`, `readme_check_attempt2/`, `venv_fresh_install/`, `step6_i1/step9_readme/` |

**Acceptance criteria (plan section 9), final status after step 9.** The full wording of each criterion is in the approved Phase 1 plan in the chat, which is not stored in the repo. The rows below record each result as reported at the end of its step.

| Criterion | Status | Where |
|---|---|---|
| A1–A7, A9 | Met | steps 1–8 rows above |
| A8 (controller runs at SCHED_FIFO 50) | ~~Not met (10f in step 8)~~ **Met** after step 8b: `pidin` 50f ×3, 6000/6000 per-pulse checks; reconfirmed 6000/6000 in the step 9 rerun | `step8b_priority_fix/`, `step9_final/readme_check_attempt2/` |
| A10 (final integrity check) | **Met**: 28 OK, 0 FAIL | `step9_final/01_integrity_A10.txt` |
| A11 (README build/run instructions, evidence index, progress docs) | **Met**: README procedure executed end to end (attempt 2); this index; PROGRESS_CONTEXT updated | `step9_final/RESULT.md` |

Standing limitations: the QNX-run controller log is packet-derived and labelled non-independent, so two-sided P3 is not claimed as independently verified for QNX runs. All timing is QEMU TCG emulation and varies from run to run. SSH is unresolved.

*Superseded by the table above (step 9):* Acceptance criteria status (plan section 9): A1–A9 met (~~A8 not met~~ met after the step 8b priority fix). A10, A11 not yet done. The QNX-run controller log is packet-derived and labelled non-independent.

## Repository checkpoint (added 13 Dec 2026, ~20:15 IST)

| Item | Value |
|---|---|
| First commit | `33db2de2b0c8e66c8bebe978fccab7b0e729545c`, "Initial SAROS v0.1: QNX robotic control and integration evidence", 13 Dec 2026 14:34:59 UTC (~20:04 IST). 522 files, all mode 100644; its tree equals the audited staged index (mode, blob and path for every entry) |
| Follow-up commit | Docs only (this file and `docs/context/PROGRESS_CONTEXT.md`): "docs: record initial v0.1 commit and repository setup" |
| Branch | `main` |
| Remote | `origin` = `https://github.com/Leastcare/Saros.git`. **Not pushed yet** |
| Git identity | Agnibha Paul `<245373298+Leastcare@users.noreply.github.com>`, configured **repo-local only** (`git config --local`); global git config not set or changed |
| Before the commit | Staging audit found no private keys, tokens, credentials, ELF binaries, VM images or core dumps. 139 copied files (`evidence/v0.0` 106, `docs/` 33) restaged from 100755 to 100644 with contents and blob ids unchanged. Integrity re-check: `evidence/v0.0` and copied docs byte-identical to the Windows originals; VM image, SO-101 and run-data hashes OK |

The step 9 integrity audit and manifest describe the tree before these commits. Their "no commit yet" baseline statements remain correct for that time and are left unchanged.

~~Acceptance criteria status (plan section 9): A1, A2, A3, A4, A5, **A6, A7, A9** met. **A8 not met** (priority 10 instead of 50 at run time). A10, A11 not yet done.~~ (superseded by step 8b)
