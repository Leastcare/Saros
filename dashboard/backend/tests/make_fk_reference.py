"""Generate the forward-kinematics reference for the 3D twin from MuJoCo itself (run with ~/saros-venv, which has
mujoco 4.1.0): body world positions and orientations for several joint vectors, including a pose from a real SAROS
recording. The dashboard's browser test applies the same joint vectors to the Three.js robot and must match.
Usage: ~/saros-venv/bin/python dashboard/backend/tests/make_fk_reference.py > dashboard/backend/tests/fk_reference.json"""
import json
import sys

import mujoco
import numpy as np

sys.path.insert(0, "host")
from saros import wire  # noqa: E402
from saros.recfile import RecFile  # noqa: E402

m = mujoco.MjModel.from_xml_path("third_party/so101/so101.xml")
d = mujoco.MjData(m)
J = list(wire.JOINT_NAMES)
rec = RecFile("evidence/v0.2/step4_integration/run2/rec_run2.bin").records
poses = {
    "zero": [0.0] * 6,
    "limits_mixed": [1.2, -1.0, 1.3, -0.9, 2.0, 1.5],
    "negative": [-0.8, 0.7, -1.2, 1.1, -2.2, -0.1],
    "recorded_run2_rec3000": [float(x) for x in rec["obs_q"][3000]],
}
out = dict(mujoco=mujoco.__version__, model="third_party/so101/so101.xml", joints=J, poses={})
for name, q in poses.items():
    d.qpos[:] = 0
    for j, n in enumerate(J):
        d.qpos[m.jnt_qposadr[m.joint(n).id]] = q[j]
    mujoco.mj_kinematics(m, d)
    out["poses"][name] = dict(q=q, bodies={m.body(i).name: dict(xpos=[round(float(v), 9) for v in d.xpos[i]],
                                                                   xquat=[round(float(v), 9) for v in d.xquat[i]])
                                           for i in range(1, m.nbody)})
json.dump(out, sys.stdout, indent=1)
