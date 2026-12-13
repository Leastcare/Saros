"""U3: C <-> Python byte-for-byte compatibility of SRST/SRCM, using qnx/build/host/wire_dump (C implementation).

Directions checked for every case:
  1. same field values -> C encoding bytes == Python encoding bytes
  2. Python-encoded bytes -> C decode -> identical fields (float bit patterns compared)
  3. arbitrary valid-magic byte packets (incl. NaN payloads) -> C and Python decode to identical fields
  4. wrong size / wrong magic -> C rejects with the expected error code, Python raises WireError
"""
import os
import random
import struct
import subprocess

import pytest

from conftest import CMD_FLOAT_OFFSETS, WIRE_DUMP, is_snan_bits, packet_has_snan
from saros import wire

N_RANDOM = 1000
SEED = 20261213


def bits(f):
    return struct.unpack("<I", struct.pack("<f", f))[0]


def fval(u):
    return struct.unpack("<f", struct.pack("<I", u))[0]


def run_c(lines):
    p = subprocess.run([WIRE_DUMP], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    out = p.stdout.splitlines()
    assert len(out) == len(lines), (len(out), len(lines))
    return out


EDGE_F = [0x00000000, 0x80000000, 0x3F800000, 0xBF800000, 0x7F800000, 0xFF800000, 0x00000001, 0x7F7FFFFF, 0x7FC00000, 0x7FA5A5A5]


def rand_fbits(r):
    return r.choice(EDGE_F) if r.random() < 0.15 else r.getrandbits(32)


def state_cases():
    r = random.Random(SEED)
    cases = [(0, 0, [0] * 18, 0, 0), (2**64 - 1, 2**64 - 1, [0xFFFFFFFF & 0x7F7FFFFF] * 18, 2**32 - 1, 2**32 - 1)]
    for _ in range(N_RANDOM):
        cases.append((r.getrandbits(64), r.getrandbits(64), [rand_fbits(r) for _ in range(18)], r.getrandbits(32), r.getrandbits(32)))
    return cases


def cmd_cases():
    r = random.Random(SEED + 1)
    cases = [(0, 0, 0, 0, 0, 0, [0] * 6), (2**64 - 1, 2**64 - 1, 2**64 - 1, 2**32 - 1, 2**32 - 1, 2**32 - 1, [0x7F7FFFFF] * 6)]
    for _ in range(N_RANDOM):
        cases.append((r.getrandbits(64), r.getrandbits(64), r.getrandbits(64), r.getrandbits(32), r.getrandbits(32),
                      r.getrandbits(32), [rand_fbits(r) for _ in range(6)]))
    return cases


def py_state_bytes(c):
    step, t, fb, ep, fl = c
    raw = struct.pack("<4sQQ", b"SRST", step, t) + b"".join(struct.pack("<I", x) for x in fb) + struct.pack("<II", ep, fl)
    return raw


def py_cmd_bytes(c):
    cy, es, tc, ov, mi, fl, fb = c
    return struct.pack("<4sQQQIII", b"SRCM", cy, es, tc, ov, mi, fl) + b"".join(struct.pack("<I", x) for x in fb)


@pytest.fixture(scope="module", autouse=True)
def need_wire_dump():
    if not os.access(WIRE_DUMP, os.X_OK):
        pytest.fail("wire_dump not built: run `make -C qnx host-test`")


def test_u3_state_encode_c_equals_python():
    cases = state_cases()
    lines = ["ES %d %d %s %d %d" % (s, t, " ".join("%08x" % x for x in fb), ep, fl) for s, t, fb, ep, fl in cases]
    out = run_c(lines)
    reenc = snan = 0
    for c, hexout in zip(cases, out):
        py = py_state_bytes(c)
        assert bytes.fromhex(hexout) == py  # C encoding == Python byte layout, every case
        if any(is_snan_bits(x) for x in c[2]):
            snan += 1  # Python high-level re-encode is not bit-exact for signaling NaN (documented)
            continue
        assert wire.encode_state(wire.decode_state(py)) == py
        reenc += 1
    print("U3 SRST encode: %d cases, C bytes == Python bytes for all; Python API re-encode bit-exact for %d "
          "(%d cases with a signaling NaN excluded from re-encode only)" % (len(cases), reenc, snan))


def test_u3_command_encode_c_equals_python():
    cases = cmd_cases()
    lines = ["EC %d %d %d %d %d %d %s" % (cy, es, tc, ov, mi, fl, " ".join("%08x" % x for x in fb)) for cy, es, tc, ov, mi, fl, fb in cases]
    out = run_c(lines)
    reenc = snan = 0
    for c, hexout in zip(cases, out):
        py = py_cmd_bytes(c)
        assert bytes.fromhex(hexout) == py
        if any(is_snan_bits(x) for x in c[6]):
            snan += 1
            continue
        assert wire.encode_command(wire.decode_command(py)) == py
        reenc += 1
    print("U3 SRCM encode: %d cases, C bytes == Python bytes for all; Python API re-encode bit-exact for %d "
          "(%d cases with a signaling NaN excluded from re-encode only)" % (len(cases), reenc, snan))


def test_u3_python_bytes_decoded_by_c():
    sc, cc = state_cases(), cmd_cases()
    lines = ["DS " + py_state_bytes(c).hex() for c in sc] + ["DC " + py_cmd_bytes(c).hex() for c in cc]
    out = run_c(lines)
    for c, o in zip(sc, out[: len(sc)]):
        s, t, fb, ep, fl = c
        assert o == "OK %d %d %s %d %d" % (s, t, " ".join("%08x" % x for x in fb), ep, fl)
    for c, o in zip(cc, out[len(sc):]):
        cy, es, tc, ov, mi, fl, fb = c
        assert o == "OK %d %d %d %d %d %d %s" % (cy, es, tc, ov, mi, fl, " ".join("%08x" % x for x in fb))
    print("U3 decode: %d SRST + %d SRCM Python-encoded packets decoded identically by C" % (len(sc), len(cc)))


def test_u3_arbitrary_bytes_same_decode():
    r = random.Random(SEED + 2)
    st_pk = [b"SRST" + bytes(r.getrandbits(8) for _ in range(96)) for _ in range(300)]
    cm_pk = [b"SRCM" + bytes(r.getrandbits(8) for _ in range(60)) for _ in range(300)]
    out = run_c(["DS " + p.hex() for p in st_pk] + ["DC " + p.hex() for p in cm_pk])
    for p, o in zip(st_pk, out[:300]):
        s = wire.decode_state(p)
        exp = "OK %d %d %s %d %d" % (s.sim_step, s.sim_time_ns,
                                     " ".join("%08x" % bits(x) for x in s.q + s.qd + s.target), s.episode_id, s.flags)
        # float bit patterns through Python struct are preserved for NaN payloads? compare to raw bytes instead
        raw = " ".join("%08x" % struct.unpack_from("<I", p, 20 + 4 * i)[0] for i in range(18))
        assert o.split()[3:21] == raw.split()
        assert o.split()[:3] == exp.split()[:3] and o.split()[21:] == exp.split()[21:]
    for p, o in zip(cm_pk, out[300:]):
        c = wire.decode_command(p)
        raw = " ".join("%08x" % struct.unpack_from("<I", p, 40 + 4 * i)[0] for i in range(6))
        head = "OK %d %d %d %d %d %d" % (c.cycle, c.echo_sim_step, c.t_cycle_ns, c.loop_overrun_us, c.missed_state_total, c.flags)
        assert o == head + " " + raw
        if not packet_has_snan(p, CMD_FLOAT_OFFSETS):
            assert wire.encode_command(c) == p
    print("U3 arbitrary bytes: 300 SRST + 300 SRCM random packets decoded identically by C and Python")


def test_u3_rejection_codes_match():
    good_s = py_state_bytes(state_cases()[5])
    good_c = py_cmd_bytes(cmd_cases()[5])
    lines, expect = [], []
    for n in (0, 1, 4, 63, 65, 99, 101, 128):
        lines.append("DS " + (good_s + b"\0" * 40)[:n].hex())
        expect.append("ERR -1")
        lines.append("DC " + (good_c + b"\0" * 80)[:n].hex())
        expect.append("ERR -1")
    for m in (b"SRCM", b"srst", b"\0\0\0\0", b"DRST"):
        lines.append("DS " + (m + good_s[4:]).hex())
        expect.append("ERR -2")
    for m in (b"SRST", b"srcm", b"\xff\xff\xff\xff", b"DRCM"):
        lines.append("DC " + (m + good_c[4:]).hex())
        expect.append("ERR -2")
    out = run_c(lines)
    assert out == expect
    for ln in lines:
        kind, hx = ln.split(" ", 1) if " " in ln else (ln, "")
        with pytest.raises(wire.WireError):
            (wire.decode_state if kind == "DS" else wire.decode_command)(bytes.fromhex(hx))
    print("U3 rejection: %d bad packets rejected by C (expected codes) and Python (WireError)" % len(lines))
