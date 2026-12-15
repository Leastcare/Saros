"""v0.3 export tests, run in the LeRobot venv (lerobot 0.7.1): export real recordings, LOAD the result with LeRobot's
LeRobotDataset and compare every frame (saros.validate_lerobot), corrupt-recording rejection, repeatability, and a
negative control proving the validator fails on a tampered dataset.
Run: PYTHONPATH=host ~/lerobot-venv/bin/python -m pytest host/tests_lerobot"""
import glob
import hashlib
import json
import os
import subprocess
import sys

import pyarrow.parquet as pq
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN2 = os.path.join(ROOT, "evidence/v0.2/step4_integration/run2/rec_run2.bin")
RUN3 = os.path.join(ROOT, "evidence/v0.2/step4_integration/run3_stall/rec_run3_stall.bin")
ENV = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "host"))


def export(rec, out, *extra):
    return subprocess.run([sys.executable, "-m", "saros.export_lerobot", "--rec", rec, "--out", str(out), *extra],
                          env=ENV, capture_output=True, text=True)


def validate(out, which, report):
    from saros.validate_lerobot import validate as v
    r = v(str(out), which)
    with open(report, "x") as f:
        json.dump(r, f, indent=2, default=str)
    return r


@pytest.fixture(scope="module")
def run2_export(tmp_path_factory):
    out = tmp_path_factory.mktemp("e") / "run2"
    p = export(RUN2, out)
    assert p.returncode == 0, p.stderr[-2000:]
    return out


def test_export_run2_layout(run2_export):
    man = json.load(open(run2_export / "export_manifest.json"))
    assert man["status"] == "EXPORTED" and man["lerobot_version"] == "0.7.1"
    assert [m["sim_episode_id"] for m in man["accepted"]] == [0, 1, 2, 3]
    assert [m["sim_episode_id"] for m in man["rejected"]] == [4]
    for d in ("accepted", "rejected"):
        assert os.path.isfile(run2_export / d / "meta/info.json")
        assert glob.glob(str(run2_export / d / "data/chunk-000/*.parquet"))
    info = json.load(open(run2_export / "accepted/meta/info.json"))
    assert info["codebase_version"] == "v3.0" and info["fps"] == 100 and info["total_episodes"] == 4
    assert info["total_frames"] == 5840
    assert info["features"]["observation.state"]["names"][0] == "shoulder_pan"


def test_lerobot_loads_and_matches_accepted(run2_export, tmp_path):
    r = validate(run2_export, "accepted", tmp_path / "v.json")
    assert r["PASS"], json.dumps(r["checks"], default=str)[:3000]


def test_lerobot_loads_and_matches_rejected(run2_export, tmp_path):
    r = validate(run2_export, "rejected", tmp_path / "v.json")
    assert r["PASS"] and r["checks"]["V3_counts"]["num_frames"] == 159


def test_quality_reports_written(run2_export):
    q = sorted(os.listdir(run2_export / "quality"))
    assert q == ["episode_0000.json", "episode_0001.json", "episode_0002.json", "episode_0003.json",
                 "episode_0004.json", "summary.json"]


def test_stall_recording_export(tmp_path):
    out = tmp_path / "run3"
    p = export(RUN3, out)
    assert p.returncode == 0, p.stderr[-2000:]
    man = json.load(open(out / "export_manifest.json"))
    assert [m["sim_episode_id"] for m in man["accepted"]] == [0, 2, 3]
    assert [m["sim_episode_id"] for m in man["rejected"]] == [1, 4]
    rej = {m["sim_episode_id"]: m for m in man["rejected"]}
    assert rej[1]["frames"] == 1220 and any("missing_records=240" in x for x in rej[1]["reasons"])
    assert validate(out, "accepted", tmp_path / "va.json")["PASS"]
    assert validate(out, "rejected", tmp_path / "vr.json")["PASS"]


def test_corrupt_recording_not_exported(tmp_path):
    bad = tmp_path / "bad.bin"
    data = bytearray(open(RUN2, "rb").read())
    data[64 + 168 * 10 + 60] ^= 1
    bad.write_bytes(bytes(data))
    out = tmp_path / "bad_export"
    p = export(str(bad), out)
    assert p.returncode == 2
    man = json.load(open(out / "export_manifest.json"))
    assert man["status"] == "RECORDING_REJECTED" and "file CRC-32 mismatch" in man["file_gate_errors"]
    assert not os.path.exists(out / "accepted") and not os.path.exists(out / "rejected")
    assert os.path.isfile(out / "quality/summary.json")
    assert bad.read_bytes() == bytes(data)  # input untouched


def test_refuses_to_overwrite(run2_export):
    p = export(RUN2, run2_export)
    assert p.returncode != 0 and "refusing to overwrite" in (p.stderr + p.stdout)


def _data_rows(out, which):
    t = pq.read_table(glob.glob(str(out / which / "data/chunk-000/*.parquet"))[0])
    return t.to_pydict()


def test_repeatable_export(run2_export, tmp_path):
    out2 = tmp_path / "run2_again"
    assert export(RUN2, out2).returncode == 0
    for which in ("accepted", "rejected"):
        assert _data_rows(run2_export, which) == _data_rows(out2, which)
        assert json.load(open(run2_export / which / "meta/info.json")) == json.load(open(out2 / which / "meta/info.json"))
    for f in sorted(os.listdir(run2_export / "quality")):
        assert open(run2_export / "quality" / f).read() == open(out2 / "quality" / f).read()
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731
    same = [h(a) == h(b) for a, b in zip(sorted(glob.glob(str(run2_export / "accepted/**/*.parquet"), recursive=True)),
                                         sorted(glob.glob(str(out2 / "accepted/**/*.parquet"), recursive=True)))]
    print("parquet files byte-identical across exports:", same)


def test_validator_negative_control(run2_export, tmp_path):
    """Tamper one action value in a COPY of the exported data parquet: the LeRobot-load validation must FAIL."""
    import shutil
    import pyarrow as pa
    cp = tmp_path / "tampered"
    shutil.copytree(run2_export, cp)
    f = glob.glob(str(cp / "accepted/data/chunk-000/*.parquet"))[0]
    t = pq.read_table(f)
    rows = t.column("action").to_pylist()
    rows[1000][3] = rows[1000][3] + 0.01
    t = t.set_column(t.schema.get_field_index("action"), "action", pa.array(rows, type=t.schema.field("action").type))
    pq.write_table(t, f)
    r = validate(cp, "accepted", tmp_path / "neg.json")
    assert not r["PASS"]
    assert r["checks"]["V4_values"]["float_fields_not_bit_exact"]["action"] == 1
    assert r["checks"]["V6_pairing"]["action_ne_clamped_target"] == 1
