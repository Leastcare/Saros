// Contracts of the SAROS adapter (backend/saros_dash). Only fields the UI uses are typed.
import type { Source } from "./api";

export const JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"] as const;

export interface Status {
  server_time: number; mode: "LIVE" | "OFFLINE"; source: Source; fresh_window_s: number;
  qemu: { running: boolean; pid?: number; tag?: string; accel?: string; cpu?: string; smp?: string; mem?: string;
          boot_complete?: boolean; console_log?: string; last_rec_ready?: string | null; last_ctrl_running?: string | null; host_cpu_s?: number };
  sim: { running: boolean; pid?: number; out_prefix?: string; logs_age_s?: number | null; fresh?: boolean };
  udp_50000_bound: boolean;
  controller: { state: string; kind: string | null; evidence: string };
  recorder: { state: string; kind: string | null; evidence: string; line?: string };
  host_controller: { pid: number; kind: string }[];
  latest_recorded: { run: string; started: string; recording: string } | null;
  catalog: { runs: number; recordings: number };
  deployment?: { mode: "local" | "demo"; read_only: boolean; data: { files: number; manifest_sha256: string | null; built_from_commit: string | null } | null };
}

export interface StateRow { sim_step: number; sim_time_ns: number; episode_id: number; flags: number; q: number[]; qd: number[]; target: number[]; host_tx_ns: number }
export interface CmdRow { cycle: number; echo_sim_step: number; t_cycle_ns: number; loop_overrun_us: number; missed_state_total: number; cmd: number[]; sim_step_after: number; q_after: number[] }

export interface LiveTelemetry {
  source: Source; prefix?: string; read_at?: number; state?: StateRow | null; cmd?: CmdRow | null; applied_rows?: number | null;
  recent?: { n: number; mean_ms: number; max_ms: number; p99_ms: number; hz: number; over_11ms: number; clock: string; series: number[] } | null;
  controller?: Status["controller"]; recorder?: Status["recorder"]; reason?: string;
}

export interface Run {
  id: string; name: string; phase: string; platform: string; started: string; error?: string;
  config?: Record<string, unknown> | null;
  ctrl_summary?: Record<string, number | string> | null; timing?: { clock: string; min_ms: number; mean_ms: number; max_ms: number } | null;
  priority?: { policy: string; expected: number; checks_passed: number; current_min: number; current_max: number } | null;
  recorder_summary?: Record<string, number | string> | null; recordings: string[];
  verify_run?: { PASS: boolean; checks: Record<string, boolean> } | null; verify_rec?: { PASS: boolean; checks: Record<string, boolean> } | null;
  sim_summary?: Record<string, number | string | null>;
}

export interface TimelineBin { i0: number; i1: number; cycle0: number; cycle1: number; ok: number; crc: number; gap: number; pair: number; nonfinite: number }
export interface RecSummary {
  id: string; bytes: number; records: number; producer: string; file_crc_ok: boolean; source: Source; read_at: number;
  header: Record<string, number | string>; trailer: Record<string, number | string>;
  file_gate: { ok: boolean; errors: string[]; accounting: Record<string, number | boolean> };
  counts: { crc_fail: number; gap_events: number; missing: number; pairing_fail: number; nonfinite: number; filter_rejected: number };
  cycle_range: number[] | null; sim_step_range: number[] | null; episodes: number[];
  recorder_console: { file: string; summary: Record<string, number | string> } | null;
  controller_publish: Record<string, number | string> | null;
  verify_rec: { PASS: boolean; checks: Record<string, boolean>; file: string } | null; sim_logs: string | null;
  timeline: TimelineBin[];
  episode_status: { sim_episode_id: number; status: string; reasons: string[]; frames: number; expected: number; first: number; last: number }[];
}
export interface RecRow { i: number; seq: number; cycle: number; echo_sim_step: number; t_cycle_ns: number; episode: number; filter_rc: number; crc_ok: boolean; gap_before: number; pair_ok: boolean; nonfinite: boolean; lag: number; q0: number; a0: number }
export interface RecDetail {
  i: number; seq: number; cycle: number; echo_sim_step: number; t_cycle_ns: number; obs_sim_time_ns: number; episode: number; flags: number;
  filter_rc: number; loop_overrun_us: number; missed_state_total: number; crc32: string; crc_ok: boolean; gap_before: number; pair_ok: boolean; nonfinite: boolean;
  joints: { name: string; q: number; qd: number; target: number; clamp_target: number; action: number; lo: number; hi: number; action_eq_clamp: boolean }[];
  simulator_crosscheck?: { sim_logs: string; state_at_echo?: { sim_step: number; q: number[]; target: number[] }; obs_matches_sim_state?: boolean;
    applied_cmd?: { cycle: number; echo_sim_step: number; cmd: number[]; sim_step_after: number }; action_matches_applied?: boolean };
}

