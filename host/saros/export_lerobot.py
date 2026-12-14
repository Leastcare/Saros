"""SAROS v0.3: export a saros-rec recording to LeRobot datasets (format written by LeRobot's own writer API).

Runs in the LeRobot venv (~/lerobot-venv, lerobot 0.7.1, dataset codebase v3.0) with PYTHONPATH=<repo>/host.
Parsing and quality decisions use saros.recfile / saros.quality (stdlib + numpy); only the final write uses
lerobot.datasets.lerobot_dataset.LeRobotDataset.create / add_frame / save_episode / finalize.

Output directory (must not exist):
  accepted/             LeRobot dataset: episodes with status ACCEPT
  rejected/             LeRobot dataset: episodes with status REJECT (kept, never deleted), if the file gate passed
  quality/              episode_XXXX.json per simulator episode + summary.json (saros.quality)
  export_manifest.json  source file + SHA-256, thresholds, episode mapping, feature units, tool versions
If the file-level integrity gate fails (corrupt or incomplete recording) NO dataset is written; only quality/
reports and the manifest (status RECORDING_REJECTED), exit code 2.

One frame = one recorded control cycle: the observation the controller used and the action it sent (exact pairing
from the recorder). LeRobot fills `timestamp` = frame_index / fps (nominal 100 Hz); the measured times are kept as
extra features saros.t_cycle_ns (guest CLOCK_MONOTONIC; QEMU TCG emulation for QEMU runs) and
saros.obs_sim_time_ns (simulator time of the observation).
Usage: python -m saros.export_lerobot --rec F --out DIR [--thresholds J] [--verify-rec-json J]
"""
import argparse
import json
import os
import sys

import numpy as np

from . import quality, wire
from .recfile import RecFile

J = list(wire.JOINT_NAMES)
FPS = 100
TASK = "SO-101 scripted 7-waypoint joint-space trajectory (SAROS demo, MuJoCo simulation)"


def features():
    f32x6 = lambda: {"dtype": "float32", "shape": (6,), "names": J}  # noqa: E731
    i64 = lambda: {"dtype": "int64", "shape": (1,), "names": None}  # noqa: E731
    return {
        "observation.state": f32x6(),      # obs_q
        "observation.velocity": f32x6(),   # obs_qd
        "action": f32x6(),                 # clamped command sent by saros-ctrl
        "saros.obs_target": f32x6(),       # host-scripted target carried in the observation packet
        "saros.seq": i64(), "saros.cycle": i64(), "saros.echo_sim_step": i64(), "saros.t_cycle_ns": i64(),
        "saros.obs_sim_time_ns": i64(), "saros.loop_overrun_us": i64(), "saros.missed_state_total": i64(),
        "saros.filter_rc": i64(), "saros.record_crc_ok": i64(),
    }


UNITS = {
    "observation.state": "rad (SO-101 joint positions, float32 as sent in SRST)",
    "observation.velocity": "rad/s (joint velocities, float32 as sent in SRST)",
    "action": "rad (position targets after the QNX command filter/clamp, float32 as sent in SRCM)",
    "saros.obs_target": "rad (host-scripted target in the observation packet)",
    "saros.seq": "count (recorder producer sequence number; gaps = dropped records)",
    "saros.cycle": "count (controller cycle)",
    "saros.echo_sim_step": "count (simulator step of the observation; pairing key)",
    "saros.t_cycle_ns": "ns (guest CLOCK_MONOTONIC at cycle start; QEMU TCG emulation for QEMU runs)",
    "saros.obs_sim_time_ns": "ns (simulator time of the observation)",
    "saros.loop_overrun_us": "us (cycle lateness vs ideal schedule)",
    "saros.missed_state_total": "count (cumulative cycles without a new state)",
    "saros.filter_rc": "0 = target accepted (clamped), 1 = non-finite target rejected, last command held",
    "saros.record_crc_ok": "1 = record CRC-32 valid, 0 = invalid (only in rejected datasets)",
    "timestamp": "s, nominal frame_index / fps (filled by LeRobot); measured times are saros.t_cycle_ns",
}


