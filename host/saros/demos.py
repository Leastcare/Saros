"""SAROS scripted demonstration trajectory (host side). Pure functions: no simulator, no network.

Scripted targets originate here, on the host. They are indexed by simulator step (not wall-clock time),
so every run is reproducible. The simulator puts target_at(step) into each SRST packet; saros-ctrl on
QNX filters/clamps it and sends it back as the command.

Trajectory: joint-space waypoints joined by minimum-jerk segments (MOVE_S each), with a hold window
(HOLD_S) at every waypoint. Minimum-jerk interpolation is a convex blend of the two endpoints, so if every
waypoint is inside the limits, every target is (test U6 checks all steps).
Waypoint values are a v0.1 choice for movement verification, not a calibrated task.
"""
from .limits import HI, LO
from .wire import NJ

STEP_S = 0.010  # one simulator step per 10 ms control cycle (100 Hz default)
MOVE_S = 1.5
HOLD_S = 0.8  # >= 0.5 s hold window per waypoint (tracking is checked inside hold windows)
MARGIN = 0.90  # every waypoint within 90 % of each joint's range, around the range centre

#            pan    lift   elbow  w_flex w_roll gripper
WAYPOINTS = (
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # home
    (0.6, -0.5, 0.6, 0.4, 0.0, 1.2),  # reach, gripper open
    (0.6, -0.9, 0.9, 0.7, 0.8, 1.2),  # lift + roll
    (0.6, -0.9, 0.9, 0.7, 0.8, 0.1),  # close gripper
    (-0.8, -0.6, 0.7, 0.3, -0.8, 0.1),  # turn
    (-0.8, -0.2, 0.4, 0.2, -0.8, 1.0),  # place, open
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # home
)

MOVE_STEPS = int(round(MOVE_S / STEP_S))
HOLD_STEPS = int(round(HOLD_S / STEP_S))
SEGMENT_STEPS = MOVE_STEPS + HOLD_STEPS
# step 0..HOLD_STEPS-1: hold at WAYPOINTS[0]; then for each next waypoint: move, then hold
EPISODE_STEPS = HOLD_STEPS + (len(WAYPOINTS) - 1) * SEGMENT_STEPS


def min_jerk(s):
    """Minimum-jerk profile 10s^3 - 15s^4 + 6s^5 for s in [0, 1] (monotone, 0 -> 0, 1 -> 1)."""
    s = 0.0 if s < 0.0 else (1.0 if s > 1.0 else s)
    return s * s * s * (10.0 + s * (-15.0 + 6.0 * s))


def target_at(step):
    """Scripted 6-joint target (rad) for a simulator step within one episode. Steps past the end hold home."""
    if step < 0:
        raise ValueError("step must be >= 0")
    if step < HOLD_STEPS:
        return WAYPOINTS[0]
    k = step - HOLD_STEPS
    seg = k // SEGMENT_STEPS
    if seg >= len(WAYPOINTS) - 1:
        return WAYPOINTS[-1]
    within = k % SEGMENT_STEPS
    a, b = WAYPOINTS[seg], WAYPOINTS[seg + 1]
    if within >= MOVE_STEPS:
        return b
    w = min_jerk((within + 1) / MOVE_STEPS)
    return tuple(a[j] + (b[j] - a[j]) * w for j in range(NJ))


def hold_windows():
    """List of (first_step, last_step, waypoint) where the target is constant at a waypoint."""
    out = [(0, HOLD_STEPS - 1, WAYPOINTS[0])]
    for i in range(1, len(WAYPOINTS)):
        start = HOLD_STEPS + (i - 1) * SEGMENT_STEPS + MOVE_STEPS
        out.append((start, start + HOLD_STEPS - 1, WAYPOINTS[i]))
    return out


def margin_band(j):
    """(lo, hi) of the MARGIN band around the centre of joint j's range."""
    mid, half = 0.5 * (LO[j] + HI[j]), 0.5 * (HI[j] - LO[j])
    return mid - MARGIN * half, mid + MARGIN * half
