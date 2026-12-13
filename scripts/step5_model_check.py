"""Step 5c: verify the SO-101 MJCF with MuJoCo (read-only). Usage: step5_model_check.py <robotstudio_so101 dir>

Reports, from the compiled model AND the raw XML: timestep, integrator, joints (type, range, limited),
actuators (transmission target, gain/bias type and params -> actuator kind, ctrlrange, forcerange),
keyframes, and a comparison with the joint table in docs/context/02_ARCHITECTURE.md.
"""
import os
import re
import sys

import mujoco
import numpy as np

D = sys.argv[1]
EXPECTED_JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
DOC_TABLE = {  # docs/context/02_ARCHITECTURE.md ("from MuJoCo Menagerie so101.xml [V]")
    "shoulder_pan": (-1.91986, 1.91986), "shoulder_lift": (-1.74533, 1.74533), "elbow_flex": (-1.69, 1.69),
    "wrist_flex": (-1.65806, 1.65806), "wrist_roll": (-2.74385, 2.84121), "gripper": (-0.17453, 1.74533)}

print("mujoco", mujoco.__version__, "numpy", np.__version__)
for xml in ("so101.xml", "scene.xml"):
    m = mujoco.MjModel.from_xml_path(os.path.join(D, xml))
    print("\n##### compiled %s" % xml)
    print("timestep %.6g s, integrator %s, njnt %d, nu %d, nq %d, nv %d, nkey %d" % (
        m.opt.timestep, mujoco.mjtIntegrator(m.opt.integrator).name, m.njnt, m.nu, m.nq, m.nv, m.nkey))
    print("substeps per 10 ms control period: %.6f" % (0.010 / m.opt.timestep))

m = mujoco.MjModel.from_xml_path(os.path.join(D, "scene.xml"))
print("\n##### joints (scene.xml)")
for j in range(m.njnt):
    print("  [%d] %-14s type=%-6s limited=%d range=[%.6f, %.6f] qposadr=%d dofadr=%d" % (
        j, m.joint(j).name, mujoco.mjtJoint(m.jnt_type[j]).name, m.jnt_limited[j], m.jnt_range[j][0], m.jnt_range[j][1],
        m.jnt_qposadr[j], m.jnt_dofadr[j]))

print("\n##### actuators (scene.xml)")
for a in range(m.nu):
    trn = mujoco.mjtTrn(m.actuator_trntype[a]).name
    tgt = m.joint(m.actuator_trnid[a][0]).name if trn == "mjTRN_JOINT" else "?"
    gt, bt = mujoco.mjtGain(m.actuator_gaintype[a]).name, mujoco.mjtBias(m.actuator_biastype[a]).name
    kp = m.actuator_gainprm[a][0]
    bp = m.actuator_biasprm[a][:3]
    kind = "POSITION (gain fixed kp, bias affine [0,-kp,-kv])" if (gt == "mjGAIN_FIXED" and bt == "mjBIAS_AFFINE"
                                                                   and abs(bp[1] + kp) < 1e-9 and bp[0] == 0) else "OTHER"
    print("  [%d] %-14s trn=%s -> joint %-14s gain=%s kp=%.6g bias=%s biasprm=[%.6g, %.6g, %.6g] => %s" % (
        a, m.actuator(a).name, trn, tgt, gt, kp, bt, bp[0], bp[1], bp[2], kind))
    print("       ctrllimited=%d ctrlrange=[%.6f, %.6f] forcelimited=%d forcerange=[%.6g, %.6g]" % (
        m.actuator_ctrllimited[a], m.actuator_ctrlrange[a][0], m.actuator_ctrlrange[a][1],
        m.actuator_forcelimited[a], m.actuator_forcerange[a][0], m.actuator_forcerange[a][1]))

print("\n##### keyframes (scene.xml)")
for k in range(m.nkey):
    print("  [%d] %-8s qpos=%s ctrl=%s" % (k, m.key(k).name, np.round(m.key_qpos[k], 6).tolist(), np.round(m.key_ctrl[k], 6).tolist()))

print("\n##### checks")
jn = [m.joint(j).name for j in range(m.njnt)]
an = [m.actuator(a).name for a in range(m.nu)]
tg = [m.joint(m.actuator_trnid[a][0]).name for a in range(m.nu)]
print("joint names == expected 6, in order:", jn == EXPECTED_JOINTS, jn)
print("actuator names:", an)
print("actuator targets == expected joints, in order:", tg == EXPECTED_JOINTS)
print("\n##### ctrlrange vs docs/context/02_ARCHITECTURE.md table, and vs joint range")
for a in range(m.nu):
    j = tg[a]
    lo, hi = m.actuator_ctrlrange[a]
    dlo, dhi = DOC_TABLE[j]
    jid = m.joint(j).id
    jlo, jhi = m.jnt_range[jid]
    print("  %-14s ctrlrange [%.6f, %.6f] | doc [%.5f, %.5f] match(1e-5): %s | joint range [%.6f, %.6f] equal: %s" % (
        j, lo, hi, dlo, dhi, abs(lo - dlo) < 1e-5 and abs(hi - dhi) < 1e-5, jlo, jhi, abs(lo - jlo) < 1e-12 and abs(hi - jhi) < 1e-12))

print("\n##### raw XML lines with range / ctrlrange / timestep / integrator / class (so101.xml, scene.xml)")
for xml in ("so101.xml", "scene.xml"):
    for i, line in enumerate(open(os.path.join(D, xml)), 1):
        if re.search(r'ctrlrange|\brange=|timestep|integrator|<position|<default|class=|kp=|<key', line):
            print("  %s:%d: %s" % (xml, i, line.strip()[:150]))
