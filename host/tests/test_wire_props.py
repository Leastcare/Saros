"""U1 (codec round trip, Hypothesis) and U2 (wrong magic / size rejected, Python side)."""
import struct

import pytest
from hypothesis import assume, given, settings, strategies as st

from conftest import CMD_FLOAT_OFFSETS, STATE_FLOAT_OFFSETS, is_snan_bits, packet_has_snan
from saros import wire

U64 = st.integers(min_value=0, max_value=2**64 - 1)
U32 = st.integers(min_value=0, max_value=2**32 - 1)
F32 = st.floats(width=32, allow_nan=False)  # exactly representable float32 values, incl. +-inf, -0.0, denormals
VEC = st.tuples(*([F32] * wire.NJ))

states = st.builds(wire.State, U64, U64, VEC, VEC, VEC, U32, U32)
commands = st.builds(wire.Command, U64, U64, U64, U32, U32, U32, VEC)

N = 200  # >= 100 examples per property, as required by the design


def test_sizes_and_formats():
    assert wire.STATE_SIZE == 100 and struct.calcsize("<4sQQ18fII") == 100
    assert wire.CMD_SIZE == 64 and struct.calcsize("<4sQQQIII6f") == 64


def test_offsets():
    s = wire.State(0x0102030405060708, 0x1112131415161718, (1.0,) * 6, (2.0,) * 6, (3.0,) * 6, 0xA1B2C3D4, 5)
    b = wire.encode_state(s)
    o = wire.STATE_OFFSETS
    assert b[o["magic"]:4] == b"SRST"
    assert struct.unpack_from("<Q", b, o["sim_step"])[0] == s.sim_step
    assert struct.unpack_from("<Q", b, o["sim_time_ns"])[0] == s.sim_time_ns
    assert struct.unpack_from("<6f", b, o["q"]) == s.q
    assert struct.unpack_from("<6f", b, o["qd"]) == s.qd
    assert struct.unpack_from("<6f", b, o["target"]) == s.target
    assert struct.unpack_from("<I", b, o["episode_id"])[0] == s.episode_id
    assert struct.unpack_from("<I", b, o["flags"])[0] == s.flags
    c = wire.Command(0x2122232425262728, 0x3132333435363738, 0x4142434445464748, 0x51525354, 0x61626364, 1, (0.5,) * 6)
    b = wire.encode_command(c)
    o = wire.CMD_OFFSETS
    assert b[:4] == b"SRCM"
    assert struct.unpack_from("<Q", b, o["cycle"])[0] == c.cycle
    assert struct.unpack_from("<Q", b, o["echo_sim_step"])[0] == c.echo_sim_step
    assert struct.unpack_from("<Q", b, o["t_cycle_ns"])[0] == c.t_cycle_ns
    assert struct.unpack_from("<I", b, o["loop_overrun_us"])[0] == c.loop_overrun_us
    assert struct.unpack_from("<I", b, o["missed_state_total"])[0] == c.missed_state_total
    assert struct.unpack_from("<I", b, o["flags"])[0] == c.flags
    assert struct.unpack_from("<6f", b, o["cmd"]) == c.cmd


# U1: Property 2 (codec round trip): decode(encode(x)) == x
@settings(max_examples=N)
@given(states)
def test_u1_state_roundtrip(s):
    b = wire.encode_state(s)
    assert len(b) == 100
    assert wire.decode_state(b) == s


@settings(max_examples=N)
@given(commands)
def test_u1_command_roundtrip(c):
    b = wire.encode_command(c)
    assert len(b) == 64
    assert wire.decode_command(b) == c


# U1 (bytes direction, incl. quiet-NaN payloads): encode(decode(b)) == b for any valid-magic packet
# without a signaling NaN (see the documented limitation in saros/wire.py and the snan tests below)
@settings(max_examples=N)
@given(st.binary(min_size=96, max_size=96))
def test_u1_state_bytes_roundtrip(body):
    b = b"SRST" + body
    assume(not packet_has_snan(b, STATE_FLOAT_OFFSETS))
    assert wire.encode_state(wire.decode_state(b)) == b


