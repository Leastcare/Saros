# Demo Recorder — Project Context Pack (start here)

Prepared 12 Dec 2026, 20:05 IST, from the research in `c:\qnx start\`. This folder holds everything a new chat, or a new team member, needs to start building without re-reading the research.

**Project:** Demo Recorder, training-ready robot data from QNX 8.0.
**Hackathon:** QNX Global Hackathon 2026 (Devpost).
**Category:** Robotics & Medical.
**Deadline:** 15 Dec 2026, 2:00 PM ET = **16 Dec 2026, 00:30 IST**. Internal freeze: **15 Dec 18:00 IST**.

## Read in this order
| File | What it gives you |
|---|---|
| `01_PROJECT_VISION_AIM_GOALS.md` | Problem, aim, vision, goals, non-goals, success criteria |
| `02_ARCHITECTURE.md` | System design, processes, data formats, QNX APIs, repo layout |
| `03_HACKATHON_RULES_AND_SUBMISSION.md` | Verified rules, eligibility, submission requirements, prizes, judging |
| `04_PRIOR_ART_AND_ORIGINALITY.md` | Competitors, what is already done, what is new about this project |
| `05_QNX_TECH_REFERENCE.md` | Verified QNX 8.0 APIs, trace facts, licences |
| `06_ENVIRONMENT_SETUP.md` | QNX SDP 8.0 + QEMU on this Windows/WSL2 machine, step by step |
| `07_BUILD_PLAN_AND_SCHEDULE.md` | MVP versions, tasks, gates, timeline to the deadline |
| `08_JUDGING_STRATEGY_DEMO_AND_DEVPOST.md` | Criteria mapping, video storyboard, Devpost text outline, codelab plan |
| `09_RESEARCH_TASKS_AND_BASE_REPOS.md` | Open research tasks and the GitHub repos to reuse or adapt |
| `10_RISKS_AND_OPEN_QUESTIONS.md` | Known risks, fallbacks, unverified items |
| **`PROGRESS_CONTEXT.md`** | **Hand-over file: current state, what was tried, decisions, next steps. Read first, update every session** |
| `AGENTS.md` / `CLAUDE.md` | Copy to the repo root so Claude Code, Antigravity and other agents read and maintain `PROGRESS_CONTEXT.md` |
| `NEW_CHAT_PROMPT.md` | Prompt to paste into a new chat |
| `STEERING_project-context.md` | Copy to `.kiro/steering/` in the new project folder so every chat loads the context |

## How to start the new project
1. Create the project folder, for example `c:\qnx-demo-recorder\`.
2. Copy this whole folder into it as `docs/context/`.
3. Copy `STEERING_project-context.md` to `c:\qnx-demo-recorder\.kiro\steering\project-context.md`.
3b. Copy `AGENTS.md` and `CLAUDE.md` to the repo root `c:\qnx-demo-recorder\`. They point every tool at `docs/context/PROGRESS_CONTEXT.md`.
4. Open the new folder in Kiro and paste `NEW_CHAT_PROMPT.md` into a new chat.

## Evidence labels used in these files
- [V] verified directly from a source.
- [T] tested on this machine.
- [S] search snippet only.
- [I] inference.
- [U] unverified.

**Nothing has been built or run on QNX yet.** The first gate is getting QNX 8.0 to boot in QEMU (see 06 and 07).
