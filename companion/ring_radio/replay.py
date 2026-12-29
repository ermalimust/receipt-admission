"""Read-only replay of the de-identified PAwR data and paired analysis."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from struct import pack, unpack_from

import numpy as np

from recount import MODES, check, overview, read, recount, table

FIX = read("fixture45.json")
ANCHOR = FIX["anchor"]
ROOT = bytes.fromhex(ANCHOR["root_hex"])
HEADER = bytes.fromhex(ANCHOR["header_hex"])
PROFILE = bytes.fromhex("00200700000080" + ANCHOR["ots_tail_hex"])
WINDOWS = {0:(0,135), 2:(109,26), 4:(0,109)}


def h(b):
    return sha256(b).digest()


def xor(a, b):
    return bytes(x ^ y for x,y in zip(a,b,strict=True))


def tree():
    """Regenerate the 32 deterministic test records and expected AP values."""
    nodes = {}
    for i in range(32):
        index = pack(">II", 32, i)
        record = b"REC1" + index + b"owned sensor pilot record"
        nonce = h(b"test-nonce"+index)[:16]
        nodes[32+i] = h(h(record)+nonce)
    for node in range(31, 0, -1):
        nodes[node] = h(nodes[2*node]+nodes[2*node+1])
    check(nodes[1] == ROOT, "test root")
    return nodes


TREE = tree()


def replay(leaf, helpers, profile):
    """Use the assigned leaf and received helpers to reconstruct its path."""
    node = 32+leaf
    value = TREE[node]
    while node > 1:
        sibling = xor(helpers[node//2],value)
        value = h(sibling+value if node % 2 else value+sibling)
        node //= 2
    check(value == ROOT, "AP root")
    check(profile == PROFILE and len(profile) == 135, "context")
    tail = profile[7:]
    check(tail[:2] == b"\xf1\x3c" and tail[62:64] == b"\xf0\x33" and
          tail[115:] == bytes.fromhex("0808000588960d73d719010102") and
          ANCHOR["height"] == 2, "fixed OpenTimestamps profile")
    check(h(h(tail[2:62]+value+tail[64:115])) == HEADER[36:68], "header binding")
    check(len(HEADER) == 80 and h(h(HEADER))[::-1].hex() == ANCHOR["block_hash"],
          "cached checkpoint")


def fragment(frame, slot, tid):
    """Parse one recorded data packet, including its typed helper list."""
    start, n = WINDOWS[slot]
    spec = FIX["frames"][slot//2]
    size = {0:209, 2:202, 4:217}[slot]
    check(len(frame) == size+16 and spec["bytes"] == size, "packet length")
    check(frame[0] == len(frame)-1 and frame[1:8] == bytes.fromhex("ffffff52343541"),
          "transport prefix")
    check(unpack_from(">IBBHHHH",frame,8) == (int(tid,16),slot//2,2,size,0,start,n),
          "trial, method or fragment descriptor")
    check((spec["pre"],spec["suf"]) == ((0,n) if start else (n,0)), "context span")
    content = frame[22:22+n]
    check(content == PROFILE[start:start+n], "context bytes")
    helpers = {}
    check(len(frame) == 22+n+34*len(spec["items"]), "helper list length")
    for i, code in enumerate(spec["items"]):
        v = -code
        key, data = unpack_from(">H32s",frame,22+n+34*i)
        check(key == 0x8000+v and data == xor(TREE[2*v],TREE[2*v+1]), "helper content")
        helpers[v] = data
    return dict(enumerate(content,start)), helpers


def merge(dest, incoming):
    check(all(k not in dest or dest[k] == v for k,v in incoming.items()), "overlap")
    dest.update(incoming)


def collect(episodes, owners):
    meta = {e["id"]:e for e in episodes}
    tx, rx = defaultdict(dict), defaultdict(list)
    previous = {}
    for x in table("packets"):
        tid, board, slot = x["id"], x["board"], int(x["slot"])
        check(tid in meta and x["timer_hz"] == "32768", "packet metadata")
        seq, ticks = int(x["seq"]), int(x["ticks"])
        last_seq, last_tick = previous.get((tid,board),(-1,-1))
        check(seq > last_seq and ticks >= last_tick, "local packet order")
        previous[tid,board] = seq, ticks
        payload = bytes.fromhex(x["wire_hex"])
        if board == "D":
            check(x["event"] == "TX_QUEUED" and slot == len(tx[tid]), tid+" queue")
            if slot in WINDOWS:
                fragment(payload,slot,tid)
            elif slot == 6:
                check(payload == bytes.fromhex("0cffffff434d4b31"+tid+"01"), "marker")
            else:
                check(payload == bytes([4,255,255,255,slot]), "filler")
            tx[tid][slot] = payload
        else:
            check(board in "CEFG" and x["event"] == "RX_WIRE" and x["accepted"] == "1"
                  and slot in WINDOWS, "receiver log")
            rx[tid,board].append(x)
    for e in episodes:
        queued = tx[e["id"]]
        check(len(queued) == 7 and sum(map(len, queued.values())) == int(e["queued_bytes"]) == 704,
              "queued bytes")
    for a,b in zip(episodes[::2],episodes[1::2],strict=True):
        for slot in WINDOWS:
            check(tx[a["id"]][slot][16:] == tx[b["id"]][slot][16:], "paired bodies")
    missing = []
    for r in owners:
        tid, board, leaf = r["id"], r["board"], int(r["leaf"])
        rows = rx[tid,board]
        received = [int(x["slot"]) for x in rows]
        check(received == json.loads(r["received"]) and r["rejected"] == "0"
              and r["closure"] == "0", tid+" reception")
        check([int(x["rssi"]) for x in rows] == json.loads(r["rssi"]), tid+" RSSI")
        parts, helpers, sizes = {}, {}, []
        for slot,x in zip(received,rows,strict=True):
            data = bytes.fromhex(x["wire_hex"])
            check(x["counter"] == r["event_counter"] and data == tx[tid][slot],
                  tid+" packet mismatch")
            chunk, items = fragment(data,slot,tid)
            merge(parts,chunk)
            merge(helpers,items)
            sizes.append(len(parts))
        check(sizes == json.loads(r["context_progress"]) and len(parts) == int(r["context_bytes"]),
              tid+" progress")
        if len(received) == 2:
            replay(leaf,helpers,bytes(parts[i] for i in range(135)))
            check(r["verified"] == "1", tid+" replay differs from device")
            if r["mode"] == "G3" and leaf == 11:
                check(sizes == [26,135], tid+" split context")
        else:
            check(r["attempted"] == r["verified"] == "0" and r["verify_code"] == ""
                  and r["anchor_ok"] == "False", tid+" incomplete input")
            missing.append((int(r["index"]),board,leaf,received,len(parts)))
    check(missing == [(25,"C",10,[0],135),(48,"C",11,[4],109)], "incomplete episodes")
    print("Queued packets:",sum(map(len,tx.values())), "received data records:",sum(map(len,rx.values())))
    print("Incomplete (episode, board, leaf, received subevents, context bytes):",missing)
    # Negative control in memory. A packet carrying a different trial ID must fail.
    first = episodes[0]["id"]
    try:
        fragment(tx[first][0],0,episodes[1]["id"])
    except ValueError:
        pass
    else:
        raise ValueError("mismatched trial accepted")


def paired(values):
    """Percentile bootstrap over complete two-episode blocks."""
    d = np.asarray(values,dtype=float)
    rng = np.random.default_rng(450030)
    means = rng.choice(d,(50000,len(d))).mean(axis=1)
    bounds = np.quantile(means,[.025,.975])
    return dict(mean_difference_pp=round(float(d.mean())*100,4),
                g3_better=int((d>0).sum()),equal=int((d==0).sum()),g2_better=int((d<0).sum()),
                paired_bootstrap_95_pp=[round(float(x)*100,4) for x in bounds])


def times(rows, field):
    values = [float(r[field]) for r in rows if r["attempted"]=="1"]
    a,b,c = np.quantile(values,[.25,.5,.75])
    return dict(n=len(values),p25=round(float(a),2),median=round(float(b),2),p75=round(float(c),2))


def counts(rows):
    return [sum(int(r["verified"]) for r in rows),len(rows)]


def metrics(episodes, owners, mode):
    brief = overview(episodes,owners,mode)
    print(mode, json.dumps(brief))
    rows = [r for r in owners if r["mode"]==mode]
    target = [r for r in rows if r["leaf"]=="11"]
    owner11 = dict(attempted=sum(int(r["attempted"]) for r in target),
        complete_context=sum(r["context_bytes"]=="135" for r in target),
        split26_135=sum(json.loads(r["context_progress"])==[26,135] for r in target),
        verified=counts(target),verify_us=times(target,"verify_us"),
        packet_processing_us=times(target,"assembly_us"),
        first_record_to_verify_us=times(target,"service_span_us"))
    result = dict(verifications=counts(rows),full_episodes=brief["all_four"],
        full_episodes_95_pct=brief["all_four_Wilson95_pct"],
        attempted=sum(int(r["attempted"]) for r in rows),
        assembly_complete=sum(r["context_bytes"]=="135" for r in rows),
        verification_us=times(rows,"verify_us"), assembly_us=times(rows,"assembly_us"),
        misses_by_slot={str(s):[sum(s in json.loads(r[key]) for r in rows)
                                 for key in ("missing","slots")] for s in WINDOWS},
        setup_with_errors=sum(int(e["setup_errors"])>0 for e in episodes if e["mode"]==mode),
        owner11=owner11)
    for field in ("leaf","board","cohort"):
        result[field] = {v:counts([r for r in rows if r[field]==v]) for v in {r[field] for r in rows}}
    return result


def main():
    episodes, pairs, owners = recount()
    collect(episodes,owners)
    setup = table("setup")
    check(all(x["board"]=="D" and x["phase"]=="before_registry_barrier" and
              int(x["seq"]) < int(x["barrier_seq"]) for x in setup), "setup phase")
    check(Counter(x["id"] for x in setup) == Counter({e["id"]:int(e["setup_errors"]) for e in episodes}),
          "setup counts")
    result = {m:metrics(episodes,owners,m) for m in MODES}
    result["paired_verifications"] = paired([int(p["difference"])/4 for p in pairs])
    result["paired_full_episodes"] = paired([int(p["G3"]=="4")-int(p["G2"]=="4") for p in pairs])
    result["timer_hz"] = sorted({int(r["tick_hz"]) for r in owners})
    result["technical_exceptions"] = []
    for key,value in result.items():
        check(value == read("summary.json")[key], "summary mismatch in "+key)
        if key.startswith("paired"):
            print(key,json.dumps(value))
    print("All checks passed.")


if __name__ == "__main__":
    main()
