# SAROS v0.1 step 5: MuJoCo, SO-101 model verification, limits, command filter/clamp, tests U4–U6

**Result: done; all tests pass (run1).** 13 Dec 2026, ~14:00–14:25 IST. Labels: [T] executed here, [V] read from source.

## 1. MuJoCo installation [T] (`01_install.log`, `02_package_licences.txt`)
Installed only into the existing `~/saros-venv`: mujoco 4.1.0 (+ mujoco-core, mujoco-studio, mujoco-studio-wasm 4.1.0, all Apache-2.0), numpy 2.5.5 (BSD-3 and others), pulled-in glfw 2.11.1 (MIT), pyopengl 3.1.10 (BSD), websockets 17.4 (BSD-3). All free, permissive, not redistributed. Full pin list: `host/requirements.txt`.

## 2. Licence verification before copying [V] (`03_…`, `04_…`, `05_licence_record.md`)
- Source: mujoco_menagerie `robotstudio_so101/` @ **`526cc497b73413ecd990200b926be9357c6e6b26`** (2026-12-03), fetched with a shallow sparse clone into `~/saros-staging/` (outside the repo).
- `robotstudio_so101/LICENSE`: Apache-2.0 (standard text); Menagerie root LICENSE section for `robotstudio_so101/`: Apache-2.0; README: "released under the Apache License 2.0".
- Upstream TheRobotStudio/SO-ARM100: Apache-2.0 at the commit Menagerie copied from (`aec17bb…`), at `608122e…`, and at `main` (LICENSE fetched at each; GitHub SPDX `Apache-2.0`). **This corrects "BSD-3-Clause [S]" in the copied planning docs** (not edited; superseded by the record).
- Then vendored: 26 files copied **unmodified** to `third_party/so101/`, each byte-identical to the upstream git blob (`07_vendor.log`: 26 checked, 0 mismatches). Provenance: `third_party/SO101_PROVENANCE.md`; `NOTICE` updated; git line-ending conversion disabled for `third_party/so101/`.

## 3. Model verification against the actual MJCF [T] (`06_model_check.txt`)
| Item | Value |
|---|---|
| Joints | 6 hinge, in order: shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper (= wire order) |
| Actuators | 6, same names, each `mjTRN_JOINT` on its own joint; **position actuators**: gain fixed kp = 998.22, bias affine [0, −998.22, −2.731] (kv = 2.731), class `sts3215` |
| Force limits | forcelimited, forcerange [−2.94, 2.94] for all six |
| ctrlrange (rad) | shoulder_pan ±1.91986; shoulder_lift ±1.74533; elbow_flex ±1.69; wrist_flex ±1.65806; wrist_roll [−2.74385, 2.84121]; gripper [−0.17453, 1.74533]. **Identical to the table in `02_ARCHITECTURE.md`** (raw XML literals, so101.xml lines 255–260) |
| Joint `range` vs ctrlrange | Differ by ≤ 3.7e-6 rad (e.g. joint 1.7453293 vs ctrl 1.74533). SAROS uses **ctrlrange** (the actuator command limits); no limits changed |
| Timestep / integrator | 0.005 s, implicitfast → **exactly 2 physics steps per 10 ms control cycle** |
| Keyframes | none → the filter hold value comes from the first validated robot state (as decided) |
| Note for step 6 (observation, untested) | With kp = 998.22 and |force| ≤ 2.94, the actuator saturates at about 2.9 mrad of position error; joints carrying gravity load may track with a steady error. To be measured in step 6 against the 0.05 rad tolerance (tolerance not changed) |

First model-check attempt failed in my script (`mujoco.mjtGain` not iterable in MuJoCo 4.1); kept as `06_model_check_attempt1_script_error.txt`; fixed by using `mujoco.mjtGain(value).name`.

## 4. Implementation
| File | Content |
|---|---|
| `qnx/common/saros_limits.h` | ctrlrange literals copied verbatim from the MJCF |
| `qnx/common/saros_clamp.{h,c}` | `saros_vec_finite`, `saros_limits_valid`, `saros_clamp`, command filter `saros_filter_init` / `saros_filter_apply` |
| `host/saros/limits.py` | same table; `load_mjcf_ctrlrange()` (MuJoCo), `parse_limits_header()` |
| `host/saros/demos.py` | host-side scripted trajectory only (no sim/network): 7 waypoints, minimum-jerk 1.5 s moves, 0.8 s holds, indexed by sim step; episode 1460 steps = 14.6 s |

Filter behaviour (approved rules): whole 6-joint target rejected if any value is NaN/+Inf/−Inf → output = last valid command, `rejected_total`++ (saturating); hold initialised from a validated (all-finite) initial state, clamped to limits; before a valid init no command is produced (`SAROS_CLAMP_E_UNINIT`, output untouched); output is never non-finite.

## 5. Test results, run1 [T] (`../step5_tests/run1/`)
| Test | Result |
|---|---|
| C `test_clamp` (U7 extension): limits table, clamp inside/above/below/on-limit/extremes, every NaN/±Inf in every joint, init rejection, uninitialised, hold, counter, saturation, bad limits, NULLs | **161 checks, 0 failures** |
| C `test_wire` (regression) | 2502 checks, 0 failures |
| qcc: `saros_wire.c`, `saros_clamp.c` for QNX x86_64 | exit 0 |
| **U4** (Hypothesis ×200 each, C via ctypes): clamp within limits / idempotent / identity inside; non-finite anywhere → whole vector rejected, hold, counter +1, finite output; non-finite init → rejected and no command; random sequences → never non-finite, always in limits, counter exact | **7/7 PASS** |
| **U5**: actuator order == joint order == wire order; `saros_limits.h` float32 == float32(MJCF ctrlrange); Python table == MJCF == header; compiled `.so` limits == header | **4/4 PASS** |
| **U6**: all 1960 steps (episode + 500 past end) within limits, also after float32 conversion; waypoints within the 90 % band; 200 random steps up to 1e9; hold windows ≥ 0.5 s and constant; no step jump ≥ 0.05 rad | **4/4 PASS** |
| pytest total (U1–U6) | **34 passed, 0 failed** |

Not started (step 6+): simulator server, physics run, tracking measurement, saros-ctrl.
