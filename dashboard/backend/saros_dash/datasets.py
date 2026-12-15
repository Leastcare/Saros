"""Phase 3 dataset exports and quality reports (written by saros.export_lerobot / saros.quality). Read-only.

Export = a directory with export_manifest.json (+ quality/, accepted/, rejected/ LeRobot v3.0 datasets).
Quality set = a directory named quality/ with summary.json + episode_XXXX.json (also produced inside exports).
Validation results = <export>_validate_<which>.json next to an evidence export, or validate_<which>.json inside a
dashboard job export (both written by saros.validate_lerobot).
"""
import os
from pathlib import Path

from .parse import load_json
from .paths import EVIDENCE, REPO, SCAN_ROOTS, VAR, rel, safe_path  # noqa: F401


def _validation(d: Path, which):
    for p in (d.parent / ("%s_validate_%s.json" % (d.name, which)), d / ("validate_%s.json" % which),
              d.parent / ("validate_%s.json" % which)):
        v = load_json(p)
        if v:
            return dict(PASS=v.get("PASS"), checks={k: dict(ok=x.get("ok"), **{kk: vv for kk, vv in x.items() if kk != "ok"})
                                                    for k, x in v.get("checks", {}).items()}, file=rel(p))
    return None


def _files(d: Path):
    out = []
    for dp, dn, fs in os.walk(d):
        for f in sorted(fs):
            p = Path(dp) / f
            out.append(dict(path=rel(p), bytes=p.stat().st_size))
    return out


def list_sets():
    sets = []
    for root in SCAN_ROOTS:
        if not root.exists():
            continue
        for dp, dn, fs in os.walk(root):
            dn[:] = [x for x in dn if x not in ("data", "meta", "__pycache__")]
            d = Path(dp)
            if "export_manifest.json" in fs:
                m = load_json(d / "export_manifest.json") or {}
                sets.append(dict(id=rel(d), kind="export", name=d.name, status=m.get("status"),
                                 lerobot_version=m.get("lerobot_version"), file_gate_ok=m.get("file_gate_ok"),
                                 accepted=len(m.get("accepted", [])), rejected=len(m.get("rejected", [])),
                                 source_file=m.get("source_file"), phase=rel(d).split("/")[1] if rel(d).startswith("evidence/") else "dashboard"))
            elif d.name == "quality" and "summary.json" in fs and not (d.parent / "export_manifest.json").exists():
                s = load_json(d / "summary.json") or {}
                sets.append(dict(id=rel(d), kind="quality", name=d.parent.name, status="QUALITY_ONLY",
                                 file_gate_ok=(s.get("file_gate") or {}).get("ok"), accepted=len(s.get("accepted", [])),
                                 rejected=len(s.get("rejected", {})), source_file=s.get("source_file"),
                                 phase=rel(d).split("/")[1] if rel(d).startswith("evidence/") else "dashboard"))
    sets.sort(key=lambda s: (s["kind"] != "export", s["id"]))
    return sets


def get_set(set_id):
    d = safe_path(set_id)
    if (d / "export_manifest.json").exists():
        m = load_json(d / "export_manifest.json")
        qd = d / "quality"
        info = {w: load_json(d / w / "meta" / "info.json") for w in ("accepted", "rejected") if (d / w / "meta" / "info.json").exists()}
        val = {w: _validation(d, w) for w in info}
        kind = "export"
    else:
        m, qd, info, val, kind = None, d, {}, {}, "quality"
    summary = load_json(qd / "summary.json")
    eps = []
    for p in sorted(qd.glob("episode_*.json")):
        e = load_json(p)
        if e:
            mm = e["metrics"]
            eps.append(dict(file=rel(p), sim_episode_id=e["sim_episode_id"], status=e["status"], reasons=e["reasons"],
                            frames=mm["frames"]["recorded"], expected=mm["frames"]["expected"],
                            missing=mm["missing"]["missing_records"], bad_crc=mm["integrity"]["bad_crc_records"],
                            pairing_errors=mm["pairing"]["errors"], nonfinite=mm["non_finite"]["total"],
                            action_limit=mm["joint_limits"]["action_violations"],
                            ts_order=mm["timestamps"]["order_errors"], complete=mm["completeness"]["complete"]))
    mapping = {}
    if m:
        for which in ("accepted", "rejected"):
            for x in m.get(which, []):
                mapping[x["sim_episode_id"]] = dict(dataset=which, episode_index=x["episode_index"], frames=x["frames"])
    for e in eps:
        e["export"] = mapping.get(e["sim_episode_id"])
    return dict(id=set_id, kind=kind, manifest=m, summary=summary, episodes=eps, info=info, validation=val,
                files=_files(d), source="RECORDED" if set_id.startswith("evidence/") else "GENERATED")


def episode(set_id, ep):
    d = safe_path(set_id)
    qd = d / "quality" if (d / "export_manifest.json").exists() else d
    e = load_json(qd / ("episode_%04d.json" % int(ep)))
    if e is None:
        raise FileNotFoundError("episode %s" % ep)
    e["file"] = rel(qd / ("episode_%04d.json" % int(ep)))
    return e
