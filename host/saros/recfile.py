"""SAROS v0.3: reader (and test writer) for saros-rec output files (Phase 2 format, unchanged).

Format (qnx/common/saros_ring.h, little-endian, no padding):
  header  64 B  "SRRF", version 1, rec_size 168, capacity, rec_prio, poll_ms, start_ns, 32 reserved
  records 168 B each (saros_rec_t), per-record CRC-32 over bytes [0, 164)
  trailer 128 B "SRRT", version 1, 14 u64 counters, producer_done u32, file CRC-32 u32 over all preceding bytes
Dependencies: Python standard library + numpy only (usable from both the SAROS venv and the LeRobot venv).
"""
import struct
import zlib

import numpy as np

HDR = struct.Struct("<4sIIIIIQ32s")
REC_SIZE = 168
TRL = struct.Struct("<4sI14QII")
REC_MAGIC = 0x43455253
TRL_FIELDS = ["records_written", "bad_records", "seq_gaps", "order_errors", "attempts", "dropped_full", "notify_ok",
              "notify_fail", "pair_errors", "final_actions", "pulses_notify", "pulses_timer", "max_batch", "write_errors"]
NJ = 6
# numpy view of one record (field names follow saros_rec_t)
REC_DTYPE = np.dtype([
    ("magic", "<u4"), ("version", "<u4"), ("seq", "<u8"), ("cycle", "<u8"), ("echo_sim_step", "<u8"),
    ("t_cycle_ns", "<u8"), ("obs_sim_time_ns", "<u8"), ("obs_q", "<f4", (NJ,)), ("obs_qd", "<f4", (NJ,)),
    ("obs_target", "<f4", (NJ,)), ("obs_episode_id", "<u4"), ("obs_flags", "<u4"), ("action", "<f4", (NJ,)),
    ("loop_overrun_us", "<u4"), ("missed_state_total", "<u4"), ("filter_rc", "<u4"), ("crc32", "<u4")])
assert REC_DTYPE.itemsize == REC_SIZE and HDR.size == 64 and TRL.size == 128


class RecFile:
    """Parsed recording. `errors` lists file-level problems (structure/trailer/CRC); empty means structurally valid."""

    def __init__(self, path):
        self.path = path
        data = open(path, "rb").read()
        self.nbytes = len(data)
        self.errors = []
        self.header = {}
        self.trailer = {}
        self.file_crc_ok = False
        self.records = np.zeros(0, dtype=REC_DTYPE)
        self.rec_crc_ok = np.zeros(0, dtype=bool)
        if len(data) < HDR.size + TRL.size:
            self.errors.append("file too short (%d bytes)" % len(data))
            return
        h = HDR.unpack_from(data, 0)
        self.header = dict(magic=h[0].decode("latin-1"), version=h[1], rec_size=h[2], capacity=h[3], rec_prio=h[4],
                           poll_ms=h[5], start_ns=h[6])
        t = TRL.unpack_from(data, len(data) - TRL.size)
        self.trailer = dict(zip(["magic", "version"] + TRL_FIELDS + ["producer_done", "file_crc32"], t))
        self.trailer["magic"] = self.trailer["magic"].decode("latin-1")
        if self.header["magic"] != "SRRF" or self.header["version"] != 1 or self.header["rec_size"] != REC_SIZE:
            self.errors.append("bad header %s" % self.header)
        if self.trailer["magic"] != "SRRT" or self.trailer["version"] != 1:
            self.errors.append("bad or missing trailer (magic %r)" % self.trailer["magic"])
        body = len(data) - HDR.size - TRL.size
        if body % REC_SIZE:
            self.errors.append("record area %d bytes is not a whole number of %d-byte records" % (body, REC_SIZE))
        self.file_crc_ok = zlib.crc32(data[:-4]) == self.trailer["file_crc32"]
        if not self.file_crc_ok:
            self.errors.append("file CRC-32 mismatch")
        n = body // REC_SIZE
        raw = data[HDR.size:HDR.size + n * REC_SIZE]
        self.records = np.frombuffer(raw, dtype=REC_DTYPE).copy()
        self.rec_crc_ok = np.array([zlib.crc32(raw[i * REC_SIZE:i * REC_SIZE + 164]) == int(self.records["crc32"][i])
                                    for i in range(n)], dtype=bool)
        if self.trailer.get("records_written") != n:
            self.errors.append("trailer records_written %s != %d records in file" % (self.trailer.get("records_written"), n))
        if self.trailer.get("producer_done") != 1:
            self.errors.append("recording incomplete: producer_done != 1")
        if self.trailer.get("write_errors", 0) or self.trailer.get("bad_records", 0) or self.trailer.get("order_errors", 0):
            self.errors.append("recorder reported write/bad/order errors")


def write_recfile(path, records, header=None, trailer=None, corrupt_file_crc=False):
    """Test helper: write a recording from a REC_DTYPE array. Record CRCs are NOT recomputed (callers decide)."""
    hdr = dict(capacity=1024, rec_prio=20, poll_ms=20, start_ns=0)
    hdr.update(header or {})
    n = len(records)
    trl = {k: 0 for k in TRL_FIELDS}
    trl.update(records_written=n, attempts=n, final_actions=n, notify_ok=n)
    trl.update(trailer or {})
    body = HDR.pack(b"SRRF", 1, REC_SIZE, hdr["capacity"], hdr["rec_prio"], hdr["poll_ms"], hdr["start_ns"], b"\0" * 32)
    body += records.tobytes()
    body += TRL.pack(b"SRRT", 1, *[trl[k] for k in TRL_FIELDS], trl.get("producer_done", 1), 0)[:-4]
    crc = zlib.crc32(body) ^ (1 if corrupt_file_crc else 0)
    with open(path, "xb") as f:
        f.write(body + struct.pack("<I", crc))


def fix_record_crcs(records):
    """Test helper: recompute every record's CRC-32 in place."""
    raw = records.tobytes()
    for i in range(len(records)):
        records["crc32"][i] = zlib.crc32(raw[i * REC_SIZE:i * REC_SIZE + 164])
    return records