export interface ProofCheck { key: string; label: string; ok: boolean; detail: string; rule: string }
export interface Proof {
  source: Source; test_copy: boolean; recording: string; n: number; i: number; requested_cycle: number | null; requested_found: boolean | null;
  cycle: number; seq: number; echo_sim_step: number; lag: number; t_cycle_ns: number; obs_sim_time_ns: number; episode: number; filter_rc: number;
  joints: RecDetail["joints"]; qd: number[]; crc32: string; gap_before: number;
  prev: { i: number; cycle: number; seq: number } | null; next: { i: number; cycle: number; seq: number } | null;
  checks: ProofCheck[]; verdict: "PASS" | "FAIL"; explanation: string; crosscheck_source: { dir: string; note: string } | null;
  episode_verdict: { id: number; status: string; reasons: string[]; frames: number; expected: number } | null;
  file_gate: { ok: boolean; errors: string[] }; verify_rec: { PASS: boolean; checks: Record<string, boolean>; file: string } | null;
  failing_records: { count: number; first: number[] }; lag_note: string;
}

export interface DataSet { id: string; kind: "export" | "quality"; name: string; status: string; lerobot_version?: string; file_gate_ok?: boolean; accepted: number; rejected: number; source_file?: string; phase: string }
export interface Episode { file: string; sim_episode_id: number; status: string; reasons: string[]; frames: number; expected: number; missing: number; bad_crc: number; pairing_errors: number; nonfinite: number; action_limit: number; ts_order: number; complete: boolean; export?: { dataset: string; episode_index: number; frames: number } | null }
export interface DataSetDetail {
  id: string; kind: string; source: Source;
  manifest: { status: string; lerobot_version: string; fps: number; task: string; robot_type: string; source_file: string; source_file_sha256: string; file_gate_ok: boolean; file_gate_errors: string[]; feature_units: Record<string, string>; joint_names: string[]; thresholds: Record<string, unknown> } | null;
  summary: { file_gate: { ok: boolean; errors: string[] }; thresholds: Record<string, unknown>; accepted: number[]; rejected: Record<string, string[]> } | null;
  episodes: Episode[]; info: Record<string, { codebase_version: string; fps: number; total_episodes: number; total_frames: number; robot_type: string; features: Record<string, { dtype: string; shape: number[]; names: string[] | null }> }>;
  validation: Record<string, { PASS: boolean; file: string; checks: Record<string, Record<string, unknown> & { ok: boolean }> } | null>;
  files: { path: string; bytes: number }[];
}

export interface BenchRun { run_id: string; platform: "qnx" | "py"; config: string; rep: number; hist: number[]; ccdf: number[]; [k: string]: unknown }
export interface Bench {
  source: Source; files: Record<string, string>; configs: Record<string, string>; hist_bins_ms: number[]; ccdf_x_ms: number[];
  runs: BenchRun[]; aggregate: Record<string, Record<string, { mean: number; std: number; min: number; max: number; values: number[] }> & { pooled: Record<string, number> }>;
  comparison: Record<string, { qnx_mean: number; py_mean: number; qnx_lower_in_pairs: string; exact_two_sided_p: number }>;
  raw_verification: { all_ok: boolean; headline_c4: { definition: string; run_mean_pct: { qnx: number; py: number }; pooled_pct: { qnx: number; py: number } }; runs: { run_id: string; ok: boolean }[] };
  limitations: string[]; clock_note: string;
}

export interface Job { id: string; kind: string; state: string; dir: string; recording?: string; started: number; finished?: number; step?: string; steps?: { name: string; rc: number | null; skipped?: string }[]; duration?: number }
