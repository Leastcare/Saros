"""Fault-injection and recovery lab. ISOLATED: faults are written only into COPIES under dashboard/var/faults/<session>/;
the source recording is read once (its SHA-256 is checked before and after), and nothing touches the QNX controller,
the recorder, the simulator or evidence/.

Each scenario copies a clean source recording, injects one fault at one record (byte operations reused from the
v0.2 negative-control tool tools/rec_tamper.py), then runs the EXISTING validators as separate processes, exactly as
on real data:
  python -m saros.quality    --rec COPY --out DIR/quality        (Phase 3 file gate + per-episode accept/reject)
  python -m saros.verify_rec --rec COPY --sim RUN/sim ...       (Phase 2 independent check vs the simulator logs)
A fault counts as DETECTED only if a validator's own output says so: the quality file gate fails or the affected
episode is REJECTED, or verify_rec reports PASS=false. A validator that crashes is reported as an error, not as a
detection. An unmodified copy ("control") goes through the same pipeline and must pass.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import recordings
from .paths import DEMO, GENERATED, HOST, READ_ONLY, REPO, SAROS_PY, TOOLS, VAR, rel, safe_path

# local: dashboard/var/faults (or SAROS_FAULT_ROOT, used to pre-generate the demo results);
# demo: the packaged, pre-generated results under generated/faults (read only)
ROOT = GENERATED / "faults" if DEMO else Path(os.environ.get("SAROS_FAULT_ROOT", str(VAR / "faults"))).resolve()
HDR, REC = 64, 168  # saros-rec file layout (same constants as tools/rec_tamper.py)
_T = None


def _tamper():
    """tools/rec_tamper.py helpers (recs_of, fix_rec_crc, assemble), loaded only when faults are injected (local mode)."""
    global _T
    if _T is None:
        spec = importlib.util.spec_from_file_location("rec_tamper", TOOLS / "rec_tamper.py")
        _T = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_T)  # its main() is not run
        assert (_T.HDR, _T.REC) == (HDR, REC)
    return _T


def _missing(data, recs, k):
    del recs[k]  # the record vanishes; the trailer is rewritten to match the file (as a silent loss would look)
    return _tamper().assemble(data, recs, written=len(recs))


def _crc(data, recs, k):
    out = bytearray(data)
    out[HDR + k * REC + 60] ^= 0x01  # one bit in obs_q; record and file CRCs left as they were
    return bytes(out)


def _seqgap(data, recs, k):
    for r in recs[k:]:  # renumber: three sequence numbers skipped, no data lost
        struct.pack_into("<Q", r, 8, struct.unpack_from("<Q", r, 8)[0] + 3)
        _tamper().fix_rec_crc(r)
    return _tamper().assemble(data, recs)


def _interrupt(data, recs, k):
    return bytes(data[:HDR]) + b"".join(bytes(r) for r in recs[:k])  # recorder killed: no further records, no trailer


def _mismatch(data, recs, k):
    recs[k][40:128] = recs[k - 1][40:128]  # observation of the previous step under this record's step label
    _tamper().fix_rec_crc(recs[k])
    return _tamper().assemble(data, recs)


SCENARIOS = {
    "missing_record": dict(label="Missing record", fn=_missing, inspect=0,
                           what="record k is removed from the file; the trailer's records_written is rewritten to match",
                           expect="sequence gap of 1 that the producer never counted as dropped (loss accounting does not close)"),
    "crc_corruption": dict(label="CRC corruption", fn=_crc, inspect=0,
                           what="one bit of record k's joint observation is flipped; CRCs are left unchanged",
                           expect="record CRC-32 mismatch and whole-file CRC-32 mismatch"),
    "sequence_gap": dict(label="Sequence-number gap", fn=_seqgap, inspect=0,
                         what="sequence numbers from record k on are shifted by +3 (record CRCs recomputed); no data removed",
                         expect="3 sequence numbers missing that the trailer does not account for"),
    "recorder_interruption": dict(label="Recorder interruption", fn=_interrupt, inspect=-1,
                                  what="the file ends after record k−1 with no trailer, as if the recorder process was killed",
                                  expect="missing trailer / incomplete file; every episode rejected by the file gate"),
    "mismatched_observation": dict(label="Delayed / mismatched observation", fn=_mismatch, inspect=0,
                                   what="record k carries the previous step's observation under its own step label (CRC recomputed)",
                                   expect="observation does not match its simulator step; pairing errors"),
}
NOTE_DELAY = ("A delayed observation that is correctly labelled (lag > 1) is normal SAROS behaviour and is NOT a fault: the "
              "record names the older step it used. The injected fault is the dangerous case: a wrong observation under "
              "the expected step label.")

_state = dict(running=False, session=None, progress=None, error=None)
_lock = threading.Lock()


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _run_dir_for(src_rel):
    d = (REPO / src_rel).parent
    return d if (d / "sim_cmd.csv").exists() and (d / "sim_state.csv").exists() else None


def _console(d, names):
    return next((d / c for c in names if (d / c).exists()), None)


def validate_source(src_rel):
    if recordings.is_fault_copy(src_rel) or "/negative/" in src_rel or "/inputs/" in src_rel:
        raise ValueError("choose an original recording, not a test or tampered copy")
    p = safe_path(src_rel)
    S = recordings.summary(src_rel, light=True)
    c = S["counts"]
    if not S["file_gate"]["ok"] or c["crc_fail"] or c["missing"] or c["pairing_fail"] or c["nonfinite"]:
        raise ValueError("the source must be a clean recording (file gate PASS, no CRC / gap / pairing issues), so every "
                         "detection can be attributed to the injected fault; %s is not clean" % src_rel)
    if S["records"] < 100:
        raise ValueError("source recording too short")
    return p, S


def _validators(copy, out, run):
    """Run the existing validators on one copy; return their own verdicts (nothing is inferred)."""
    env = dict(os.environ, PYTHONPATH=str(HOST))
    res = {}
    q = subprocess.run([str(SAROS_PY), "-m", "saros.quality", "--rec", str(copy), "--out", str(out / "quality")],
                       cwd=str(HOST), env=env, capture_output=True, text=True, timeout=300)
    sp = out / "quality" / "summary.json"
    if q.returncode == 0 and sp.exists():
        s = json.load(open(sp))
        eps = {}
        for f in sorted((out / "quality").glob("episode_*.json")):
            e = json.load(open(f))
            eps[e["sim_episode_id"]] = dict(status=e["status"], reasons=e["reasons"])
        res["quality"] = dict(ok=True, file_gate_ok=s["file_gate"]["ok"], file_gate_errors=s["file_gate"]["errors"],
                              accepted=s["accepted"], rejected={int(k): v for k, v in s["rejected"].items()}, episodes=eps,
                              report=rel(sp))
    else:
        res["quality"] = dict(ok=False, error=(q.stderr or q.stdout)[-600:], rc=q.returncode)
    if run:
        cc = _console(run, ("guest_ctrl_console.log", "ctrl_console.log"))
        rc = _console(run, ("guest_rec_console.log", "rec_console.log"))
        if cc and rc:
            v = subprocess.run([str(SAROS_PY), "-m", "saros.verify_rec", "--rec", str(copy), "--sim", str(run / "sim"),
                                "--ctrl-console", str(cc), "--rec-console", str(rc), "--out", str(out / "vr"),
                                "--label", "fault lab"], cwd=str(HOST), env=env, capture_output=True, text=True, timeout=300)
            vp = out / "vr_verify_rec.json"
            if v.returncode in (0, 1) and vp.exists():
                d = json.load(open(vp))
                res["verify_rec"] = dict(ok=True, PASS=d["PASS"], failed=[k for k, x in d["checks"].items() if not x["ok"]],
                                         report=rel(vp))
            else:
                res["verify_rec"] = dict(ok=False, error=(v.stderr or v.stdout)[-600:], rc=v.returncode)
        else:
            res["verify_rec"] = dict(ok=False, error="no controller / recorder console logs in the source run", rc=None)
    else:
        res["verify_rec"] = dict(ok=False, error="no simulator logs next to the source recording", rc=None)
    return res


def _work(session, src_rel, k, keys):
    try:
        src = safe_path(src_rel)
        sha0 = _sha(src)
        data = open(src, "rb").read()
        run = _run_dir_for(src_rel)
        R = recordings.load(src_rel)[0].records
        results = []
        for key in ["control"] + keys:
            _state["progress"] = key
            d = session / key
            d.mkdir(parents=True)
            copy = d / ("rec_%s.bin" % key)
            if key == "control":
                out, inspect, sc = data, k, None
            else:
                sc = SCENARIOS[key]
                out = sc["fn"](data, _tamper().recs_of(data), k)
                inspect = k + sc["inspect"]
            with open(copy, "xb") as f:
                f.write(out)
            meta = dict(scenario=key, source_recording=src_rel, source_sha256=sha0, source_run=rel(run) if run else None,
                        record_index=k, cycle=int(R["cycle"][k]), sim_step=int(R["echo_sim_step"][k]),
                        episode=int(R["obs_episode_id"][k]), seq=int(R["seq"][k]),
                        injected=sc["what"] if sc else "none (unmodified copy)", copy=rel(copy), copy_sha256=_sha(copy),
                        created=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            json.dump(meta, open(d / "fault.json", "x"), indent=2)
            V = _validators(copy, d, run)
            Q, VR = V["quality"], V["verify_rec"]
            ep = meta["episode"]
            q_flag = Q.get("ok") and (not Q["file_gate_ok"] or Q["episodes"].get(ep, {}).get("status") == "REJECT")
            v_flag = VR.get("ok") and VR["PASS"] is False
            detected = bool(q_flag or v_flag)
            n_copy = len(recordings.load(rel(copy))[0].records)
            results.append(dict(
                key=key, label=sc["label"] if sc else "Control (no fault)", what=meta["injected"],
                expect=sc["expect"] if sc else "both validators PASS; affected episode ACCEPT", meta=meta,
                quality=Q, verify_rec=VR, detected=detected,
                detected_by=[n for n, f in (("saros.quality", q_flag), ("saros.verify_rec", v_flag)) if f],
                affected_episode_status=Q["episodes"].get(ep, {}).get("status") if Q.get("ok") else None,
                affected_episode_reasons=Q["episodes"].get(ep, {}).get("reasons") if Q.get("ok") else None,
                inspect=dict(recording=rel(copy), i=max(0, min(inspect, n_copy - 1))) if n_copy else None))
        sha1 = _sha(src)
        faults = [r for r in results if r["key"] != "control"]
        ctrl = results[0]
        summary = dict(injected=len(faults), detected=sum(r["detected"] for r in faults),
                       not_detected=sum(not r["detected"] for r in faults),
                       validator_errors=sum(1 for r in results for v in (r["quality"], r["verify_rec"])
                                            if not v.get("ok") and v.get("rc") is not None),
                       affected_cycles=sorted({r["meta"]["cycle"] for r in faults}),
                       episodes_rejected=sorted({r["meta"]["episode"] for r in faults if r["affected_episode_status"] == "REJECT"}),
                       control_pass=bool(ctrl["quality"].get("ok") and ctrl["quality"]["file_gate_ok"]
                                         and ctrl["affected_episode_status"] == "ACCEPT"
                                         and (ctrl["verify_rec"].get("PASS") is True or not ctrl["verify_rec"].get("ok"))),
                       control_verify_rec=ctrl["verify_rec"].get("PASS"),
                       source_unchanged=sha0 == sha1, source_sha256=sha0)
        res = dict(session=rel(session), source=src_rel, record_index=k, created=time.time(), results=results,
                   summary=summary, note_delay=NOTE_DELAY)
        json.dump(res, open(session / "results.json", "x"), indent=2, default=str)
    except Exception as e:  # noqa: BLE001
        _state["error"] = "%s: %s" % (type(e).__name__, e)
    finally:
        _state.update(running=False, progress=None)


def start(src_rel, record_index=None, scenarios=None):
    if READ_ONLY:  # second line of defence; the API already refuses every write in the public demo
        raise PermissionError("read-only public demo: fault injection is disabled; the results shown are pre-generated")
    with _lock:
        if _state["running"]:
            raise RuntimeError("a fault-lab run is in progress")
        _, S = validate_source(src_rel)
        n = S["records"]
        k = int(record_index) if record_index is not None else n // 2
        if not 1 <= k < n - 1:
            raise ValueError("record index must be between 1 and %d" % (n - 2))
        keys = [s for s in (scenarios or list(SCENARIOS)) if s in SCENARIOS]
        if not keys:
            raise ValueError("no known scenario selected")
        session = ROOT / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        session.mkdir(parents=True)
        _state.update(running=True, session=session, error=None, progress="starting")
        threading.Thread(target=_work, args=(session, src_rel, k, keys), daemon=True).start()
        return status()


def status():
    last = None
    if ROOT.exists():
        done = sorted(p for p in ROOT.iterdir() if (p / "results.json").exists())
        if done:
            last = json.load(open(done[-1] / "results.json"))
    return dict(source="GENERATED" if last else "OFFLINE", running=_state["running"], progress=_state["progress"],
                error=_state["error"], last=last, root=rel(ROOT) if ROOT.exists() else "dashboard/var/faults",
                read_only=READ_ONLY, pregenerated=DEMO,
                scenarios={k: dict(label=v["label"], what=v["what"], expect=v["expect"]) for k, v in SCENARIOS.items()},
                note_delay=NOTE_DELAY)


def reset():
    if READ_ONLY:
        raise PermissionError("read-only public demo: reset is disabled")
    with _lock:
        if _state["running"]:
            raise RuntimeError("a fault-lab run is in progress")
        if ROOT.exists():
            r = ROOT.resolve()
            # never anything else: only a faults* directory directly under dashboard/var or generated/
            assert r.parent in (VAR.resolve(), GENERATED.resolve()) and r.name.startswith("faults")
            shutil.rmtree(r)
        _state.update(error=None)
        recordings._load.cache_clear()
        return status()
