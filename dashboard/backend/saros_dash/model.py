"""SO-101 model for the 3D digital twin, parsed from the vendored MuJoCo Menagerie MJCF (third_party/so101/so101.xml,
unmodified, Apache-2.0) — the SAME model the SAROS simulator runs. Read-only.

Output: the kinematic tree (bodies with pos / unit quaternion, hinge joints with axis / range, visual geoms with
mesh / primitive, pos, unit quaternion, rgba). Rules follow MuJoCo:
  * quaternions are w x y z and are normalised (MJCF allows e.g. "1 1 1 1");
  * default classes nest; a body's childclass applies to its descendants unless an element names its own class;
  * a geom is VISUAL if its group is 0, 1 or 2 (the groups MuJoCo's viewer shows by default) — this keeps the class
    "visual" meshes and the camera PCB/lens and drops the collision classes (groups 3 and 4);
  * mesh name defaults to the file name without extension; meshdir="assets".
"""
import hashlib
import math
import xml.etree.ElementTree as ET
from functools import lru_cache

from .paths import REPO

MODEL = REPO / "third_party" / "so101" / "so101.xml"
MESHDIR = REPO / "third_party" / "so101" / "assets"


def _f(s, n=None):
    v = [float(x) for x in s.split()]
    if n is not None and len(v) != n:
        raise ValueError("expected %d numbers: %r" % (n, s))
    return v


def _quat(attrs):
    if "quat" in attrs:
        w, x, y, z = _f(attrs["quat"], 4)
    elif "euler" in attrs:  # compiler default eulerseq="xyz" (intrinsic), angle="radian" (set in this model)
        a, b, c = _f(attrs["euler"], 3)
        w, x, y, z = _euler_xyz(a, b, c)
    else:
        w, x, y, z = 1.0, 0.0, 0.0, 0.0
    n = math.sqrt(w * w + x * x + y * y + z * z)
    return [w / n, x / n, y / n, z / n]


def _qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return [aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw]


def _euler_xyz(a, b, c):
    q = [1.0, 0.0, 0.0, 0.0]
    for ang, ax in ((a, (1, 0, 0)), (b, (0, 1, 0)), (c, (0, 0, 1))):  # intrinsic: post-multiply
        s = math.sin(ang / 2)
        q = _qmul(q, [math.cos(ang / 2), ax[0] * s, ax[1] * s, ax[2] * s])
    return q


def _defaults(root):
    """class name -> {tag: attrs} with nested inheritance."""
    out = {}

    def walk(el, parent):
        name = el.get("class", "main")
        cur = {t: dict(a) for t, a in parent.items()}
        for ch in el:
            if ch.tag != "default":
                cur.setdefault(ch.tag, {}).update(ch.attrib)
        out[name] = cur
        for ch in el:
            if ch.tag == "default":
                walk(ch, cur)

    d = root.find("default")
    if d is not None:
        walk(d, {})
    return out


@lru_cache(maxsize=1)
def model():
    root = ET.parse(MODEL).getroot()
    D = _defaults(root)
    meshes = {}
    for m in root.find("asset").iter("mesh"):
        f = m.get("file")
        name = m.get("name") or f.rsplit(".", 1)[0]
        meshes[name] = dict(file=f, scale=_f(m.get("scale", "1 1 1"), 3))
    materials = {m.get("name"): _f(m.get("rgba", "1 1 1 1"), 4) for m in root.find("asset").iter("material")}
    joints_order = []

    def geom(el, cls):
        a = dict(D.get(el.get("class", cls), {}).get("geom", {}))
        a.update(el.attrib)
        group = int(a.get("group", "0"))
        if group > 2:
            return None
        t = a.get("type", "sphere")
        rgba = materials.get(a.get("material")) if a.get("material") else None
        if "rgba" in a and not a.get("material"):
            rgba = _f(a["rgba"], 4)
        g = dict(type=t, pos=_f(a.get("pos", "0 0 0"), 3), quat=_quat(a), group=group, rgba=rgba or [0.5, 0.5, 0.5, 1],
                 material=a.get("material"), name=a.get("name"))
        if t == "mesh":
            g["mesh"] = a["mesh"]
        else:
            g["size"] = _f(a.get("size", "0.01"))
        return g

    def body(el, cls):
        cls = el.get("childclass", cls)
        b = dict(name=el.get("name"), pos=_f(el.get("pos", "0 0 0"), 3), quat=_quat(el.attrib), joints=[], geoms=[], children=[])
        for ch in el:
            if ch.tag == "joint":
                a = dict(D.get(ch.get("class", cls), {}).get("joint", {}))
                a.update(ch.attrib)
                ax = _f(a.get("axis", "0 0 1"), 3)
                n = math.sqrt(sum(v * v for v in ax))
                j = dict(name=a["name"], type=a.get("type", "hinge"), axis=[v / n for v in ax],
                         pos=_f(a.get("pos", "0 0 0"), 3), range=_f(a["range"], 2) if "range" in a else None)
                b["joints"].append(j)
                joints_order.append(j["name"])
            elif ch.tag == "geom":
                g = geom(ch, cls)
                if g:
                    b["geoms"].append(g)
            elif ch.tag == "body":
                b["children"].append(body(ch, cls))
        return b

    wb = root.find("worldbody")
    bodies = [body(b, "main") for b in wb.findall("body")]
    used = sorted({g["mesh"] for b in _iter(bodies) for g in b["geoms"] if g["type"] == "mesh"})
    ctrl = {a.get("joint"): _f(a.get("ctrlrange"), 2) for a in root.find("actuator") if a.get("ctrlrange")}
    return dict(
        source=dict(file="third_party/so101/so101.xml", sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                    note="MuJoCo Menagerie robotstudio_so101 @ 526cc497, vendored unmodified (Apache-2.0); same model as the SAROS simulator"),
        frame="MuJoCo world frame: Z up, metres, quaternions w x y z (normalised)",
        joints=joints_order, ctrlrange=ctrl, bodies=bodies,
        meshes={k: dict(v, bytes=(MESHDIR / v["file"]).stat().st_size) for k, v in meshes.items() if k in used},
    )


def _iter(bodies):
    for b in bodies:
        yield b
        yield from _iter(b["children"])


def mesh_path(name):
    m = model()["meshes"].get(name)
    if not m:
        raise FileNotFoundError("mesh %s is not a visual mesh of the model" % name)
    return MESHDIR / m["file"]
