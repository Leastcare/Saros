# deploy attempt 1 (not performed)

Written 13 Dec 2026 ~16:30 IST, after the fact (an earlier attempt to write this note from a PowerShell one-liner did not create the file).

`scripts/step8b_upload.sh` stopped before uploading anything: `ntox86_64-strip: 'qnx/build/qnx/saros-ctrl-faultprio': No such file`.
Cause: the regression stage of `scripts/step8b_build.sh` runs `make -C qnx clean host-test`, which deletes `qnx/build/qnx/`, and then rebuilds only `ctrl-qnx`, so the TEST-ONLY binary built earlier in the same script was gone.
Fix: `step8b_upload.sh` now rebuilds the TEST-ONLY binary if missing. The rebuild reproduced the build_run1 hash exactly (`12832e7f…2040`). Upload done in `../deploy_attempt2/` (both binaries SHA-256 MATCH).
Only file from this attempt: `boot_console_tail.txt`.
