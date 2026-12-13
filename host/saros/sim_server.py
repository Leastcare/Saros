"""SAROS host simulator: MuJoCo SO-101 lockstep UDP server.

Lockstep protocol (wire format v1, see wire.py):
  - Binds UDP 127.0.0.1:<port> only.
  - SRCM with flag HELLO      -> reply SRST with the current state; physics does NOT advance.
  - SRCM (action)             -> data.ctrl = cmd (actuator order == joint order), advance 10 ms
                                 (round(0.010 / timestep) = 2 physics steps), sim_step += 1, reply SRST.
  - SRCM with cycle <= last applied cycle -> stale: counted, ignored, no reply.
  - wrong size / wrong magic  -> counted, ignored, no reply.
  - SRCM with flag SHUTDOWN   -> counted, never applied to the physics; server stops.
Each SRST with sim_step = k carries target = scripted target for step k (host-generated, demos.py),
i.e. the command the controller should send next; the server never modifies the controller's command.
Episodes of demos.EPISODE_STEPS steps run back to back (flags: EPISODE_START at the first step of an
episode, EPISODE_END at the last).

Logs (CSV, created exclusively, never overwritten):
  <prefix>_cmd.csv    one row per applied action command
  <prefix>_state.csv  one row per state packet sent
  <prefix>_summary.json counters
Usage: python -m saros.sim_server --port 50000 --duration 75 --out runs/i1/sim
"""
import argparse
import csv
import json
import os
import socket
import time

import mujoco

from . import demos, wire
from .limits import MJCF_SCENE

CONTROL_PERIOD_S = 0.010


