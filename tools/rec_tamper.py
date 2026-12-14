#!/usr/bin/env python3
"""SAROS v0.2 negative controls: write a TAMPERED COPY of a saros-rec file (the input is never modified).
Kinds (each must make verify_rec FAIL on the named check):
  bitflip      flip one bit in record 10's obs_q, CRCs left stale            -> R2 (record CRC), R1 (file CRC)
  swap_action  swap the actions of records 100 and 101, CRCs recomputed     -> R5 (action pairing)
  obs_shift    copy record 199's observation into record 200, CRCs fixed    -> R6 (observation pairing)
  drop_record  delete record 50, trailer records_written and CRCs fixed     -> R3 (gaps != dropped), R4
Usage: rec_tamper.py KIND IN OUT
"""
import struct
import sys
import zlib

HDR, REC, TRL = 64, 168, 128


def recs_of(data):
    n = (len(data) - HDR - TRL) // REC
    return [bytearray(data[HDR + i * REC:HDR + (i + 1) * REC]) for i in range(n)]


def fix_rec_crc(r):
    struct.pack_into("<I", r, 164, zlib.crc32(bytes(r[:164])))


def assemble(data, recs, written=None):
    trl = bytearray(data[-TRL:])
    if written is not None:
        struct.pack_into("<Q", trl, 8, written)
    body = bytes(data[:HDR]) + b"".join(bytes(r) for r in recs) + bytes(trl[:-4])
    return body + struct.pack("<I", zlib.crc32(body))


def main():
    kind, src, dst = sys.argv[1:4]
    data = open(src, "rb").read()
    recs = recs_of(data)
    if kind == "bitflip":
        out = bytearray(data)
        out[HDR + 10 * REC + 60] ^= 0x01
        out = bytes(out)
    elif kind == "swap_action":
        a, b = recs[100][128:152], recs[101][128:152]
        if a == b:
            raise SystemExit("records 100/101 have equal actions; pick others")
        recs[100][128:152], recs[101][128:152] = b, a
        fix_rec_crc(recs[100])
        fix_rec_crc(recs[101])
        out = assemble(data, recs)
    elif kind == "obs_shift":
        recs[200][40:128] = recs[199][40:128]  # sim_time, q, qd, target, episode, flags
        fix_rec_crc(recs[200])
        out = assemble(data, recs)
    elif kind == "drop_record":
        del recs[50]
        out = assemble(data, recs, written=len(recs))
    else:
        raise SystemExit("unknown kind " + kind)
    with open(dst, "xb") as f:
        f.write(out)
    print("tamper %s: %s -> %s (%d bytes)" % (kind, src, dst, len(out)))


if __name__ == "__main__":
    main()
