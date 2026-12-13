# SO-101 model licence verification (before vendoring)

Date: 13 Dec 2026, ~13:58 IST. Labels: [V] read directly from the source.

| Item | Value | Label |
|---|---|---|
| Source repository | https://github.com/google-deepmind/mujoco_menagerie | [V] |
| Exact commit | `526cc497b73413ecd990200b926be9357c6e6b26` (2026-12-03T12:59:17-08:00, "fix release worflow when no new model archives are built (#338)") | [V] `03_menagerie_fetch_and_licence.txt` |
| Directory | `robotstudio_so101/` (26 files, 19 MB, incl. 20 STL meshes and `so101.png`) | [V] |
| `robotstudio_so101/LICENSE` | Apache License 2.0, full standard text (SHA-256 `c71d239d…20627232`); identical to the official text except one leading blank line | [V] `04_licence_sections.txt` |
| Root `LICENSE` section "robotstudio_so101/" (line 6114) | Apache License 2.0 | [V] |
| README licence statement | "This model is released under the Apache License 2.0" | [V] |
| MJCF copyright/licence comments | none found in `so101.xml` / `scene.xml` | [V] |
| Upstream origin (README) | TheRobotStudio SO101, derived from SO-ARM100 `Simulation/SO101/so101_new_calib.xml`; copied at commit `aec17bbc256d1a7342d53aaa4950595d4c30b40d`; README links commit `608122e9ac330a753735f2e18aee73338e9ac407` | [V] |
| Upstream licence | TheRobotStudio/SO-ARM100: **Apache License 2.0** at `main`, at `aec17bb…`, and at `608122e…` (LICENSE file fetched at each); GitHub API `spdx_id: Apache-2.0` | [V] |
| Modifications listed by Menagerie | rounded floats, reformatted XML, implicitfast integrator, default forcerange, primitive collision geoms, gripper solver params, camera mount | [V] README |

**Correction to earlier project docs:** `docs/context/05_QNX_TECH_REFERENCE.md` and `09_RESEARCH_TASKS_AND_BASE_REPOS.md` list SO-ARM100 as "BSD-3-Clause [S]" (search snippet). The verified licence is Apache-2.0. The copied docs are not edited (preserved); this record supersedes that line.

**Conclusion:** redistribution in SAROS (Apache-2.0) is permitted under Apache-2.0 §4, provided the LICENSE is included, attribution is kept and NOTICE lists the source. No cost, no field-of-use restriction.

Package licences (pip-installed, not redistributed): mujoco / mujoco-core / mujoco-studio / mujoco-studio-wasm 4.1.0 Apache-2.0; numpy 2.5.5 BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0; glfw 2.11.1 MIT; pyopengl 3.1.10 BSD; websockets 17.4 BSD-3-Clause (`02_package_licences.txt`).