class Sim:
    def __init__(self, xml=MJCF_SCENE):
        self.m = mujoco.MjModel.from_xml_path(xml)
        self.d = mujoco.MjData(self.m)
        self.nsub = int(round(CONTROL_PERIOD_S / self.m.opt.timestep))
        assert abs(self.nsub * self.m.opt.timestep - CONTROL_PERIOD_S) < 1e-12, "timestep must divide 10 ms"
        # map by name, not index
        self.qadr = [int(self.m.jnt_qposadr[self.m.joint(n).id]) for n in wire.JOINT_NAMES]
        self.vadr = [int(self.m.jnt_dofadr[self.m.joint(n).id]) for n in wire.JOINT_NAMES]
        self.aid = [self.m.actuator(n).id for n in wire.JOINT_NAMES]
        assert self.aid == list(range(wire.NJ))
        mujoco.mj_forward(self.m, self.d)
        self.sim_step = 0

    def q(self):
        return tuple(float(self.d.qpos[a]) for a in self.qadr)

    def qd(self):
        return tuple(float(self.d.qvel[a]) for a in self.vadr)

    def apply_and_step(self, cmd):
        for j, a in enumerate(self.aid):
            self.d.ctrl[a] = cmd[j]
        for _ in range(self.nsub):
            mujoco.mj_step(self.m, self.d)
        self.sim_step += 1

    def state(self):
        k = self.sim_step
        ep, local = divmod(k, demos.EPISODE_STEPS)
        flags = 0
        if local == 0:
            flags |= wire.ST_EPISODE_START
        if local == demos.EPISODE_STEPS - 1:
            flags |= wire.ST_EPISODE_END
        return wire.State(k, int(round(self.d.time * 1e9)), self.q(), self.qd(), demos.target_at(local), ep, flags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50000)
    ap.add_argument("--duration", type=float, default=75.0, help="max wall seconds after the first packet")
    ap.add_argument("--idle-timeout", type=float, default=30.0, help="exit if no packet for this long")
    ap.add_argument("--out", required=True, help="log path prefix")
    a = ap.parse_args()
    if a.bind != "127.0.0.1":
        raise SystemExit("refusing to bind anything but 127.0.0.1 without approval")

    sim = Sim()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((a.bind, a.port))
    s.settimeout(0.2)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    fc = open(a.out + "_cmd.csv", "x", newline="")
    fs = open(a.out + "_state.csv", "x", newline="")
    wc, ws = csv.writer(fc), csv.writer(fs)
    J = wire.JOINT_NAMES
    wc.writerow(["host_rx_ns", "cycle", "echo_sim_step", "t_cycle_ns", "loop_overrun_us", "missed_state_total", "flags"]
                + ["cmd_" + n for n in J] + ["sim_step_after"] + ["q_after_" + n for n in J] + ["qd_after_" + n for n in J])
    ws.writerow(["host_tx_ns", "sim_step", "sim_time_ns", "episode_id", "flags", "reason"]
                + ["q_" + n for n in J] + ["qd_" + n for n in J] + ["target_" + n for n in J])
    c = dict(rx_total=0, bad_size=0, bad_magic=0, hello=0, stale=0, applied=0, shutdown=0, states_sent=0, foreign_src=0)
    last_cycle = -1
    peer = None
    first_rx = None
    last_rx = time.monotonic()
    meta = dict(model=MJCF_SCENE, timestep=sim.m.opt.timestep, physics_steps_per_command=sim.nsub,
                episode_steps=demos.EPISODE_STEPS, mujoco=mujoco.__version__, bind="%s:%d" % (a.bind, a.port))
    print("sim_server: %s" % json.dumps(meta), flush=True)

    def send_state(reason):
        st = sim.state()
        b = wire.encode_state(st)
        s.sendto(b, peer)
        c["states_sent"] += 1
        ws.writerow([time.monotonic_ns(), st.sim_step, st.sim_time_ns, st.episode_id, st.flags, reason]
                    + ["%.9g" % x for x in st.q] + ["%.9g" % x for x in st.qd]
                    + ["%.9g" % x for x in struct_f32(st.target)])

    while True:
        now = time.monotonic()
        if first_rx is not None and now - first_rx > a.duration:
            break
        if now - last_rx > a.idle_timeout:
            break
        try:
            data, src = s.recvfrom(2048)
        except socket.timeout:
            continue
        rx_ns = time.monotonic_ns()
        last_rx = time.monotonic()
        if first_rx is None:
            first_rx = last_rx
        c["rx_total"] += 1
        if src[0] != "127.0.0.1":
            c["foreign_src"] += 1
            continue
        try:
            cmd = wire.decode_command(data)
        except wire.WireError:
            if len(data) != wire.CMD_SIZE:
                c["bad_size"] += 1
            else:
                c["bad_magic"] += 1
            continue
        peer = src
        if cmd.flags & wire.CM_SHUTDOWN:  # no action: never applied to the physics
            c["shutdown"] += 1
            break
        if cmd.flags & wire.CM_HELLO:
            c["hello"] += 1
            send_state("hello")
            continue
        if cmd.cycle <= last_cycle:
            c["stale"] += 1
            continue
        last_cycle = cmd.cycle
        sim.apply_and_step(cmd.cmd)
        c["applied"] += 1
        wc.writerow([rx_ns, cmd.cycle, cmd.echo_sim_step, cmd.t_cycle_ns, cmd.loop_overrun_us, cmd.missed_state_total,
                     cmd.flags] + ["%.9g" % x for x in cmd.cmd] + [sim.sim_step] + ["%.9g" % x for x in sim.q()]
                    + ["%.9g" % x for x in sim.qd()])
        send_state("step")
    fc.close()
    fs.close()
    c.update(meta, final_sim_step=sim.sim_step, final_sim_time_s=sim.d.time)
    with open(a.out + "_summary.json", "x") as f:
        json.dump(c, f, indent=2)
    print("sim_server: done %s" % json.dumps(c), flush=True)


def struct_f32(v):
    """Values exactly as transmitted (float32)."""
    import struct
    return struct.unpack("<6f", struct.pack("<6f", *v))


if __name__ == "__main__":
    main()