@settings(max_examples=N)
@given(st.binary(min_size=60, max_size=60))
def test_u1_command_bytes_roundtrip(body):
    b = b"SRCM" + body
    assume(not packet_has_snan(b, CMD_FLOAT_OFFSETS))
    assert wire.encode_command(wire.decode_command(b)) == b


# signaling NaN constructed directly (sign, exponent 0xFF, mantissa 1..0x3FFFFF so the quiet bit 22 is clear)
SNAN = st.builds(lambda s, m: (s << 31) | 0x7F800000 | m, st.integers(0, 1), st.integers(1, 0x003FFFFF))


def test_snan_strategy_is_signaling():
    for u in (0x7F800001, 0x7FBFFFFF, 0xFF800001, 0xFFBFFFFF):
        assert is_snan_bits(u)
    assert not is_snan_bits(0x7FC00000) and not is_snan_bits(0x7F800000)  # quiet NaN, +inf


# Pins the documented limitation: Python re-encode of a signaling NaN sets exactly the quiet bit, nothing else
@settings(max_examples=N)
@given(SNAN, st.integers(min_value=0, max_value=len(STATE_FLOAT_OFFSETS) - 1))
def test_u1_snan_state_python_sets_only_quiet_bit(u, slot):
    b = bytearray(wire.encode_state(wire.State(7, 8, (0.0,) * 6, (0.0,) * 6, (0.0,) * 6, 9, 10)))
    o = STATE_FLOAT_OFFSETS[slot]
    b[o:o + 4] = u.to_bytes(4, "little")
    r = wire.encode_state(wire.decode_state(bytes(b)))
    diff = [i for i in range(100) if r[i] != b[i]]
    assert int.from_bytes(r[o:o + 4], "little") == u | 0x00400000
    assert all(o <= i < o + 4 for i in diff)


@settings(max_examples=N)
@given(SNAN, st.integers(min_value=0, max_value=len(CMD_FLOAT_OFFSETS) - 1))
def test_u1_snan_command_python_sets_only_quiet_bit(u, slot):
    b = bytearray(wire.encode_command(wire.Command(1, 2, 3, 4, 5, 6, (0.0,) * 6)))
    o = CMD_FLOAT_OFFSETS[slot]
    b[o:o + 4] = u.to_bytes(4, "little")
    r = wire.encode_command(wire.decode_command(bytes(b)))
    diff = [i for i in range(64) if r[i] != b[i]]
    assert int.from_bytes(r[o:o + 4], "little") == u | 0x00400000
    assert all(o <= i < o + 4 for i in diff)


# U2: Property 2 (magic check) + requirement 1.9: wrong magic or size is rejected
@settings(max_examples=N)
@given(st.binary(min_size=4, max_size=4).filter(lambda m: m != b"SRST"), st.binary(min_size=96, max_size=96))
def test_u2_state_bad_magic(magic, body):
    with pytest.raises(wire.WireError):
        wire.decode_state(magic + body)


@settings(max_examples=N)
@given(st.binary(min_size=4, max_size=4).filter(lambda m: m != b"SRCM"), st.binary(min_size=60, max_size=60))
def test_u2_command_bad_magic(magic, body):
    with pytest.raises(wire.WireError):
        wire.decode_command(magic + body)


@settings(max_examples=N)
@given(st.binary(max_size=300).filter(lambda b: len(b) != 100))
def test_u2_state_bad_size(b):
    with pytest.raises(wire.WireError):
        wire.decode_state(b"SRST" + b[4:] if len(b) >= 4 else b)


@settings(max_examples=N)
@given(st.binary(max_size=300).filter(lambda b: len(b) != 64))
def test_u2_command_bad_size(b):
    with pytest.raises(wire.WireError):
        wire.decode_command(b"SRCM" + b[4:] if len(b) >= 4 else b)


def test_u2_swapped_magic():
    s = wire.encode_state(wire.State(1, 2, (0.0,) * 6, (0.0,) * 6, (0.0,) * 6, 3, 4))
    with pytest.raises(wire.WireError):
        wire.decode_state(b"SRCM" + s[4:])
    c = wire.encode_command(wire.Command(1, 2, 3, 4, 5, 6, (0.0,) * 6))
    with pytest.raises(wire.WireError):
        wire.decode_command(b"SRST" + c[4:])
