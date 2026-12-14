# SAROS v0.3 evidence index: dataset export, per-episode quality, filtering

Branch `phase3-dataset` (from `phase2-recorder` @ `b84a09fd`). Not committed. Labels: [T] tested on this machine. Inputs are the real QNX recordings from `evidence/v0.2/step4_integration/` (read only; their SHA-256 hashes are unchanged after export). Guest timing in the reports is **QEMU TCG emulation**.

## What was built

| Component | File | Notes |
|---|---|---|
| Recording reader | `host/saros/recfile.py` | Phase 2 file format, unchanged. Stdlib + numpy. File-level gate: header, trailer, whole-file CRC-32, `producer_done`, record count, recorder error counters. Per-record CRC-32 |
| Quality + filtering | `host/saros/quality.py` | One JSON per simulator episode, grouped by `obs_episode_id`. Each report has frames, missing records (sequence-number gaps), integrity, pairing, non-finite values, joint limits, timestamps, completeness and status, with reasons. Thresholds are configurable (JSON; a metric passes if value ≤ limit; unknown keys are refused). The metadata used (SO-101 ctrlrange, 1460-step episodes, 10 ms period) is named in every report. Rejected episodes are kept |
| LeRobot export | `host/saros/export_lerobot.py` | Writes the dataset with **LeRobot 0.7.1's own writer** (`LeRobotDataset.create / add_frame / save_episode / finalize`): `accepted/` and `rejected/` datasets, `quality/`, `export_manifest.json` (source SHA-256, thresholds, episode mapping, units). A recording that fails the file gate produces no dataset (status `RECORDING_REJECTED`, exit 2). Refuses to overwrite existing output |
| Validation | `host/saros/validate_lerobot.py` | Loads the export with LeRobot's `LeRobotDataset` and reads every frame through `__getitem__`. V1 load/version, V2 schema, V3 counts, V4 every value vs the source record (float32 bit-exact, integers equal), V5 indices and nominal timestamps, V6 action == clamp(target) |
| Tests | `host/tests/test_quality.py` (22), `host/tests_lerobot/test_export_lerobot.py` (9) | See below |

Frame = one recorded control cycle: the observation the controller used, plus the action it sent (pairing is exact by construction in the recorder). Features:
- `observation.state` (q, rad), `observation.velocity` (qd, rad/s) and `action` (rad), each float32[6] with joint names.
- `saros.obs_target` and integer columns `saros.seq`, `cycle`, `echo_sim_step`, `t_cycle_ns`, `obs_sim_time_ns`, `loop_overrun_us`, `missed_state_total`, `filter_rc`, `record_crc_ok`.
- LeRobot fills `timestamp` = frame_index / fps (nominal 100 Hz). The measured times are `saros.t_cycle_ns` (guest clock) and `saros.obs_sim_time_ns`.
- Units are in `export_manifest.json` (`feature_units`).

**Compatibility statement (tested scope only):** the datasets are written and loaded by LeRobot **0.7.1** (dataset codebase version **v3.0**, local `root`, no Hub upload, no videos) in `~/lerobot-venv`, and every loaded frame equals the source record. Other LeRobot versions, Hub upload and training pipelines were not tested.

## Results

| Step | Result | Evidence |
|---|---|---|
| 1. LeRobot install [T] | Separate venv `~/lerobot-venv` (`~/saros-venv` untouched): lerobot 0.7.1 with the `[dataset]` extra, CPU torch 2.15.0. **First attempt was not usable:** pip installed a PyPI torchvision 0.29.2 that does not match the CPU torch ("operator torchvision::nms does not exist" on import). Fixed by reinstalling torchvision 0.29.2+cpu from the PyTorch CPU index. Format and API were read from the installed source (CODEBASE_VERSION "v3.0", DEFAULT_FEATURES, writer API) | `step1_lerobot/01_install.log`, `03_format_from_source.txt`, `04_api_from_source.txt`, `05_fix_torchvision.log` |
| 2. Tests [T] | C: test_wire 2502/2502, test_clamp 161/161, test_ring 94/94. Host pytest **56/56** (the earlier 34 plus 22 quality tests). LeRobot pytest **9/9**. During development, `test_missing_threshold_boundary` **failed once**: the missing fraction was rounded before the threshold comparison, so a value exactly at the limit was rejected. Fixed by comparing the exact value (the failing run was in the session, not saved as a log) | `step2_tests/run1/` |
| Quality tests cover | Normal recording (4 ACCEPT, partial last episode REJECT incomplete). Real 240 drops (run3 episode 1 REJECT). Corrupt file CRC → every episode REJECT. Corrupt record CRC (file CRC valid) → that episode REJECT. Truncated file and producer_done=0 → file gate fails. Accounted drops (3) and the threshold boundary (3 accepted at limit 3; rejected at 2; fraction limit enforced separately). Unaccounted sequence gap → gate fails. Boundary gap charged to both episodes. Pairing errors (action ≠ clamp(target), observation time ≠ echo, missing EPISODE_END flag). Joint-limit violation. NaN/Inf and the non-finite threshold. Timestamp order error. Period-outlier threshold (report-only by default). Repeatable reports. Unknown threshold key refused. Reports never overwritten | `step2_tests/run1/02_pytest_host.log` |
| LeRobot tests cover | Export layout, info.json (v3.0, fps 100, 4 episodes, 5840 frames). LeRobot load + full value comparison for accepted and rejected datasets. Quality files. Stall recording export. Corrupt recording → exit code 2, no dataset, input untouched. Overwrite refused. **Repeatable export: data parquet files byte-identical across two exports.** Validator negative control: one action changed in a copied parquet → V4 and V6 FAIL | `step2_tests/run1/03_pytest_lerobot.log` |
| 3. Sample exports [T] | **run2:** accepted episodes 0–3 (5840 frames), rejected episode 4 (159 frames, incomplete: the 60 s run ended mid-episode). LeRobot validation PASS for both. **run3_stall:** accepted 0, 2, 3 (4380 frames); rejected 1 (1220 of 1460 frames, `missing_records=240`, `missing_fraction=0.164`) and 4 (incomplete); validation PASS. **corrupt_bitflip** (one bit flipped in a copy of run2): file gate fails (file CRC mismatch; episode 0 also has 1 bad record CRC), status `RECORDING_REJECTED`, no dataset written, quality reports kept. (The "exit 0" printed by `p3_evidence.sh` for this case is the exit code of its log filter; the exporter's exit code 2 is asserted by `test_corrupt_recording_not_exported`.) The external Phase 2 `verify_rec` result is attached to the run2/run3 reports as labelled metadata | `step3_export/run1/{run2,run3_stall,corrupt_bitflip}/`, `*_export.log`, `*_validate_*.log/json` |

## Limitations

- LeRobot compatibility was tested only with lerobot 0.7.1 (v3.0 format), loading from a local directory. It was not uploaded to the Hugging Face Hub and not used for training.
- `timestamp` is LeRobot's nominal frame_index / fps. Real cycle times (QEMU TCG emulation) are kept in `saros.t_cycle_ns`.
- With the default thresholds, an episode with any missing record is rejected. If thresholds allow drops, frame_index stays contiguous across the gap. The gap is visible only through `saros.seq` / `saros.cycle`.
- The internal pairing check (action == clamp(target)) relies on the SO-101 ctrlrange metadata and the controller's clamp rule. The independent check against the simulator logs is Phase 2's `verify_rec`, attached as metadata.
- The LeRobot venv prints a torchcodec warning (video decoding library not loadable). It does not affect these datasets, which have no video.
