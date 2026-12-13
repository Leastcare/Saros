"""U5: limits table == MJCF ctrlrange (C header, Python, compiled .so).  U6: demo targets within limits."""
import ctypes
import os
import struct

import pytest
from hypothesis import given, settings, strategies as st

from conftest import REPO
from saros import demos, limits, wire

LIB = os.path.join(REPO, "qnx", "build", "host", "libsaros_clamp.so")


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


# ---------------- U5 ----------------
def test_u5_mjcf_actuators_and_joints():
    cr = limits.load_mjcf_ctrlrange()
    assert list(cr.keys()) == list(wire.JOINT_NAMES)  # actuator order == joint order == wire order
    assert [v[2] for v in cr.values()] == list(wire.JOINT_NAMES)  # each actuator drives its own joint


def test_u5_header_equals_mjcf_ctrlrange_float32():
    cr = limits.load_mjcf_ctrlrange()
    hlo, hhi = limits.parse_limits_header()
    for j, name in enumerate(wire.JOINT_NAMES):
        lo, hi, _ = cr[name]
        assert f32(hlo[j]) == f32(lo), (name, hlo[j], lo)
        assert f32(hhi[j]) == f32(hi), (name, hhi[j], hi)
    print("U5: saros_limits.h float32 == float32(MJCF ctrlrange) for all 6 joints")


def test_u5_python_table_equals_mjcf_and_header():
    cr = limits.load_mjcf_ctrlrange()
    hlo, hhi = limits.parse_limits_header()
    for j, name in enumerate(wire.JOINT_NAMES):
        assert f32(limits.LO[j]) == f32(cr[name][0]) == f32(hlo[j])
        assert f32(limits.HI[j]) == f32(cr[name][1]) == f32(hhi[j])


def test_u5_compiled_library_limits_equal_header():
    if not os.path.exists(LIB):
        pytest.fail("libsaros_clamp.so not built")

    class Limits(ctypes.Structure):
        _fields_ = [("lo", ctypes.c_float * 6), ("hi", ctypes.c_float * 6)]

    L = ctypes.CDLL(LIB)
    L.saros_so101_limits.restype = ctypes.POINTER(Limits)
    p = L.saros_so101_limits().contents
    hlo, hhi = limits.parse_limits_header()
    assert list(p.lo) == [f32(x) for x in hlo]
    assert list(p.hi) == [f32(x) for x in hhi]


# ---------------- U6 ----------------
def _within(v, lo, hi):
    return all(lo[j] <= v[j] <= hi[j] for j in range(6))


def test_u6_all_steps_within_limits_exhaustive():
    flo = [f32(x) for x in limits.LO]
    fhi = [f32(x) for x in limits.HI]
    n = demos.EPISODE_STEPS + 500
    for s in range(n):
        t = demos.target_at(s)
        assert len(t) == 6
        assert _within(t, limits.LO, limits.HI), (s, t)
        assert _within([f32(x) for x in t], flo, fhi), (s, t)  # also after float32 conversion (wire)
    print("U6: %d steps (episode %d steps = %.2f s + 500 past the end) all within limits"
          % (n, demos.EPISODE_STEPS, demos.EPISODE_STEPS * demos.STEP_S))


def test_u6_waypoints_within_margin_band():
    for w in demos.WAYPOINTS:
        for j in range(6):
            lo, hi = demos.margin_band(j)
            assert lo <= w[j] <= hi, (j, w[j], lo, hi)


@settings(max_examples=200)
@given(st.integers(min_value=0, max_value=10**9))
def test_u6_random_steps_within_limits(step):
    assert _within(demos.target_at(step), limits.LO, limits.HI)


def test_u6_hold_windows():
    hw = demos.hold_windows()
    assert len(hw) == len(demos.WAYPOINTS)
    for first, last, w in hw:
        assert (last - first + 1) * demos.STEP_S >= 0.5 - 1e-9
        for s in range(first, last + 1):
            assert demos.target_at(s) == w
    # continuity: no jump between consecutive steps larger than the maximum min-jerk step
    for s in range(1, demos.EPISODE_STEPS):
        a, b = demos.target_at(s - 1), demos.target_at(s)
        assert max(abs(a[j] - b[j]) for j in range(6)) < 0.05, s
