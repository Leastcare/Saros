# README check, attempt 1: FAILED (README error), kept as evidence

- Ran 13 Dec 2026 11:28 UTC with `scripts/step9_readme_check.sh` (then without an attempt tag).
- Blocks 2 passed up to the I1 command: `make -C qnx clean test` (test_wire and test_clamp pass, test_clamp 161 checks 0 failures) and pytest `34 passed`.
- `scripts/run_i1.sh step9_readme` failed: `Permission denied` (exit 126). The scripts in `scripts/` are mode 644, and every earlier step ran them as `bash <script>`. The README told the user to run them directly. That was an untested instruction.
- Nothing else ran: the VM was not booted and no run data was created.
- Fix: the README now calls `bash scripts/run_i1.sh`, `bash scripts/vm_boot.sh` and `bash ~/saros/scripts/vm_prepare_v01.sh`, and says the scripts are not executable. File modes were not changed. Rerun: `readme_check_attempt2/`.
