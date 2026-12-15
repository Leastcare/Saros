#!/usr/bin/env python3
"""Pre-generate the fault-lab results shown by the public demo (maintainers, local machine only).

Runs the dashboard's real fault lab (saros_dash.faults: injection into isolated copies, then the real
`python -m saros.quality` and `python -m saros.verify_rec` as subprocesses) against a BUILT demo tree, so every path in
the results is relative to that tree, then copies the session into deploy/demo_generated/generated/faults/.

  python3 deploy/build_demo_data.py build --out /tmp/saros_demo
  SAROS_REPO=/tmp/saros_demo SAROS_HOST=$PWD/host SAROS_TOOLS=$PWD/tools \
    SAROS_FAULT_ROOT=/tmp/saros_demo/generated/faults SAROS_PY=<python with numpy> \
    python3 deploy/generate_fault_results.py
  python3 deploy/build_demo_data.py select && python3 deploy/build_demo_data.py dockerignore
Requires the dashboard backend's dependencies (FastAPI is not needed; numpy is).
"""
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard" / "backend"))
assert os.environ.get("SAROS_DEPLOYMENT_MODE", "local") == "local", "run in local mode"
from saros_dash import faults  # noqa: E402
from saros_dash.paths import REPO  # noqa: E402

SOURCE = "evidence/v0.2/step4_integration/run2/rec_run2.bin"
if faults.ROOT.exists():
    shutil.rmtree(faults.ROOT)
faults.start(SOURCE)  # default k = middle of the file
while faults.status()["running"]:
    time.sleep(0.5)
st = faults.status()
if st["error"] or not st["last"]:
    raise SystemExit("fault lab failed: %s" % st["error"])
s = st["last"]["summary"]
print("injected %(injected)d detected %(detected)d not_detected %(not_detected)d control_pass %(control_pass)s "
      "validator_errors %(validator_errors)d source_unchanged %(source_unchanged)s" % s)
if not (s["detected"] == s["injected"] == 5 and s["control_pass"] and s["source_unchanged"] and not s["validator_errors"]):
    raise SystemExit("unexpected result; nothing copied")
dst = ROOT / "deploy" / "demo_generated" / "generated" / "faults"
if dst.exists():
    shutil.rmtree(dst)
session = Path(REPO / st["last"]["session"])
shutil.copytree(session, dst / session.name)
print("copied", session.name, "->", dst.relative_to(ROOT))
