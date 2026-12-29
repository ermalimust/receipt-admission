"""Replay the recorded next-wave AP inputs and recompute conditional charge thresholds."""
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

import numpy as np

HERE = Path(__file__).resolve().parent
MODES = "SP"
PEERS = "EFG"
BLOCKS = range(1, 21)
SEED, DRAWS = 470021, 50000


def require(test, msg):
    if not test:
        raise ValueError(msg)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def validate_inputs():
    for name, h in {
        "blocks.csv": "1f22b435be26d5f2af25fdc261e7ab77b0744d0a967a108444127f6aba4cc188",
        "next_frames.json": "c51beebebf846be17762a42bc97e6d03469772554f4260b0c22e436d43dccef1",
        "receptions.csv": "9f3e87a47e82706e936334f13624a26702ea25ab1b698ec27cf3812a97d1724b",
    }.items():
        data = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
        require(sha256(data).hexdigest() == h, "Input changed: " + name)


def unpack(frame, mode, slot, root):
    """Check both on-air application headers before using the logged body."""
    ordinal = slot // 2
    require(slot % 2 == 0 or mode == "P", "Unscheduled copy")
    n = 184 if ordinal == 1 else 48
    plan = {"S": 0x30000025, "P": 0x30000026}[mode]
    require(len(frame) == n + 16 and frame[:4] == bytes([n + 15, 255, 255, 255]),
            "Application length or type")
    require(frame[4:16] == b"EPT1" + struct.pack(">BBHHH", 1, ordinal, n, 0, n),
            "Fragment envelope")
    require(frame[16:32] == b"EPF1" + struct.pack(">IBBBBHH", plan, 1, ordinal, 2, 0, n - 48, 0),
            "Frame header")
    require(frame[32:64] == root, "Provisioned root mismatch")
    return frame[64:]


