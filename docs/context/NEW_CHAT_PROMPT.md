# Prompt for the new chat (paste everything below the line)

---

We are building **Demo Recorder** for the QNX Global Hackathon 2026 (Robotics & Medical). The deadline is **16 Dec 2026 00:30 IST**, and our internal freeze is **15 Dec 18:00 IST**.

Read all files in `docs/context/` first, starting with `00_README_START_HERE.md`. They contain the vision, architecture, verified hackathon rules, prior art, the QNX technical reference, environment setup for this Windows + WSL2 machine, the build plan with gates, the judging strategy, research tasks with repos to reuse, and the risks.

Then:
1. Tell me in five lines what you understood and which milestone we are on.
2. Help me pass **Gate v0.0** first (see `06_ENVIRONMENT_SETUP.md` and `07_BUILD_PLAN_AND_SCHEDULE.md`): QNX licence, SDP 8.0 in WSL2 Ubuntu, QEMU x86_64 image, sshd fix, hello world built with `qcc` and run in the guest. Give me the exact commands one step at a time and wait for my output.
3. In parallel, scaffold the repo exactly as in `02_ARCHITECTURE.md` (Apache-2.0 LICENSE, NOTICE, README skeleton with the QNX-evidence table, `qnx/`, `host/`, `scripts/`, `evidence/`, `third_party/so101/`). Don't write the full code yet.
4. Do research tasks R1 (rt-arm repo) and R4 (LeRobot feature dict test) from `09_RESEARCH_TASKS_AND_BASE_REPOS.md` and report what you found, with evidence labels.

Rules: follow `.kiro/steering/project-context.md`. Don't claim anything works until it has run. Label unverified items. Don't add scope beyond the current milestone.
