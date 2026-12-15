"""SAROS v0.2: verify a saros-rec output file against the simulator's own logs (independent check).

The recorder file is written in the QNX guest by saros-rec from records the controller published; the simulator
logs (sim_cmd.csv / sim_state.csv) are written on the host by sim_server from the packets it received and sent.
The two are produced by different processes on different machines, so agreement between them is independent
evidence of exact action-observation pairing.

Checks (all must pass):
  R1 file structure   header/trailer magic+version, record size 168, whole number of records, file CRC-32
  R2 record integrity every record: magic, version, CRC-32
  R3 loss accounting  seq strictly increasing; sum of seq gaps == dropped_full; written + dropped == attempts;
                      attempts + pair_errors == controller actions_sent; no bad/out-of-order records, no write errors
  R4 completeness     with 0 drops: one record per simulator-applied action, same cycles
  R5 action pairing   per cycle: record echo_sim_step == sim echo_sim_step, action == applied command bit-exactly
                      (float32), t_cycle_ns, loop_overrun_us, missed_state_total equal
  R6 obs pairing      record observation == the state the simulator sent with sim_step == echo_sim_step:
                      target (float32, exact), sim_time_ns, episode_id, flags exact; q/qd within 1 float32 ulp
                      (the simulator logs q/qd as %.9g of float64 values; the packet carries their float32 rounding)
  R7 ordering         cycle strictly increasing, echo_sim_step non-decreasing, t_cycle_ns strictly increasing
  R8 guest summaries  recorder summary integrity=PASS and its counters == file trailer; controller summary
                      rec_pushed / rec_dropped_full / notify_fail == file trailer
Also writes <out>_ctrl.csv + <out>_ctrl_summary.json (controller log derived from the GUEST recorder file) so
verify_run's two-sided P3 check can run against an independent guest-side log.
Usage: python -m saros.verify_rec --rec F --sim PREFIX --ctrl-console LOG --rec-console LOG --out PREFIX
"""
import argparse
import csv
import json
import math
import re
import struct
import zlib

from . import wire

J = wire.JOINT_NAMES
HDR = struct.Struct("<4sIIIIIQ32s")          # 64
REC = struct.Struct("<IIQQQQQ6f6f6fII6fIIII")  # 168
TRL = struct.Struct("<4sI14QII")             # 128
assert HDR.size == 64 and REC.size == 168 and TRL.size == 128
REC_MAGIC = 0x43455253
TRL_FIELDS = ["records_written", "bad_records", "seq_gaps", "order_errors", "attempts", "dropped_full", "notify_ok",
              "notify_fail", "pair_errors", "final_actions", "pulses_notify", "pulses_timer", "max_batch", "write_errors"]


