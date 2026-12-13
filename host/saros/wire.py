"""SAROS wire format v1, Python side. Must match qnx/common/saros_wire.h byte for byte.

SRST  state packet,   simulator -> saros-ctrl, 100 bytes: "<4sQQ18fII"
SRCM  command packet, saros-ctrl -> simulator,  64 bytes: "<4sQQQIII6f"
All fields little-endian, no padding. Floats are IEEE 754 float32.

Known limitation (tested, test_u1_snan_*): CPython converts float32 to Python float (double) and back,
which sets the quiet bit of a *signaling* NaN. A Python decode -> re-encode of a packet containing a
signaling NaN therefore changes that one bit; all other values round-trip bit-exactly. The C implementation
preserves every bit. Valid joint values are never NaN; rejecting non-finite values is a controller/clamp
decision (not made here).
Scripted targets originate on the host (SRST.target); saros-ctrl clamps them and returns SRCM.cmd.
"""
import struct
from dataclasses import dataclass
from typing import Tuple

NJ = 6
JOINT_NAMES = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")

STATE_MAGIC = b"SRST"
CMD_MAGIC = b"SRCM"
STATE_FMT = "<4sQQ18fII"
CMD_FMT = "<4sQQQIII6f"
STATE_SIZE = struct.calcsize(STATE_FMT)
CMD_SIZE = struct.calcsize(CMD_FMT)
assert STATE_SIZE == 100, STATE_SIZE
assert CMD_SIZE == 64, CMD_SIZE

# byte offsets (same as the _Static_asserts in saros_wire.h)
STATE_OFFSETS = {"magic": 0, "sim_step": 4, "sim_time_ns": 12, "q": 20, "qd": 44, "target": 68, "episode_id": 92, "flags": 96}
CMD_OFFSETS = {"magic": 0, "cycle": 4, "echo_sim_step": 12, "t_cycle_ns": 20, "loop_overrun_us": 28,
               "missed_state_total": 32, "flags": 36, "cmd": 40}

# flags
ST_EPISODE_START = 0x1
ST_EPISODE_END = 0x2
ST_DEMO_DONE = 0x4
CM_HELLO = 0x1
CM_SHUTDOWN = 0x2

_STATE = struct.Struct(STATE_FMT)
_CMD = struct.Struct(CMD_FMT)


class WireError(ValueError):
    """Raised for a packet with the wrong size or magic."""


@dataclass(frozen=True)
class State:
    sim_step: int
    sim_time_ns: int
    q: Tuple[float, ...]
    qd: Tuple[float, ...]
    target: Tuple[float, ...]
    episode_id: int
    flags: int


@dataclass(frozen=True)
class Command:
    cycle: int
    echo_sim_step: int
    t_cycle_ns: int
    loop_overrun_us: int
    missed_state_total: int
    flags: int
    cmd: Tuple[float, ...]


def _vec(v, name):
    v = tuple(float(x) for x in v)
    if len(v) != NJ:
        raise ValueError("%s must have %d values, got %d" % (name, NJ, len(v)))
    return v


def encode_state(s: State) -> bytes:
    return _STATE.pack(STATE_MAGIC, s.sim_step, s.sim_time_ns, *_vec(s.q, "q"), *_vec(s.qd, "qd"),
                       *_vec(s.target, "target"), s.episode_id, s.flags)


def decode_state(b: bytes) -> State:
    if len(b) != STATE_SIZE:
        raise WireError("SRST size %d != %d" % (len(b), STATE_SIZE))
    f = _STATE.unpack(b)
    if f[0] != STATE_MAGIC:
        raise WireError("SRST bad magic %r" % (f[0],))
    return State(f[1], f[2], tuple(f[3:9]), tuple(f[9:15]), tuple(f[15:21]), f[21], f[22])


def encode_command(c: Command) -> bytes:
    return _CMD.pack(CMD_MAGIC, c.cycle, c.echo_sim_step, c.t_cycle_ns, c.loop_overrun_us,
                     c.missed_state_total, c.flags, *_vec(c.cmd, "cmd"))


def decode_command(b: bytes) -> Command:
    if len(b) != CMD_SIZE:
        raise WireError("SRCM size %d != %d" % (len(b), CMD_SIZE))
    f = _CMD.unpack(b)
    if f[0] != CMD_MAGIC:
        raise WireError("SRCM bad magic %r" % (f[0],))
    return Command(f[1], f[2], f[3], f[4], f[5], f[6], tuple(f[7:13]))
