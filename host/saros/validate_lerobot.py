"""SAROS v0.3: validate an exported dataset by LOADING it with LeRobot's own LeRobotDataset (lerobot 0.7.1) and
comparing every frame with the source recording.

Checks
  V1 load         LeRobotDataset(repo_id, root=...) loads offline; meta codebase_version, fps, robot_type
  V2 schema       every SAROS feature present with the exported dtype/shape/names; LeRobot default features present
  V3 counts       num_episodes / num_frames == export manifest; per-episode lengths == manifest
  V4 values       every frame: observation.state/velocity, action, saros.obs_target bit-exact (float32) and all
                  saros.* integer fields equal to the source record (matched by saros.seq)
  V5 indices      frame_index 0..n-1 per episode, index 0..N-1, episode_index == manifest mapping,
                  timestamp == frame_index / fps (LeRobot nominal time, within 1e-4 s)
  V6 pairing      in the loaded data: action == clamp(saros.obs_target) for filter_rc 0 (bit-exact)
Usage: python -m saros.validate_lerobot --export DIR --which accepted|rejected --out REPORT.json
"""
import argparse
import json
import os

import numpy as np

from . import quality
from .export_lerobot import FPS, features
from .recfile import RecFile


def _bits(a):
    return np.ascontiguousarray(a, dtype=np.float32).view(np.uint32)


def validate(export_dir, which):
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    man = json.load(open(os.path.join(export_dir, "export_manifest.json")))
    mapping = man[which]
    root = os.path.join(export_dir, which)
    repo = "saros/so101_sim" + ("_rejected" if which == "rejected" else "")
    C = {}
    ds = LeRobotDataset(repo, root=root)
    info = ds.meta.info
    get = (lambda k: info[k]) if isinstance(info, dict) else (lambda k: getattr(info, k))
    C["V1_load"] = dict(codebase_version=get("codebase_version"), fps=get("fps"), robot_type=get("robot_type"),
                        ok=get("codebase_version") == "v3.0" and get("fps") == FPS)
    feats = ds.meta.features
    want = features()
    bad = []
    for k, v in want.items():
        g = feats.get(k)
        if g is None or g["dtype"] != v["dtype"] or tuple(g["shape"]) != tuple(v["shape"]) or g.get("names") != v["names"]:
            bad.append((k, g))
    missing_default = [k for k in ("timestamp", "frame_index", "episode_index", "index", "task_index") if k not in feats]
    C["V2_schema"] = dict(saros_features=len(want), mismatched=bad, missing_default_features=missing_default,
                          ok=not bad and not missing_default)
    n = len(ds)
    lens = [m["frames"] for m in mapping]
    C["V3_counts"] = dict(num_episodes=ds.meta.total_episodes, num_frames=n, manifest_episodes=len(mapping),
                          manifest_frames=sum(lens), ok=ds.meta.total_episodes == len(mapping) and n == sum(lens))
    # load every frame through LeRobotDataset.__getitem__ (the public API)
    cols = {k: [] for k in list(want) + ["timestamp", "frame_index", "episode_index", "index"]}
    for i in range(n):
        fr = ds[i]
        for k in cols:
            cols[k].append(np.asarray(fr[k]))
    A = {k: np.stack(v) for k, v in cols.items()}
    rf = RecFile(man["source_file"])
    by_seq = {int(s): i for i, s in enumerate(rf.records["seq"])}
    R = rf.records
    seqs = A["saros.seq"].reshape(-1).astype(np.int64)
    src = np.array([by_seq.get(int(s), -1) for s in seqs])
    unmatched = int((src < 0).sum())
    src_ok = src[src >= 0]
    sel = A
    m = src >= 0
    fmap = {"observation.state": "obs_q", "observation.velocity": "obs_qd", "action": "action",
            "saros.obs_target": "obs_target"}
    fbad = {k: int(np.any(_bits(sel[k][m]) != _bits(R[v][src_ok]), axis=1).sum()) for k, v in fmap.items()}
    imap = {"saros.cycle": "cycle", "saros.echo_sim_step": "echo_sim_step", "saros.t_cycle_ns": "t_cycle_ns",
            "saros.obs_sim_time_ns": "obs_sim_time_ns", "saros.loop_overrun_us": "loop_overrun_us",
            "saros.missed_state_total": "missed_state_total", "saros.filter_rc": "filter_rc"}
    ibad = {k: int((sel[k][m].reshape(-1).astype(np.int64) != R[v][src_ok].astype(np.int64)).sum()) for k, v in imap.items()}
    crc_flag_bad = int((sel["saros.record_crc_ok"][m].reshape(-1) != rf.rec_crc_ok[src_ok].astype(np.int64)).sum())
    C["V4_values"] = dict(frames=n, unmatched_seq=unmatched, float_fields_not_bit_exact=fbad, int_fields_mismatch=ibad,
                          record_crc_flag_mismatch=crc_flag_bad,
                          ok=unmatched == 0 and sum(fbad.values()) == 0 and sum(ibad.values()) == 0 and crc_flag_bad == 0)
    ep = A["episode_index"].reshape(-1).astype(np.int64)
    fi = A["frame_index"].reshape(-1).astype(np.int64)
    ix = A["index"].reshape(-1).astype(np.int64)
    ts = A["timestamp"].reshape(-1).astype(np.float64)
    exp_ep = np.concatenate([np.full(m_["frames"], m_["episode_index"]) for m_ in mapping]) if mapping else np.zeros(0)
    exp_fi = np.concatenate([np.arange(m_["frames"]) for m_ in mapping]) if mapping else np.zeros(0)
    sim_ep_ok = all(int(R["obs_episode_id"][src[i]]) == mapping[int(ep[i])]["sim_episode_id"] for i in range(n) if src[i] >= 0)
    C["V5_indices"] = dict(episode_index_ok=bool(np.array_equal(ep, exp_ep)), frame_index_ok=bool(np.array_equal(fi, exp_fi)),
                           index_ok=bool(np.array_equal(ix, np.arange(n))),
                           timestamp_max_err_s=float(np.abs(ts - fi / FPS).max()) if n else 0.0,
                           sim_episode_mapping_ok=sim_ep_ok,
                           ok=bool(np.array_equal(ep, exp_ep)) and bool(np.array_equal(fi, exp_fi))
                           and bool(np.array_equal(ix, np.arange(n))) and (np.abs(ts - fi / FPS).max() < 1e-4 if n else True)
                           and sim_ep_ok)
    fr0 = sel["saros.filter_rc"].reshape(-1) == 0
    clamp_bad = int((np.any(_bits(sel["action"]) != _bits(quality.clamp_f32(sel["saros.obs_target"])), axis=1) & fr0).sum())
    C["V6_pairing"] = dict(frames_filter_rc0=int(fr0.sum()), action_ne_clamped_target=clamp_bad, ok=clamp_bad == 0)
    return dict(dataset=root, which=which, lerobot_loader="lerobot.datasets.lerobot_dataset.LeRobotDataset",
                checks=C, PASS=all(v["ok"] for v in C.values()))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--export", required=True)
    ap.add_argument("--which", choices=["accepted", "rejected"], default="accepted")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    r = validate(a.export, a.which)
    with open(a.out, "x") as f:
        json.dump(r, f, indent=2, default=str)
    for k, v in r["checks"].items():
        print("%-12s %s  %s" % (k, "PASS" if v["ok"] else "FAIL", {kk: vv for kk, vv in v.items() if kk != "ok"}))
    print("Overall:", "PASS" if r["PASS"] else "FAIL")
    raise SystemExit(0 if r["PASS"] else 1)


if __name__ == "__main__":
    main()