def f32(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def f32_bits(x):
    return struct.unpack("<I", struct.pack("<f", float(x)))[0]


def ulp_diff(a, b):
    """distance in float32 units in the last place (same sign assumed for nonzero; handles +-0)."""
    def key(v):
        u = f32_bits(v)
        return -(u & 0x7FFFFFFF) if u & 0x80000000 else u
    return abs(key(a) - key(b))


def parse_file(path):
    data = open(path, "rb").read()
    out = dict(bytes=len(data), errors=[])
    if len(data) < HDR.size + TRL.size:
        out["errors"].append("file too short")
        return out, [], None
    h = HDR.unpack_from(data, 0)
    hdr = dict(magic=h[0], version=h[1], rec_size=h[2], capacity=h[3], rec_prio=h[4], poll_ms=h[5], start_ns=h[6])
    body = len(data) - HDR.size - TRL.size
    t = TRL.unpack_from(data, len(data) - TRL.size)
    trl = dict(zip(["magic", "version"] + TRL_FIELDS + ["producer_done", "file_crc32"], t))
    crc = zlib.crc32(data[:-4])
    out.update(hdr=hdr, trailer=trl, file_crc_ok=crc == trl["file_crc32"], computed_file_crc=crc,
               whole_records=body % REC.size == 0, n_records=body // REC.size)
    recs = []
    for i in range(body // REC.size):
        off = HDR.size + i * REC.size
        raw = data[off:off + REC.size]
        v = REC.unpack(raw)
        r = dict(magic=v[0], version=v[1], seq=v[2], cycle=v[3], echo=v[4], t_cycle_ns=v[5], sim_time_ns=v[6],
                 q=v[7:13], qd=v[13:19], target=v[19:25], episode_id=v[25], flags=v[26], action=v[27:33],
                 overrun=v[33], missed=v[34], filter_rc=v[35], crc=v[36],
                 crc_ok=zlib.crc32(raw[:164]) == v[36])
        recs.append(r)
    return out, recs, hdr


def parse_kv(path, marker):
    text = open(path, errors="replace").read()
    if marker not in text:
        return None
    block = text[text.rindex(marker):]
    kv = {}
    for k, v in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s;]+)", block):
        kv.setdefault(k, v)
    return kv


def load_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rec", required=True)
    ap.add_argument("--sim", required=True)
    ap.add_argument("--ctrl-console", required=True, help="guest console log containing the saros-ctrl summary")
    ap.add_argument("--rec-console", required=True, help="guest console log containing the saros-rec summary")
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="")
    a = ap.parse_args()

    info, recs, hdr = parse_file(a.rec)
    C = {}
    trl = info.get("trailer", {})
    C["R1_file_structure"] = dict(
        bytes=info["bytes"], n_records=info.get("n_records"), header=str(hdr), trailer_magic=str(trl.get("magic")),
        file_crc_ok=info.get("file_crc_ok"),
        ok=not info["errors"] and hdr["magic"] == b"SRRF" and hdr["version"] == 1 and hdr["rec_size"] == 168
        and trl["magic"] == b"SRRT" and trl["version"] == 1 and info["whole_records"] and info["file_crc_ok"]
        and info["n_records"] == trl["records_written"])
    bad_magic = sum(r["magic"] != REC_MAGIC or r["version"] != 1 for r in recs)
    bad_crc = sum(not r["crc_ok"] for r in recs)
    C["R2_record_integrity"] = dict(records=len(recs), bad_magic_or_version=bad_magic, bad_crc=bad_crc,
                                    ok=bad_magic == 0 and bad_crc == 0 and len(recs) > 0)
    seqs = [r["seq"] for r in recs]
    seq_incr = all(b > x for x, b in zip(seqs, seqs[1:]))
    gaps = (seqs[0] if seqs else 0) + sum(b - x - 1 for x, b in zip(seqs, seqs[1:]))
    gaps += max(0, trl.get("attempts", 0) - (seqs[-1] + 1 if seqs else 0))
    C["R3_loss_accounting"] = dict(
        seq_strictly_increasing=seq_incr, seq_gaps_in_file=gaps, dropped_full=trl.get("dropped_full"),
        attempts=trl.get("attempts"), written=trl.get("records_written"), pair_errors=trl.get("pair_errors"),
        final_actions=trl.get("final_actions"), bad_records=trl.get("bad_records"),
        order_errors=trl.get("order_errors"), write_errors=trl.get("write_errors"),
        notify_ok=trl.get("notify_ok"), notify_fail=trl.get("notify_fail"), producer_done=trl.get("producer_done"),
        ok=seq_incr and gaps == trl["dropped_full"] == trl["seq_gaps"]
        and trl["records_written"] + trl["dropped_full"] == trl["attempts"]
        and trl["attempts"] + trl["pair_errors"] == trl["final_actions"] and trl["bad_records"] == 0
        and trl["order_errors"] == 0 and trl["write_errors"] == 0 and trl["producer_done"] == 1)

    cmds = load_csv(a.sim + "_cmd.csv")
    states = load_csv(a.sim + "_state.csv")
    sim_by_cycle = {int(r["cycle"]): r for r in cmds}
    st_by_step = {}
    st_dup_conflict = 0
    for s in states:
        k = int(s["sim_step"])
        if k in st_by_step:
            prev = st_by_step[k]
            if any(prev[c] != s[c] for c in s if c not in ("host_tx_ns", "reason")):
                st_dup_conflict += 1
        st_by_step[k] = s
    rec_cycles = [r["cycle"] for r in recs]
    C["R4_completeness"] = dict(
        records=len(recs), sim_applied=len(cmds), drops=trl.get("dropped_full"),
        rec_cycles_not_applied_by_sim=sum(c not in sim_by_cycle for c in rec_cycles),
        sim_cycles_not_recorded=sum(c not in set(rec_cycles) for c in sim_by_cycle),
        ok=(trl["dropped_full"] > 0 or (len(recs) == len(cmds) and set(rec_cycles) == set(sim_by_cycle)))
        and all(c in sim_by_cycle for c in rec_cycles))

    a_mis = echo_mis = meta_mis = missing = 0
    o_missing = tgt_mis = q_ulp_bad = meta2_mis = 0
    q_max_ulp = q_exact = q_total = 0
    for r in recs:
        s = sim_by_cycle.get(r["cycle"])
        if s is None:
            missing += 1
        else:
            if int(s["echo_sim_step"]) != r["echo"]:
                echo_mis += 1
            if any(f32_bits(f32(s["cmd_" + n])) != f32_bits(r["action"][j]) for j, n in enumerate(J)):
                a_mis += 1
            if (int(s["t_cycle_ns"]) != r["t_cycle_ns"] or int(s["loop_overrun_us"]) != r["overrun"]
                    or int(s["missed_state_total"]) != r["missed"]):
                meta_mis += 1
        st = st_by_step.get(r["echo"])
        if st is None:
            o_missing += 1
            continue
        if any(f32_bits(f32(st["target_" + n])) != f32_bits(r["target"][j]) for j, n in enumerate(J)):
            tgt_mis += 1
        if (int(st["sim_time_ns"]) != r["sim_time_ns"] or int(st["episode_id"]) != r["episode_id"]
                or int(st["flags"]) != r["flags"]):
            meta2_mis += 1
        for j, n in enumerate(J):
            for key, arr in (("q_", r["q"]), ("qd_", r["qd"])):
                d = ulp_diff(f32(st[key + n]), arr[j])
                q_total += 1
                q_exact += d == 0
                q_max_ulp = max(q_max_ulp, d)
                if d > 1:
                    q_ulp_bad += 1
    C["R5_action_pairing"] = dict(records=len(recs), cycle_not_in_sim=missing, echo_sim_step_mismatch=echo_mis,
                                  action_not_bit_exact=a_mis, cycle_meta_mismatch=meta_mis,
                                  ok=missing == 0 and echo_mis == 0 and a_mis == 0 and meta_mis == 0 and len(recs) > 0)
    C["R6_observation_pairing"] = dict(
        echo_not_a_sent_state=o_missing, target_not_bit_exact=tgt_mis, time_episode_flags_mismatch=meta2_mis,
        q_qd_values=q_total, q_qd_bit_exact=q_exact, q_qd_max_ulp=q_max_ulp, q_qd_over_1ulp=q_ulp_bad,
        sim_state_duplicate_conflicts=st_dup_conflict,
        ok=o_missing == 0 and tgt_mis == 0 and meta2_mis == 0 and q_ulp_bad == 0 and st_dup_conflict == 0)
    cyc_incr = all(b["cycle"] > x["cycle"] for x, b in zip(recs, recs[1:]))
    echo_nd = all(b["echo"] >= x["echo"] for x, b in zip(recs, recs[1:]))
    t_incr = all(b["t_cycle_ns"] > x["t_cycle_ns"] for x, b in zip(recs, recs[1:]))
    C["R7_ordering"] = dict(cycle_strictly_increasing=cyc_incr, echo_non_decreasing=echo_nd,
                            t_cycle_strictly_increasing=t_incr, ok=cyc_incr and echo_nd and t_incr)

    rs = parse_kv(a.rec_console, "saros-rec summary:")
    cs = parse_kv(a.ctrl_console, "saros-ctrl summary:")
    r8 = dict(rec_summary_found=rs is not None, ctrl_summary_found=cs is not None)
    ok8 = rs is not None and cs is not None
    if ok8:
        pairs = [("rec_written", "records_written"), ("rec_dropped_full", "dropped_full"), ("rec_attempts", "attempts"),
                 ("rec_seq_gaps", "seq_gaps"), ("notify_ok", "notify_ok"), ("notify_fail", "notify_fail"),
                 ("rec_pair_errors", "pair_errors"), ("ctrl_final_actions", "final_actions")]
        r8["rec_integrity"] = rs.get("integrity")
        r8["rec_summary_vs_trailer"] = {k: (int(rs.get(k, -1)), trl[t]) for k, t in pairs}
        r8["file_crc32_guest"] = rs.get("file_crc32")
        cpairs = [("rec_pushed", "records_written"), ("rec_dropped_full", "dropped_full"), ("notify_ok", "notify_ok"),
                  ("notify_fail", "notify_fail"), ("rec_pair_errors", "pair_errors"), ("actions_sent", "final_actions")]
        r8["ctrl_summary_vs_trailer"] = {k: (int(cs.get(k, -1)), trl[t]) for k, t in cpairs}
        ok8 = (rs.get("integrity") == "PASS" and all(x == y for x, y in r8["rec_summary_vs_trailer"].values())
               and all(x == y for x, y in r8["ctrl_summary_vs_trailer"].values())
               and rs.get("file_crc32") == "%08x" % trl["file_crc32"])
    r8["ok"] = ok8
    C["R8_guest_summaries"] = r8

    R = dict(label=a.label, checks=C, PASS=all(v["ok"] for v in C.values()))
    # independent guest-side controller log for verify_run (same columns as qnx_run_adapter)
    with open(a.out + "_ctrl.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "t_cycle_ns", "loop_overrun_us", "new_state", "used_sim_step", "missed_state_total",
                    "filter_rc", "sent_flags", "bad_rx", "source"])
        for r in recs:
            w.writerow([r["cycle"], r["t_cycle_ns"], r["overrun"], "", r["echo"], r["missed"], r["filter_rc"], 0, "",
                        "SREC@guest"])
    if cs is not None:
        summ = dict(source="saros-rec file written in the QNX guest (independent of the simulator logs)",
                    timing_note="QEMU TCG emulation, guest CLOCK_MONOTONIC",
                    bad_rx=int(cs["bad_size"]) + int(cs["bad_magic"]) + int(cs["foreign_rx"]),
                    missed_state_total=int(cs["missed_state_total"]), filter_rejected=int(cs["filter_rejected"]),
                    filter_rejected_c=sum(r["filter_rc"] for r in recs))
        with open(a.out + "_ctrl_summary.json", "x") as f:
            json.dump(summ, f, indent=2)
    with open(a.out + "_verify_rec.json", "x") as f:
        json.dump(R, f, indent=2, default=str)
    md = render(R)
    with open(a.out + "_verify_rec.md", "x") as f:
        f.write(md)
    print(md)
    raise SystemExit(0 if R["PASS"] else 1)


def render(R):
    L = ["# SAROS recorder verification: %s" % R["label"], "", "**Overall: %s**" % ("PASS" if R["PASS"] else "FAIL"), "",
         "| Check | Result | Details |", "|---|---|---|"]
    for k, v in R["checks"].items():
        d = ", ".join("%s=%s" % (kk, vv) for kk, vv in v.items() if kk != "ok")
        L.append("| %s | %s | %s |" % (k, "PASS" if v["ok"] else "FAIL", d))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
