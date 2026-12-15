"""Paths and read-only safety rules for the SAROS dashboard adapter.

The adapter READS: evidence/ (historical, never written), runs/ (scratch output of the README/QNX procedures),
dashboard/var/ (dashboard-owned outputs: host-only live runs and job outputs). It WRITES only into dashboard/var/.
"""
import os
import sys
from pathlib import Path

REPO = Path(os.environ.get("SAROS_REPO", "~/saros")).expanduser().resolve()
EVIDENCE = REPO / "evidence"
SCRATCH = REPO / "runs"
VAR = REPO / "dashboard" / "var"
HOST = REPO / "host"
SAROS_PY = Path(os.environ.get("SAROS_PY", "~/saros-venv/bin/python")).expanduser()
LEROBOT_PY = Path(os.environ.get("LEROBOT_PY", "~/lerobot-venv/bin/python")).expanduser()
READ_ROOTS = (EVIDENCE, SCRATCH, VAR)

if str(HOST) not in sys.path:
    sys.path.insert(0, str(HOST))  # reuse saros.recfile / saros.quality / saros.wire (no parallel implementation)


def rel(p) -> str:
    return str(Path(p).resolve().relative_to(REPO))


def safe_path(relpath: str) -> Path:
    """Resolve a repo-relative path and refuse anything outside the readable roots (no traversal, no symlink escape)."""
    p = (REPO / relpath).resolve()
    if not any(p == r or r in p.parents for r in READ_ROOTS):
        raise PermissionError("path outside readable roots: %s" % relpath)
    if not p.exists():
        raise FileNotFoundError(relpath)
    return p


def var_dir(*parts) -> Path:
    d = VAR.joinpath(*parts)
    d.mkdir(parents=True, exist_ok=True)
    return d
