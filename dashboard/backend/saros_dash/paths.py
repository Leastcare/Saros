"""Paths, deployment mode and read-only safety rules for the SAROS dashboard adapter.

Local mode (default): the adapter READS evidence/ (historical, never written), runs/ (scratch output of the
README/QNX procedures), dashboard/var/ (dashboard-owned outputs) and generated/ (if present). It WRITES only into
dashboard/var/.

Public demo mode (SAROS_DEPLOYMENT_MODE=demo): SAROS_REPO points at a curated demo tree built by
deploy/build_demo_data.py. Only files listed in its MANIFEST.json can be read; nothing is written; no process is
started; the host is never inspected.
"""
import json
import os
import sys
from pathlib import Path

MODE = os.environ.get("SAROS_DEPLOYMENT_MODE", "local").strip().lower()
if MODE not in ("local", "demo"):
    raise SystemExit("SAROS_DEPLOYMENT_MODE must be 'local' or 'demo'")
DEMO = MODE == "demo"
READ_ONLY = DEMO

REPO = Path(os.environ.get("SAROS_REPO", "~/saros")).expanduser().resolve()
EVIDENCE = REPO / "evidence"
SCRATCH = REPO / "runs"
VAR = REPO / "dashboard" / "var"
GENERATED = REPO / "generated"  # demo: pre-generated fault-lab results (never real experiment data)
HOST = Path(os.environ.get("SAROS_HOST", str(REPO / "host"))).expanduser().resolve()
TOOLS = Path(os.environ.get("SAROS_TOOLS", str(REPO / "tools"))).expanduser().resolve()
SAROS_PY = Path(os.environ.get("SAROS_PY", "~/saros-venv/bin/python")).expanduser()
LEROBOT_PY = Path(os.environ.get("LEROBOT_PY", "~/lerobot-venv/bin/python")).expanduser()
READ_ROOTS = (EVIDENCE, GENERATED) if DEMO else (EVIDENCE, SCRATCH, VAR, GENERATED)
SCAN_ROOTS = (EVIDENCE,) if DEMO else (EVIDENCE, SCRATCH, VAR)  # where runs / recordings / datasets are discovered

if str(HOST) not in sys.path:
    sys.path.insert(0, str(HOST))  # reuse saros.recfile / saros.quality / saros.wire (no parallel implementation)

# demo allowlist: exactly the files in the packaged manifest (and the directories that contain them)
ALLOW_FILES: frozenset = frozenset()
ALLOW_DIRS: frozenset = frozenset()
MANIFEST = None
if DEMO:
    mp = REPO / "MANIFEST.json"
    if not mp.is_file():
        raise SystemExit("demo mode: %s/MANIFEST.json not found (build the demo data first)" % REPO.name)
    MANIFEST = json.load(open(mp))
    ALLOW_FILES = frozenset(e["path"] for e in MANIFEST["files"])
    ALLOW_DIRS = frozenset(str(Path(p).parents[i]) for p in ALLOW_FILES for i in range(len(Path(p).parents) - 1))


def rel(p) -> str:
    return str(Path(p).resolve().relative_to(REPO))


def _bad_name(relpath: str) -> bool:
    return (not isinstance(relpath, str) or not relpath or len(relpath) > 512 or "\x00" in relpath or "\\" in relpath
            or relpath.startswith(("/", "~")) or ":" in relpath.split("/")[0]
            or any(part in ("..", ".") for part in relpath.split("/")))


def safe_path(relpath: str) -> Path:
    """Resolve a repo-relative path and refuse anything outside the readable roots (no traversal, no symlink escape);
    in demo mode additionally refuse anything not in the packaged manifest."""
    if _bad_name(relpath):
        raise PermissionError("path not allowed")
    p = (REPO / relpath).resolve()
    if not any(p == r or r in p.parents for r in READ_ROOTS):
        raise PermissionError("path not allowed")
    if DEMO:
        r = str(p.relative_to(REPO))
        if r not in ALLOW_FILES and r not in ALLOW_DIRS:
            raise PermissionError("path not allowed")
    if not p.exists():
        raise FileNotFoundError(relpath)
    return p


def var_dir(*parts) -> Path:
    if READ_ONLY:
        raise PermissionError("read-only public demo: nothing is written")
    d = VAR.joinpath(*parts)
    d.mkdir(parents=True, exist_ok=True)
    return d


def deployment():
    return dict(mode=MODE, read_only=READ_ONLY,
                data=dict(files=len(ALLOW_FILES), manifest_sha256=MANIFEST.get("manifest_sha256") if MANIFEST else None,
                          built_from_commit=MANIFEST.get("source_commit") if MANIFEST else None) if DEMO else None)
