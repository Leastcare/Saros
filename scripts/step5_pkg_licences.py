"""List licence metadata + licence files for every package installed in step 5 (read-only)."""
import importlib.metadata as m
import os

PKGS = ["mujoco", "mujoco-core", "mujoco-studio", "mujoco-studio-wasm", "numpy", "glfw", "pyopengl", "websockets"]
for p in PKGS:
    d = m.distribution(p)
    md = d.metadata
    print("=== %s %s" % (p, d.version))
    print("  License-Expression:", md.get("License-Expression"))
    print("  License:", (md.get("License") or "").splitlines()[0][:100] if md.get("License") else None)
    for c in md.get_all("Classifier") or []:
        if c.startswith("License"):
            print("  Classifier:", c)
    files = [str(f) for f in (d.files or []) if any(k in str(f).lower() for k in ("licen", "copying", "notice"))]
    for f in files:
        path = d.locate_file(f)
        first = ""
        if os.path.isfile(path):
            with open(path, errors="replace") as fh:
                first = " | ".join(l.strip() for l in fh.readlines()[:3] if l.strip())[:110]
        print("  file:", f, "->", first)