def frame_of(rec, crc_ok):
    i = lambda v: np.array([int(v)], dtype=np.int64)  # noqa: E731
    return {
        "observation.state": np.array(rec["obs_q"], dtype=np.float32),
        "observation.velocity": np.array(rec["obs_qd"], dtype=np.float32),
        "action": np.array(rec["action"], dtype=np.float32),
        "saros.obs_target": np.array(rec["obs_target"], dtype=np.float32),
        "saros.seq": i(rec["seq"]), "saros.cycle": i(rec["cycle"]), "saros.echo_sim_step": i(rec["echo_sim_step"]),
        "saros.t_cycle_ns": i(rec["t_cycle_ns"]), "saros.obs_sim_time_ns": i(rec["obs_sim_time_ns"]),
        "saros.loop_overrun_us": i(rec["loop_overrun_us"]), "saros.missed_state_total": i(rec["missed_state_total"]),
        "saros.filter_rc": i(rec["filter_rc"]), "saros.record_crc_ok": i(1 if crc_ok else 0),
        "task": TASK,
    }


def write_dataset(root, repo_id, rf, reps):
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    ds = LeRobotDataset.create(repo_id=repo_id, fps=FPS, features=features(), root=root, robot_type="so101_sim",
                               use_videos=False)
    mapping = []
    for k, rep in enumerate(reps):
        a, b = rep["metrics"]["frames"]["first_record_index"], rep["metrics"]["frames"]["last_record_index"]
        idx = np.nonzero(rf.records["obs_episode_id"][a:b + 1] == rep["sim_episode_id"])[0] + a
        for gi in idx:
            ds.add_frame(frame_of(rf.records[gi], bool(rf.rec_crc_ok[gi])))
        ds.save_episode()
        mapping.append(dict(episode_index=k, sim_episode_id=rep["sim_episode_id"], frames=int(len(idx)),
                            status=rep["status"], reasons=rep["reasons"]))
    ds.finalize()
    return mapping


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--thresholds")
    ap.add_argument("--verify-rec-json")
    ap.add_argument("--repo-id", default="saros/so101_sim")
    a = ap.parse_args()
    if os.path.exists(a.out):
        raise SystemExit("refusing to overwrite existing output %s" % a.out)
    import lerobot
    th = quality.load_thresholds(a.thresholds)
    rf = RecFile(a.rec)
    sha = quality.sha256_file(a.rec)
    gate, reps = quality.episode_reports(rf, th, sha, quality.load_external(a.verify_rec_json))
    os.makedirs(a.out)
    summ = quality.write_reports(os.path.join(a.out, "quality"), gate, reps, a.rec, sha, th)
    man = dict(schema="saros.export_manifest/1", source_file=os.path.abspath(a.rec), source_file_sha256=sha,
               lerobot_version=lerobot.__version__, fps=FPS, task=TASK, robot_type="so101_sim",
               thresholds=th, file_gate_ok=gate["ok"], file_gate_errors=gate["errors"],
               feature_units=UNITS, joint_names=J, accepted=[], rejected=[])
    rc = 0
    if not gate["ok"]:
        man["status"] = "RECORDING_REJECTED"
        rc = 2
    else:
        acc = [r for r in reps if r["status"] == "ACCEPT"]
        rej = [r for r in reps if r["status"] == "REJECT"]
        if acc:
            man["accepted"] = write_dataset(os.path.join(a.out, "accepted"), a.repo_id, rf, acc)
        if rej:
            man["rejected"] = write_dataset(os.path.join(a.out, "rejected"), a.repo_id + "_rejected", rf, rej)
        man["status"] = "EXPORTED"
    with open(os.path.join(a.out, "export_manifest.json"), "x") as f:
        json.dump(man, f, indent=2, default=str)
    print(json.dumps(dict(status=man["status"], file_gate_ok=gate["ok"], accepted=summ["accepted"],
                          rejected=summ["rejected"]), default=str))
    sys.exit(rc)


if __name__ == "__main__":
    main()
