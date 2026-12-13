# AGENTS.md — Instructions for any AI coding agent working on this repo

Copy this file to the **repo root**. Many AI coding tools look for an `AGENTS.md` at the root [I]. Claude Code reads `CLAUDE.md` (also provided). Kiro reads `.kiro/steering/`.

## Before you do anything
1. Read `docs/context/PROGRESS_CONTEXT.md`. It holds the current state, what was already tried, and the next steps.
2. Read `docs/context/00_README_START_HERE.md`, then the files it points to as needed (architecture `02`, rules `03`, plan `07`).

## While you work
- Work only on the **current milestone** listed in `PROGRESS_CONTEXT.md`. Don't add scope.
- QNX 8.0 is not Linux. No `epoll`, `signalfd`, `timerfd`, `sched_setaffinity`, Adaptive Partitioning or `ClockPeriod()`. Verify QNX APIs against the installed SDP headers.
- Don't claim anything works until it has run. Put evidence (logs, `uname -a`, results) in `evidence/`.
- QEMU timings are emulated. Claim only relative comparisons.
- No safety, medical or certification claims.
- Credit sources and licences in `NOTICE`.

## When you finish a session, or after anything important
Update `docs/context/PROGRESS_CONTEXT.md` following the rules at its top:
- overwrite "Current state" and "Next steps";
- append to "Tried", "Decisions", "Known issues" and "Session log" with IST time and your agent name;
- commit it together with the code.

## Hard deadline
Submit by **15 Dec 2026 18:00 IST** (official deadline 16 Dec 00:30 IST).