def verify(observed, owner, root):
    """Verify a recorded AP proof from its precomputed leaf commitment."""
    pieces = []
    for base in (2, owner["private_position"]):
        hit = next((s for s in (base, base + 1) if s in observed), None)
        if hit is None:
            return False
        pieces.append(observed[hit])
    raw = b"".join(pieces)
    helpers = {int.from_bytes(raw[j:j+2], "big"): raw[j+2:j+34]
               for j in range(0, len(raw), 34)}
    require(len(raw) == 136 and len(helpers) == 4, "Expected four distinct helpers")
    node = 8 + owner["leaf"]
    value = bytes.fromhex(owner["leaf_hash"])
    require(len(value) == 32, "Malformed leaf commitment")
    while node > 1:
        parity = helpers[0x8000 | (node // 2)]
        sibling = bytes(a ^ b for a, b in zip(value, parity))
        ordered = sibling + value if node & 1 else value + sibling
        value = sha256(ordered).digest()
        node //= 2
    require(value == root, "AP verification failed")
    return True


def replay():
    doc = json.loads((HERE / "next_frames.json").read_bytes())
    root = bytes.fromhex(doc["next_root"])
    require(doc["leaves"] == 8 and set(doc["owners"]) == set(PEERS), "Fixture")
    totals, counts, peers = {}, {}, {}
    dependence = []
    for m in MODES:
        totals[m] = dict(next_offers=0, actual=0, remaining=0, actual_with_original=0,
                         remaining_with_original=0, remaining_when_already_absent=0)
        counts[m] = 0
    for r in read_csv(HERE / "receptions.csv"):
        b, m, d = int(r["block"]), r["mode"], r["peer"]
        key = (b, m, d)
        require(key not in peers, "Duplicate peer record")
        old, new = int(r["old_verified"]), int(r["next_verified"])
        require(old in (0, 1) and new in (0, 1), "Invalid verdict")
        peers[key] = (old, new)
        packets = {}
        for slot in range(6):
            ref = r["slot" + str(slot)]
            if ref:
                require(ref == m + str(slot // 2), "Packet key or physical slot")
                raw = bytes.fromhex(doc["frames"][ref])
                packets[slot] = unpack(raw, m, slot, root)
        counts[m] += len(packets)
        owner = doc["owners"][d]
        before = verify(packets, owner, root)
        require(before == new, "Mismatch with next-wave verdict")
        after = verify({s: p for s, p in packets.items() if s != 2}, owner, root)
        require(not after or (before and 3 in packets), "Invalid retained path")
        if m == "P" and before and not after:
            dependence.append((b, d))
        t = totals[m]
        t["next_offers"] += 1
        t["actual"] += int(before)
        t["remaining"] += int(after)
        t["actual_with_original"] += int(before and 2 in packets)
        t["remaining_with_original"] += int(after and 2 in packets)
        t["remaining_when_already_absent"] += int(after and 2 not in packets)
    require(set(peers) == {(b,m,d) for b in BLOCKS for m in MODES for d in PEERS}, "Missing peers")
    require(counts == {"S":117, "P":232}, "Unexpected position counts")
    require(sorted(dependence) == [(6, d) for d in PEERS], "Loss of replayability by block")
    print("Checked 349 received packet records. All 120 original verdicts reproduced.")
    for m, t in totals.items():
        print(m, "before", t["actual"], "/ 60, after", t["remaining"], "/ 60, retained among",
              "original-bearing successes", t["remaining_with_original"], "/", t["actual_with_original"],
              "already missing original", t["remaining_when_already_absent"])
    return totals, peers


def episodes(peers):
    rows = {}
    for r in read_csv(HERE / "blocks.csv"):
        b, m = int(r["block"]), r["mode"]
        require((b,m) not in rows, "Duplicate episode")
        require(int(r["C_old"]) == int(r["C_next"]) == 1, "Metered verdict mismatch")
        n = 2 + sum(sum(peers[b,m,d]) for d in PEERS)
        require(n == int(r["all_verified"]), "All-board count mismatch")
        rows[b,m] = dict(count=n, order=int(r["order_in_block"]),
                         **{k:float(r[k+"_uC"]) for k in ("raw","phase","neighbor","both","low","high")})
    require(set(rows) == {(b,m) for b in BLOCKS for m in MODES}, "Episode coverage")
    return rows


def optional_crosscheck(rows, peers):
    """When included, use the independent charge and phase tables in the same release."""
    rounds = HERE.parent / "ap_schedules" / "rounds.csv"
    phase = HERE.parent / "periodic_check" / "episodes.csv"
    if rounds.is_file():
        seen = set()
        for r in read_csv(rounds):
            b, m = int(r["block"]), r["mode"]
            if m not in ("S","P"):
                continue
            x = rows[b,m]
            require(x["order"] == int(r["position"]) and x["count"] == int(r["group_verified"])
                    and int(r["C_verified"]) == 2, "Disagreement with rounds.csv")
            for d in PEERS:
                require(peers[b,m,d] == tuple(int(r[d+"_"+k] == "verified") for k in ("old","next")),
                        "Disagreement with peer counts")
            for k, col in (("raw","raw"), ("neighbor","neighbor"), ("low","zero"), ("high","one_A")):
                require(abs(x[k] - float(r[col+"_uC"])) < 1e-7, "Charge table mismatch")
            seen.add((b,m))
        require(seen == set(rows), "Incomplete rounds.csv")
        print("Cross-checked ap_schedules.")
    if phase.is_file():
        seen = set()
        for r in read_csv(phase):
            b, m = int(r["block"]), r["mode"]
            if m not in ("S","P") or float(r["fit_s"]) != 2:
                continue
            x = rows[b,m]
            require(abs(x["phase"] - float(r["adjusted_uC"])) < 1e-7 and
                    abs(x["both"] - (x["neighbor"] + x["phase"] - x["raw"])) < 1e-7,
                    "Phase table mismatch")
            seen.add((b,m))
        require(seen == set(rows), "Incomplete episodes.csv")
        print("Cross-checked periodic_check.")


def thresholds(rows):
    # A single set of 20-block resamples preserves dependence across counts and charge.
    ix = np.random.Generator(np.random.PCG64(SEED)).integers(0,20,size=(DRAWS,20),dtype=np.int64)
    weights = np.zeros((DRAWS + 1,20),dtype=np.int64)
    weights[0] = 1
    np.add.at(weights,(np.arange(1,DRAWS+1)[:,None],ix),1)

    def totals(name):
        data = np.asarray([[rows[b,m][name] for m in MODES] for b in BLOCKS],dtype=float)
        return np.einsum("db,bm->dm", weights, data).T

    def stat(values):
        return dict(point=float(values[0]), ci95=np.quantile(values[1:], [.025,.975]).tolist())

    s, p = totals("count")
    require((s[0],p[0]) == (151,154), "Two-wave completion counts")
    print("Observed four-receiver totals S and P", int(s[0]), int(p[0]), "of 160 each")
    out = dict(observed_counts=[int(s[0]),int(p[0])], paired_net_count=stat(p-s),
               paired_net_pp=stat(100*(p-s)/160))
    for k in ("raw","phase","neighbor","both"):
        a, b = totals(k)
        ratio = b/a
        fixed = s[0] * (ratio - 1)
        joint = 100*(ratio*s/p - 1)
        out[k] = dict(charge_C_uC=[float(a[0]),float(b[0])],
                      increment_per_episode_uC=stat((b-a)/20),
                      relative_charge_pct=stat(100*(ratio-1)),
                      break_even_at_fixed_151=stat(fixed),
                      min_extra_for_strict_gain=max(0, math.floor(fixed[0])+1),
                      fixed_count_scenarios_pct={str(d):100*(ratio[0]*s[0]/(s[0]+d)-1) for d in range(5)},
                      equal_draw_percent_per_success=stat(joint))
        print(k, "fixed-151 threshold", stat(fixed), "joint change (%)", stat(joint))
    s0,p0 = totals("low")
    s1,p1 = totals("high")
    out["flag_extremes_fixed_151"] = [s[0]*(p0[0]/s1[0]-1),s[0]*(p1[0]/s0[0]-1)]
    return out


def compare(actual, expected, key="results"):
    if isinstance(expected, dict):
        require(set(actual) == set(expected), key)
        for k in expected:
            compare(actual[k], expected[k], key+"/"+k)
    else:
        require(np.allclose(actual, expected, atol=1e-8, rtol=0), key)


if __name__ == "__main__":
    validate_inputs()
    replay_totals, recorded = replay()
    episode_rows = episodes(recorded)
    optional_crosscheck(episode_rows, recorded)
    result = {**replay_totals, **thresholds(episode_rows)}
    target = json.loads((HERE / "expected.json").read_bytes())
    target.pop("scope")
    compare(result, target)
    from leave_one_out import check as check_omissions
    check_omissions()
    print("All checks passed.")
