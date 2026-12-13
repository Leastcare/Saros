"""SO-101 command limits (rad), matching qnx/common/saros_limits.h and the MJCF actuator ctrlrange.

Source of truth: third_party/so101/so101.xml (MuJoCo Menagerie robotstudio_so101 @ 526cc497), lines 255-260.
Test U5 checks LO/HI here == saros_limits.h == float32(MJCF ctrlrange). Do not change without approval.
"""
import os
import re

from .wire import JOINT_NAMES, NJ

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MJCF_SCENE = os.path.join(REPO, "third_party", "so101", "scene.xml")
LIMITS_HEADER = os.path.join(REPO, "qnx", "common", "saros_limits.h")

LO = (-1.91986, -1.74533, -1.69, -1.65806, -2.74385, -0.17453)
HI = (1.91986, 1.74533, 1.69, 1.65806, 2.84121, 1.74533)
assert len(LO) == len(HI) == NJ


def load_mjcf_ctrlrange(path=MJCF_SCENE):
    """Return {actuator_name: (lo, hi, target_joint_name)} from the compiled MJCF (requires mujoco)."""
    import mujoco

    m = mujoco.MjModel.from_xml_path(path)
    out = {}
    for a in range(m.nu):
        lo, hi = m.actuator_ctrlrange[a]
        out[m.actuator(a).name] = (float(lo), float(hi), m.joint(int(m.actuator_trnid[a][0])).name)
    return out


def parse_limits_header(path=LIMITS_HEADER):
    """Return (lo_tuple, hi_tuple) of the float literals in saros_limits.h."""
    text = open(path).read()
    res = []
    for name in ("SAROS_SO101_LO_INIT", "SAROS_SO101_HI_INIT"):
        m = re.search(r"#define\s+%s\s+\{([^}]*)\}" % name, text)
        vals = [v.strip().rstrip("f") for v in m.group(1).split(",")]
        res.append(tuple(float(v) for v in vals))
    return tuple(res)


def names():
    return JOINT_NAMES
