"""U4: command filter + clamp properties (Hypothesis, >= 100 examples each), testing the C code via ctypes.

Approved rules: reject the whole six-joint target if any value is NaN/+Inf/-Inf; hold the last valid command;
increment a rejection counter; initialise hold from a validated initial state; never output non-finite.
"""
import ctypes
import math
import os
import struct

import pytest
from hypothesis import given, settings, strategies as st

from conftest import REPO

LIB = os.path.join(REPO, "qnx", "build", "host", "libsaros_clamp.so")
N = 200
OK, REJECTED, E_NONFINITE, E_UNINIT = 0, 1, -10, -11

F6 = ctypes.c_float * 6


class Limits(ctypes.Structure):
    _fields_ = [("lo", F6), ("hi", F6)]


class Filter(ctypes.Structure):
    _fields_ = [("hold", F6), ("rejected_total", ctypes.c_uint32), ("initialised", ctypes.c_uint32)]


@pytest.fixture(scope="module")
def lib():
    if not os.path.exists(LIB):
        pytest.fail("libsaros_clamp.so not built: run `make -C qnx host-test`")
    L = ctypes.CDLL(LIB)
    L.saros_filter_sizeof.restype = ctypes.c_size_t
    L.saros_limits_sizeof.restype = ctypes.c_size_t
    L.saros_so101_limits.restype = ctypes.POINTER(Limits)
    L.saros_filter_init.restype = ctypes.c_int
    L.saros_filter_apply.restype = ctypes.c_int
    L.saros_vec_finite.restype = ctypes.c_int
    return L


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits6(v):
    return tuple(struct.unpack("<I", struct.pack("<f", x))[0] for x in v)


def lims(lib):
    p = lib.saros_so101_limits().contents
    return list(p.lo), list(p.hi), p


FIN = st.floats(width=32, allow_nan=False, allow_infinity=False)
FIN6 = st.lists(FIN, min_size=6, max_size=6)
NONFIN = st.sampled_from([math.nan, math.inf, -math.inf])


@st.composite
def bad6(draw):
    """Six values with at least one non-finite, in a random position (sometimes several)."""
    v = draw(FIN6)
    k = draw(st.integers(1, 6))
    idx = draw(st.lists(st.integers(0, 5), min_size=k, max_size=k, unique=True))
    for i in idx:
        v[i] = draw(NONFIN)
    return v


def clamp(lib, v):
    lo, hi, p = lims(lib)
    out = F6()
    lib.saros_clamp(F6(*v), out, ctypes.byref(p))
    return list(out)


def test_layout(lib):
    assert lib.saros_filter_sizeof() == ctypes.sizeof(Filter) == 32
    assert lib.saros_limits_sizeof() == ctypes.sizeof(Limits) == 48


@settings(max_examples=N)
@given(FIN6)
def test_u4_clamp_within_limits(lib, v):
    lo, hi, _ = lims(lib)
    out = clamp(lib, v)
    assert all(lo[j] <= out[j] <= hi[j] for j in range(6))


@settings(max_examples=N)
@given(FIN6)
def test_u4_clamp_idempotent(lib, v):
    once = clamp(lib, v)
    assert bits6(clamp(lib, once)) == bits6(once)


@settings(max_examples=N)
@given(st.data())
def test_u4_clamp_identity_inside(lib, data):
    lo, hi, _ = lims(lib)
    v = [data.draw(st.floats(lo[j], hi[j], width=32)) for j in range(6)]
    assert bits6(clamp(lib, v)) == bits6(v)


def init_filter(lib, q0):
    _, _, p = lims(lib)
    f = Filter()
    rc = lib.saros_filter_init(ctypes.byref(f), F6(*q0), ctypes.byref(p))
    return f, rc


@settings(max_examples=N)
@given(FIN6, bad6())
def test_u4_nonfinite_rejected_whole_vector_and_hold(lib, q0, bad):
    _, _, p = lims(lib)
    f, rc = init_filter(lib, q0)
    assert rc == OK and f.initialised == 1
    hold_before = bits6(f.hold)
    assert hold_before == bits6(clamp(lib, q0))  # hold initialised from the validated, clamped state
    out = F6(*([7.0] * 6))
    r = lib.saros_filter_apply(ctypes.byref(f), F6(*bad), ctypes.byref(p), out)
    assert r == REJECTED
    assert bits6(out) == hold_before  # last valid command held, all six joints
    assert bits6(f.hold) == hold_before
    assert f.rejected_total == 1
    assert all(math.isfinite(x) for x in out)


@settings(max_examples=N)
@given(bad6())
def test_u4_init_rejects_nonfinite_state(lib, q0):
    _, _, p = lims(lib)
    f = Filter()
    assert lib.saros_filter_init(ctypes.byref(f), F6(*q0), ctypes.byref(p)) == E_NONFINITE
    assert f.initialised == 0
    out = F6(*([7.0] * 6))
    assert lib.saros_filter_apply(ctypes.byref(f), F6(*([0.0] * 6)), ctypes.byref(p), out) == E_UNINIT
    assert list(out) == [7.0] * 6  # no command produced before a valid init


@settings(max_examples=N)
@given(FIN6, st.lists(st.one_of(FIN6, bad6()), min_size=1, max_size=60))
def test_u4_sequence_never_nonfinite_and_counter_exact(lib, q0, seq):
    lo, hi, p = lims(lib)
    f, rc = init_filter(lib, q0)
    assert rc == OK
    expect_hold = bits6(clamp(lib, q0))
    rejected = 0
    for t in seq:
        out = F6()
        r = lib.saros_filter_apply(ctypes.byref(f), F6(*t), ctypes.byref(p), out)
        if all(math.isfinite(x) for x in t):
            assert r == OK
            expect_hold = bits6(clamp(lib, t))
        else:
            assert r == REJECTED
            rejected += 1
        assert bits6(out) == expect_hold
        assert all(math.isfinite(x) and lo[j] <= x <= hi[j] for j, x in enumerate(out))
    assert f.rejected_total == rejected
