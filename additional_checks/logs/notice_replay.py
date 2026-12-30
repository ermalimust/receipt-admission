"""Repack the old context and protect the change notice in the Section S17 simulator."""
import argparse
import csv
import hashlib
import json
import math
import statistics
import struct
import sys
import tempfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHIVE = "b86a8c87030c83353cadc68ab5e3233dc2c40cc2e10471e3c53a2e236c700eea"
CELLS = (1, 37, 39, 41)
SEEDS = range(202611140000, 202611140300)
MODELS = ("iid", "burst", "shared")
P = .15
METRICS = ("old_completed", "new_completed", "all_promises_success",
           "notice_received", "ack_attempted", "ack_confirmed",
           "total_application_bytes", "abstract_carrier_bytes")
POLICIES = {
    "original": (False, "original"),
    "private": (False, "repeat_short"),
    "shift": (True, "original"),
    "shared": (True, "shared_only"),
    "both": (True, "repeat_short"),
}


def repack(plan, model, wire):
    """Move 18 old context bytes to both private frames, keeping all other fields."""
    inner = plan["inner_frames"].copy()
    fixture = plan["fixture"].copy()
    pdus = fixture["pdus"] = [row.copy() for row in fixture["pdus"]]
    frames = [bytes.fromhex(inner[f"0/{i}"]) for i in range(3)]
    assert len(frames[1]) == 251 and frames[0][16:22] == frames[2][16:22]
    assert all(len(bytes.fromhex(value)) <= 251 for value in inner.values())
    prefix, n = struct.unpack_from("!HH", frames[1], 18)
    assert prefix == 0 and n > 18 and frames[1][16:18] == b"\0\0"
    tail = frames[0][22:22 + 135 - n]
    context = frames[1][22:22 + n] + tail
    assert len(context) == 135
    cut = n - 18
    for i, raw in enumerate(frames):
        off, size = (0, n) if i == 1 else (n, 135 - n)
        assert raw[16:22] == struct.pack("!HHH", 0, off, size)
        assert raw[22:22 + size] == context[off:off + size]
        start, part = (0, context[:cut]) if i == 1 else (cut, context[cut:])
        body = struct.pack("!HHH", 0, start, len(part)) + part + raw[22 + size:]
        new = bytes([15 + len(body)]) + raw[1:16] + body
        assert len(new) == (233 if i == 1 else len(raw) + 18)
        assert len(new) <= 233
        if wire:
            wave, original = wire.parse(raw)
            assert wave == 0 and wire.parse(new) == (0, [(0, start, part)] + original[1:])
        inner[f"0/{i}"] = new.hex()
        fragment = model.FRAGMENT.pack(b"PRF1", 0, i, 0, 1, len(new)) + new
        assert len(fragment) + 4 <= 249
        for slot in (2 * i, 2 * i + 1):
            pdu, = [v for v in pdus if v["epoch"] == 0 and v["subevent"] == slot]
            data = bytes([3 + len(fragment), 255, 255, 255]) + fragment
            pdu["adv_data_hex"] = data.hex() if slot % 2 == 0 else ""
    shared = bytes.fromhex(inner["0/1"])
    assert shared.endswith(bytes.fromhex(plan["primary"]["control_hex"]))
    for ordinal in (0, 2):
        private = bytes.fromhex(inner[f"0/{ordinal}"])
        assert shared[22:22 + cut] + private[22:22 + 135 - cut] == context
    return dict(cell=plan["cell"], policy=plan["policy"], fixture=fixture,
                inner_frames=inner, primary={k: plan["primary"][k] for k in
                                             ("requested", "changed", "control_hex")})


def enable_shared_copy(model):
    """Use only the old shared repetition. Leave both private spare slots empty."""
    standard = model.transport_pdus

    def schedule(plan, policy):
        if policy != "shared_only":
            return standard(plan, policy)
        packets = standard(plan, "repeat_short")
        for row in packets:
            if row["epoch"] == 0 and row["subevent"] in (1, 5):
                assert row["ad"] and not row["adv_data_hex"]
                row["ad"] = b""
        return packets

    model.transport_pdus = schedule


def budget(model, plan, repetition):
    schedule = model.transport_pdus(plan, repetition)
    assert len(schedule) == 14
    data = {(r["epoch"], r["subevent"]): r["ad"] for r in schedule}
    assert len(data) == 14 and max(map(len, data.values())) <= 249
    if repetition == "shared_only":
        assert data[0, 2] == data[0, 3] and len(data[0, 2]) == 249
        assert not data[0, 1] and not data[0, 5]
    # Section S17 counts inner data and notices, uploads and actual ACKs as
    # application bytes. The carrier ledger also charges triggers and headers.
    down = sum(len(v) - 16 for (_, slot), v in data.items() if v and slot != 6)
    carrier = sum(len(v) + 11 for v in data.values())
    upload = sum(len(bytes.fromhex(u["raw_hex"])) for u in plan["fixture"]["uploads"])
    return dict(down=down, upload=upload, carrier=carrier,
                old_slots=[s for s in range(6) if data[0, s]],
                old_lengths=[len(bytes.fromhex(plan["inner_frames"][f"0/{i}"])) for i in range(3)])


