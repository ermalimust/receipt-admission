"""Secondary checks for Sections S23-F/G and S24-E, from released records.

Python 3.12, standard library. This does not change the planned outcomes.
Run from any directory with python -B paired_service.py.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

from results41 import intervals

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODES = ("O", "OM", "AP", "PR")


def rows(events, name):
    return [r for r in events["rows"] if r[0] == name]


def episodes(path):
    for line in (ROOT / path).read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        if item["run"]["stage"] == "formal":
            yield item


def classify(item, plan, on_air):
    """Identify each scheduled owner, completed receipt and intended private fragment."""
    run = item["run"]
    old, new = (set(indices) for indices in plan["selected"])
    wave = [set(), set()]
    board = {}
    observed = Counter()
    dependent = Counter()
    events = item["events"]
    packets = {(r[2], r[3]): r[5] for r in rows(events["gateway"], "TX_QUEUED")}
    assert len(packets) == 14
    for j in range(4):
        device = events[str(j)]
        owners = set(plan["assigned"][(j + run["rotation"]) % 4])
        assert owners.isdisjoint(board)
        board.update(dict.fromkeys(owners, j))
        labels = {(plan["initial"][a], plan["requested"][a]) for a in owners}
        (before, after), = labels
        delivered = set()
        for r in rows(device, "RX_WIRE"):
            key, = [k for k, payload in packets.items() if k[1] == r[3] and payload == r[5]]
            delivered.add(key)
        seen = set()
        for _, _, w, a, status, _ in rows(device, "VERIFY_END"):
            assert a in owners & (new if w else old) and (w, a) not in seen
            seen.add((w, a))
            if status == 0:
                wave[w].add(a)
        if before != after:
            observed["scheduled"] += 1
            if rows(device, "NOTICE_RX_VALID"):
                observed["valid_notice"] += 1
                private = {(1, 4 * after), (1, 4 * after + 1)}
                required = private | {(1, 2), (1, 3)}
                observed["any_private"] += bool(private & delivered)
                observed["both_private"] += private <= delivered
                observed["all_data"] += required <= delivered
                observed["tail_only"] += private & delivered == {(1, 4 * after + 1)}
        if on_air and run["mode"] == "PR":
            missing_first = [kind for kind, pos in (("private", 4 * before), ("shared", 2))
                             if (0, pos) not in delivered and (0, pos + 1) in delivered]
            if missing_first and wave[0] & owners:
                assert len(missing_first) == 1
                dependent[missing_first[0]] += len(wave[0] & owners)
                dependent["receiver_episodes"] += 1
    assert old == set(range(8)) and new <= set(board)
    lengths = [len(packets[w, h]) // 2 for w in (0, 1) for h in range(7)]
    assert lengths[7:13] == [249, 17, 249, 34, 249, 17]
    return wave, board, observed, dependent, lengths


def analyze_id41():
    witness = json.loads((HERE / "witness.json").read_text(encoding="utf-8"))
    chosen = {k: set(v["selected"][1]) for k, v in witness.items()}
    common = chosen["OM"] & chosen["AP"]
    extra = chosen["AP"] - chosen["OM"]
    assert common == chosen["OM"] and len(common) == 12 and len(extra) == 2
    assert chosen["AP"] == chosen["PR"] and not chosen["O"] & chosen["AP"]
    assert all([len(x) // 2 for x in v["frames"][1]] == [234, 251, 234]
               for v in witness.values())
    assert witness["AP"]["frames"][1] == witness["PR"]["frames"][1]
    assert witness["AP"]["assigned"] == witness["PR"]["assigned"]
    changes = Counter()
    copies = Counter()
    runs = {}
    for item in episodes("onair/episodes.jsonl"):
        n, k = item["run"]["block"], item["run"]["mode"]
        assert (n, k) not in runs
        wave, radio, status, used, _ = classify(item, witness[k], True)
        changes.update(status)
        copies.update(used)
        runs[n, k] = wave, radio
    assert len(runs) == 64
    old_ok = Counter()
    new_with_all_old = Counter()
    new_total = Counter()
    both_total = Counter()
    same = Counter()
    equal_radio = Counter()
    diffs = defaultdict(list)
    for n in range(1, 17):
        this = {}
        for k in MODES:
            (old, new), _ = runs[n, k]
            all_old = len(old) == 8
            old_ok[k] += all_old
            new_total[k] += len(new)
            both_total[k] += len(old) + len(new)
            # Post hoc summary. Keep all 16 blocks and count zero for this
            # outcome when any old obligation is missing. Verdicts never change.
            this[k] = len(new) if all_old else 0
            new_with_all_old[k] += this[k]
        (a0, a), ar = runs[n, "AP"]
        (_, m), mr = runs[n, "OM"]
        (p0, p), _ = runs[n, "PR"]
        colocated = {i for i in common if ar[i] == mr[i]}
        assert len(colocated) == 11
        same["AP"] += len(a & common)
        same["OM"] += len(m & common)
        same["extra_AP"] += len(a & extra)
        equal_radio["AP"] += len(a & colocated)
        equal_radio["OM"] += len(m & colocated)
        diffs["AP_minus_OM_common"].append(len(a & common) - len(m & common))
        diffs["PR_minus_AP_combined"].append(len(p0) + len(p) - len(a0) - len(a))
        diffs["PR_minus_AP_new_with_all_old"].append(this["PR"] - this["AP"])
    assert new_total["AP"] - new_total["OM"] == same["extra_AP"] + same["AP"] - same["OM"]
    return dict(movers=changes, second_copy_dependence=copies, common_and_extra=same,
                same_radio_common=equal_radio, all_old_episodes=old_ok, verified_new=new_total,
                verified_both=both_total, new_with_all_old=new_with_all_old,
                paired_mean_and_95_percent_interval=intervals(diffs))


def analyze_id1():
    plans = json.loads((ROOT / "radio/witness.json").read_text(encoding="utf-8"))
    changes, totals = Counter(), Counter()
    filler = {}
    for series in ("radio/episodes.jsonl", "id1/diagnostic.jsonl"):
        for item in episodes(series):
            k = item["run"]["mode"]
            plan = plans[k]
            (old, new), _, status, _, lengths = classify(item, plan, False)
            changes.update(status)
            totals[k] += len(old) + len(new)
            positions = [lengths[7 * w + h] for w, labels in enumerate((plan["initial"], plan["requested"]))
                         for g in labels for h in (4 * g, 4 * g + 1, 2, 3, 6)]
            assert len(positions) == 160
            assert filler.setdefault(k, positions) == positions
    # Sixteen modeled listeners, individual replies. Charge five bytes at
    # each filler position as a sensitivity check on the packet model only.
    projected = {}
    for k, sizes in filler.items():
        ack = len(plans[k]["changed"]) * 3 * 4.8 * .004 * (46 + 12)
        packet = 3 * 5.2 * .004 * (sum(sizes) + 12 * len(sizes)) + ack
        baseline = packet - sizes.count(5) * 3 * 5.2 * .004 * 5
        projected[k] = dict(filler_count=sizes.count(5), base_uJ_per_success=baseline*32/totals[k],
                            with_filler_uJ_per_success=packet*32/totals[k])
    for name in ("base_uJ_per_success", "with_filler_uJ_per_success"):
        projected["AP_reduction_vs_O_percent_" + name] = 100 * (1 - projected["AP"][name] / projected["O"][name])
    return dict(movers=changes, packet_time_model=projected)


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    result = {"ID41": analyze_id41(), "ID1": analyze_id1()}
    expected = json.loads((HERE / "paired_service.json").read_text(encoding="utf-8"))
    assert result == expected, json.dumps(result, indent=2)
    print("Matched the S23-F/G mover, recipient and old-obligation checks and S24-E sensitivity.")


if __name__ == "__main__":
    main()
