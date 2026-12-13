import os
import sys

HOST_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(HOST_DIR)
sys.path.insert(0, HOST_DIR)

WIRE_DUMP = os.path.join(REPO, "qnx", "build", "host", "wire_dump")
__all__ = ["REPO", "WIRE_DUMP"]

STATE_FLOAT_OFFSETS = tuple(range(20, 92, 4))  # q, qd, target
CMD_FLOAT_OFFSETS = tuple(range(40, 64, 4))  # cmd


def is_snan_bits(u):
    """IEEE 754 float32 signaling NaN: exponent all ones, mantissa non-zero, quiet bit (bit 22) clear."""
    return (u & 0x7F800000) == 0x7F800000 and (u & 0x007FFFFF) != 0 and (u & 0x00400000) == 0


def packet_has_snan(b, offsets):
    return any(is_snan_bits(int.from_bytes(b[o:o + 4], "little")) for o in offsets)