def outcomes(plan, ch, name, cost):
    """Independent fragment check, valid only for these plans at nominal timing."""
    shifted, repeat = POLICIES[name]
    initial = plan["fixture"]["initial"]
    changed = set(plan["primary"]["changed"])

    @lru_cache(None)
    def received(d, epoch, slot):
        return not ch.lost(d, epoch, slot)

    def notice(d):
        first = received(d, 0, 2)
        if not shifted:
            return first and received(d, 0, 3)
        return first or (repeat != "original" and received(d, 0, 3))

    def private(d):
        pos = 4 * initial[d]
        return received(d, 0, pos) or (repeat == "repeat_short" and received(d, 0, pos + 1))

    old = sum(notice(d) and private(d) for d in range(8))
    new = 0
    for d in plan["fixture"]["selected"]:
        pos = 4 * plan["primary"]["requested"][d]
        if d not in changed or notice(d):
            new += all(received(d, 1, s) for s in (2, 3, pos, pos + 1))
    installed = {d for d in changed if notice(d)}
    replies = [d for d in installed if received(d, 0, 6)]
    confirmed = sum(not ch.lost(d, 0, 6, "ack") for d in replies)
    app = cost["upload"] + cost["down"] + 46 * len(replies)
    carrier = cost["carrier"] + (11 + 16 + 46) * len(replies)
    return (old, new, int((old, new) == (8, 14)), len(installed),
            len(replies), confirmed, app, carrier)


def summarize(records):
    # Paired uncertainty uses 300 seeds, each averaged over all four workloads.
    totals = {name: dict(zip(METRICS, map(sum, zip(*rows.values())))) for name, rows in records.items()}
    contrasts = {}
    for option, base in (("shared", "private"), ("shared", "shift"), ("both", "private")):
        changes = {}
        for j, metric in enumerate(METRICS):
            delta = [statistics.mean(records[option][s, c][j] - records[base][s, c][j]
                                     for c in CELLS) for s in SEEDS]
            avg = statistics.mean(delta)
            half = 1.96 * statistics.stdev(delta) / math.sqrt(len(SEEDS))
            changes[metric] = [round(v, 6) for v in (avg, avg - half, avg + half)]
        contrasts[f"{option}_minus_{base}"] = changes
    return dict(totals=totals, paired_per_episode_mean_lo_hi=contrasts)


def run(base, native):
    sys.path.insert(0, str(base))
    import model
    assert Path(model.__file__).resolve() == (base / "model.py").resolve()
    enable_shared_copy(model)
    verifier = model.NativeVerifier() if native else None
    with (base / "baseline.csv").open(encoding="utf8") as f:
        reference = {(r["loss_model"], int(r["cell"]), int(r["seed"]), r["repetition"]):
                     tuple(int(r[k]) for k in (*METRICS[:3], "total_application_bytes"))
                     for r in csv.DictReader(f) if float(r["p"]) == P}
    assert len(reference) == 7200
    plans, cost, meta = {}, {}, {}
    for c in CELLS:
        q = model.load_witness(c, "migrate")
        plans[c] = (q, repack(q, model, verifier.wire if native else None))
        assert len(q["fixture"]["selected"]) == 14
        cost[c] = {k: budget(model, plans[c][flag], rep) for k, (flag, rep) in POLICIES.items()}
        extra = {k: v["down"] - cost[c]["original"]["down"] for k, v in cost[c].items()}
        assert extra["shared"] == 251 and extra["shift"] == 18
        assert extra["both"] - extra["private"] == 287
        assert 69 <= extra["private"] - extra["shared"] <= 79
        meta[c] = {"changed": len(q["primary"]["changed"]), "budgets": cost[c]}
    result = dict(p=P, seeds=[SEEDS.start, SEEDS.stop - 1], per_channel=1200,
                  old_receipts=9600, next_receipts=16800,
                  changes=300 * sum(x["changed"] for x in meta.values()),
                  plans=meta, results={})
    for channel in MODELS:
        records = defaultdict(dict)
        for seed in SEEDS:
            ch = model.Channel(seed, channel, P)
            for c in CELLS:
                for k, (shift, rep) in POLICIES.items():
                    plan = plans[c][shift]
                    row = outcomes(plan, ch, k, cost[c][k])
                    if native:
                        m = model.simulate(plan, seed, channel, P, "nominal", rep, verifier)["metrics"]
                        assert tuple(m[x] for x in METRICS) == row, (c, seed, channel, k, m, row)
                    if not shift:
                        assert row[:3] + (row[-2],) == reference.pop((channel, c, seed, rep))
                    records[k][seed, c] = row
        result["results"][channel] = summarize(records)
        print(channel, "1,200 realizations per policy checked", flush=True)
    assert not reference
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Local public receipt-admission repository")
    parser.add_argument("--native", action="store_true", help="Run all 18,000 native packet simulations")
    parser.add_argument("--deps", type=Path, help="Optional Python dependencies for the native verifier")
    parser.add_argument("--out", type=Path, help="Write new JSON results instead of checking the supplied JSON")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O")
    if args.deps:
        sys.path.insert(0, str(args.deps.resolve()))
    source = args.repo / "archives/09/design_alternatives_R27.zip"
    if hashlib.sha256(source.read_bytes()).hexdigest() != ARCHIVE:
        parser.error("Use archive 9 from the published revision")
    with tempfile.TemporaryDirectory() as tmp, ZipFile(source) as z:
        for name in z.namelist():
            if name.startswith("analysis/replay/") and name.endswith((".py", ".json", "baseline.csv")):
                z.extract(name, tmp)
        result = run(Path(tmp) / "analysis/replay", args.native)
    output = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as out:
            out.write(output)
    else:
        assert output == (HERE / "notice_replay.json").read_text(encoding="utf8")
        print("Matched notice_replay.json")


if __name__ == "__main__":
    main()
