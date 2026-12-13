---
inclusion: always
---

# Project context: Demo Recorder (QNX Global Hackathon 2026)

- **What we are building:** Demo Recorder. A QNX 8.0 real-time controller (in QEMU x86_64) drives a simulated SO-101 arm in MuJoCo on the host over UDP. A separate lower-priority QNX recorder captures every cycle's action and observation, paired exactly by sim step id. Host tools export a LeRobot dataset with a per-episode quality record. A measured comparison against a Linux/Python recorder under CPU load is the evidence.
- **Category:** Robotics & Medical. **Deadline:** 16 Dec 2026 00:30 IST (15 Dec 2:00 PM ET). **Internal freeze:** 15 Dec 18:00 IST.
- **Full context:** `docs/context/` (start with `00_README_START_HERE.md`). Architecture: `02_ARCHITECTURE.md`. Rules: `03_HACKATHON_RULES_AND_SUBMISSION.md`. Plan: `07_BUILD_PLAN_AND_SCHEDULE.md`.

## Progress hand-over (mandatory)
- At the start of every session, read `docs/context/PROGRESS_CONTEXT.md`.
- At the end of every session, and after any milestone, failure or decision, update it following the rules at its top. Commit it with the code.

## Rules to follow while working
- Real QNX 8.0 build and run evidence is mandatory. Commit `uname -a`, build logs and results under `evidence/`.
- Never claim real-time performance from QEMU numbers; label them "QEMU emulation" and claim only relative comparisons.
- No safety, medical or certification claims.
- Credit prior art (Last Second, rt-arm, LeRobot, MuJoCo Menagerie). Don't copy code without a compatible licence; record sources in `NOTICE`.
- Verify QNX API signatures against the installed SDP headers before using them.
- Follow the milestone order v0.0 → v0.5. Don't start stretch work before v0.5 is safe.
- Video under 3 minutes, public on YouTube, no copyrighted music.
- Labels in docs: [V] verified, [T] tested, [S] snippet, [I] inference, [U] unverified.
