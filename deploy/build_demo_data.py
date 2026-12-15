#!/usr/bin/env python3
"""Curated, verifiable data for the public read-only SAROS demo.

deploy/demo_manifest.json is the single allowlist: every file the public backend may read is listed there with its
source in this repository, purpose, kind (RECORDED / GENERATED / ASSET), SHA-256 of the source and of the packaged
copy, and the only transformation ever applied (none, or redaction of the host home directory prefix in three JSON
metadata fields). Original evidence is only read.

  python3 deploy/build_demo_data.py select              (maintainers) rebuild the manifest from the selection below
  python3 deploy/build_demo_data.py build --out DIR     copy + verify every manifest entry into DIR (used by Docker)
  python3 deploy/build_demo_data.py verify --out DIR    re-verify a built tree
  python3 deploy/build_demo_data.py dockerignore        write .dockerignore that admits only manifest sources
Standard library only.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy" / "demo_manifest.json"
GEN = "deploy/demo_generated"  # committed, pre-generated fault-lab results (see deploy/README.md)

# host home-directory prefix (never the QNX guest's /data/home/root): redacted to "~/" where it occurs in metadata
HOME_RE = re.compile(rb"/home/(?!root/)[A-Za-z0-9_.-]+/")
PRIVATE_RE = re.compile(rb"(/home/(?!root/)[A-Za-z0-9_.-]+/|[A-Za-z]:\\\\Users\\\\|/mnt/[a-z]/Users/|/Users/[A-Za-z0-9_.-]+/)")
TEXT = (".json", ".csv", ".log", ".md", ".txt", ".xml")

R2, R3 = "evidence/v0.2/step4_integration/run2", "evidence/v0.2/step4_integration/run3_stall"
V4, X3 = "evidence/v0.4", "evidence/v0.3/step3_export/run1"
REC_RUNS = [f"{p}_c{c}_rec_{l}_r{r}" for p in ("qnx", "py") for c, l in ((2, "noload"), (4, "load")) for r in (1, 2, 3)]
FULL_RUNS = ["qnx_c4_rec_load_r1", "py_c4_rec_load_r1"]


def _sel():
    """(source, kind, purpose, redact) for every packaged file."""
    S = []
    add = lambda src, kind, why, redact=False: S.append((src, kind, why, redact))  # noqa: E731
    for d, name, why in ((R2, "run2", "Phase 2 QNX run: clean recording, 5999 records"),
                         (R3, "run3_stall", "Phase 2 QNX run with a stalled recorder: 240 counted drops")):
        add(f"{d}/rec_{name}.bin", "RECORDED", why + " (saros-rec file written in the QNX guest)")
        for f in ("sim_cmd.csv", "sim_state.csv"):
            add(f"{d}/{f}", "RECORDED", "simulator log of the same run (independent cross-check, 3D replay)")
        for f in ("guest_ctrl_console.log", "guest_rec_console.log"):
            add(f"{d}/{f}", "RECORDED", "QNX guest console: saros-ctrl / saros-rec exit summaries (priority, counters)")
        add(f"{d}/rec_verify_rec.json", "RECORDED", "Phase 2 verify_rec result for this recording")
        add(f"{d}/sim_summary.json", "RECORDED", "simulator summary (applied actions, states sent)", True)
    for k in ("bitflip", "swap_action", "obs_shift", "drop_record"):
        add(f"{R2}/negative/rec_{k}.bin", "RECORDED", "Phase 2 negative control: tampered copy made by tools/rec_tamper.py")
    for f in ("periods_raw.csv", "per_run.json", "aggregate.json"):
        add(f"{V4}/analysis/{f}", "RECORDED", "Phase 4 benchmark analysis (all 24 runs; raw periods are recomputed)")
    add(f"{V4}/REPORT.md", "RECORDED", "Phase 4 benchmark report")
    for r in REC_RUNS:
        d = f"{V4}/runs/{r}"
        add(f"{d}/rec_{r}.bin", "RECORDED", "Phase 4 recorder-on run: recorder file (ring trailer, drops, max_batch)")
        for f in ("rec_console.log", "ctrl_console.log"):
            add(f"{d}/{f}", "RECORDED", "controller / recorder console summary of this run")
        add(f"{d}/rec_verify_rec.json", "RECORDED", "verify_rec result for this run")
        if r in FULL_RUNS:
            for f in ("sim_cmd.csv", "sim_state.csv"):
                add(f"{d}/{f}", "RECORDED", "simulator log (Robot Lab replay, independent cross-check)")
            add(f"{d}/config.json", "RECORDED", "run configuration")
            add(f"{d}/sim_summary.json", "RECORDED", "simulator summary", True)
            add(f"{d}/verify_run.json", "RECORDED", "verify_run P1-P6 result", True)
            for p in sorted((ROOT / d / "quality").glob("*.json")):
                add(str(p.relative_to(ROOT)), "RECORDED", "saros.quality episode report for this run")
    for ex in ("run2", "run3_stall", "corrupt_bitflip"):
        for p in sorted((ROOT / X3 / ex).rglob("*")):
            if p.is_file():
                r = str(p.relative_to(ROOT))
                add(r, "RECORDED", "Phase 3 LeRobot export / quality reports (%s)" % ex, r.endswith("export_manifest.json"))
    for ex in ("run2", "run3_stall"):
        for w in ("accepted", "rejected"):
            p = f"{X3}/{ex}_validate_{w}.json"
            if (ROOT / p).exists():
                add(p, "RECORDED", "Phase 3 validate_lerobot result (%s, %s)" % (ex, w))
    # SO-101 model: the MJCF the simulator runs + exactly the visual meshes the dashboard renders
    sys.path.insert(0, str(ROOT / "dashboard" / "backend"))
    from saros_dash import model as M  # noqa: E402
    add("third_party/so101/so101.xml", "ASSET", "SO-101 MJCF (MuJoCo Menagerie robotstudio_so101, Apache-2.0)")
    for name, m in sorted(M.model()["meshes"].items()):
        add("third_party/so101/assets/" + m["file"], "ASSET", "SO-101 visual mesh '%s' (Apache-2.0)" % name)
    for f in ("third_party/so101/LICENSE", "third_party/SO101_PROVENANCE.md", "LICENSE", "NOTICE"):
        add(f, "ASSET", "licence / provenance")
    for p in sorted((ROOT / GEN).rglob("*")):
        if p.is_file():
            add(str(p.relative_to(ROOT)), "GENERATED", "pre-generated fault-lab result: isolated test copy or real validator output")
    return S


def sha(b):
    return hashlib.sha256(b).hexdigest()


def packaged_path(src):
    return src[len(GEN) + 1:] if src.startswith(GEN + "/") else src


def transform(data, redact):
    return HOME_RE.sub(b"~/", data) if redact else data


def private_hit(path, data):
    return path.endswith(TEXT) and PRIVATE_RE.search(data) is not None


def select():
    files = []
    for src, kind, why, redact in _sel():
        raw = (ROOT / src).read_bytes()
        out = transform(raw, redact)
        if redact and out == raw:
            redact = False
        if private_hit(src, out):
            raise SystemExit("privacy gate: %s still contains a host path; add redaction or leave it out" % src)
        files.append(dict(path=packaged_path(src), source=src, kind=kind, purpose=why, bytes=len(out), sha256=sha(out),
                          source_sha256=sha(raw), transform="redact_host_home_prefix" if redact else None,
                          provenance=("SAROS evidence in this repository (%s)" % src.split("/")[1]) if src.startswith("evidence/")
                          else "fault lab, real validators on isolated copies" if kind == "GENERATED" else "vendored asset"))
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    M = dict(schema="saros.demo_manifest/1", source_commit=commit or None,
             transforms=dict(redact_host_home_prefix="the host home-directory prefix '/home/<user>/' replaced by '~/' "
                             "(metadata paths only; no measurement or record is changed)"),
             files=files)
    MANIFEST.write_text(json.dumps(M, indent=1) + "\n")
    print("manifest: %d files, %.1f MB" % (len(files), sum(f["bytes"] for f in files) / 1e6))


def build(out, verify_only=False):
    M = json.loads(MANIFEST.read_text())
    out = Path(out).resolve()
    seen = set()
    for f in M["files"]:
        p = f["path"]
        assert p not in seen and not p.startswith("/") and ".." not in p.split("/"), p
        seen.add(p)
        dst = out / p
        if verify_only:
            data = dst.read_bytes()
        else:
            raw = (ROOT / f["source"]).read_bytes()
            if sha(raw) != f["source_sha256"]:
                raise SystemExit("source changed since the manifest was made: %s" % f["source"])
            data = transform(raw, f["transform"] == "redact_host_home_prefix")
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        if sha(data) != f["sha256"]:
            raise SystemExit("checksum mismatch: %s" % p)
        if private_hit(p, data):
            raise SystemExit("privacy gate: %s" % p)
    # public manifest inside the tree (served as the demo's provenance record)
    pub = dict(M, files=[{k: v for k, v in f.items()} for f in M["files"]])
    body = json.dumps(pub, indent=1, sort_keys=True).encode()
    pub["manifest_sha256"] = sha(body)
    if not verify_only:
        (out / "MANIFEST.json").write_text(json.dumps(pub, indent=1, sort_keys=True) + "\n")
    print("%s %d files, %.1f MB in %s" % ("verified" if verify_only else "built", len(seen),
                                          sum(f["bytes"] for f in M["files"]) / 1e6, out.name))


def dockerignore():
    M = json.loads(MANIFEST.read_text())
    lines = ["# Generated by deploy/build_demo_data.py dockerignore. Allowlist: everything is excluded, then only the",
             "# backend source, the saros package and the manifest's sources are admitted into the build context.",
             "*", "!deploy/build_demo_data.py", "!deploy/demo_manifest.json", "!dashboard/backend/requirements-deploy.txt",
             "!dashboard/backend/saros_dash/*.py", "!host/saros/*.py"]
    lines += ["!" + f["source"] for f in M["files"]]
    lines += ["**/__pycache__", "**/*.pyc"]
    (ROOT / ".dockerignore").write_text("\n".join(lines) + "\n")
    print(".dockerignore: %d entries" % len(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["select", "build", "verify", "dockerignore"])
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "select":
        select()
    elif a.cmd == "dockerignore":
        dockerignore()
    else:
        if not a.out:
            raise SystemExit("--out is required")
        build(a.out, verify_only=a.cmd == "verify")
