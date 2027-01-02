"""Recount the ID 41 shared losses and repeated-frame outcomes from public tables.

Run with Python 3.10+ and assertions enabled. Pass the repository root or the
extracted additional_checks directory. When installed, no argument is needed.
No private logs, network, writes or third-party packages are required.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

BOARDS = "CEFG"
SERIES = {217: "boundary217", 235: "onair", 236: "boundary236"}


def table(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fisher(a, n, b, m):
    """Two-sided fixed-margin p, summing tables no more probable than observed."""
    k = a + b
    weights = {j: comb(n, j) * comb(m, k - j)
               for j in range(max(0, k - m), min(n, k) + 1)}
    return sum(w for w in weights.values() if w <= weights[a]) / comb(n + m, k)


def discordance(rows, arm, baseline):
    """Two-sided exact paired test on whole-episode completion."""
    delta = [int(rows[i, arm]["complete"]) - int(rows[i, baseline]["complete"])
             for i in range(1, 25)]
    wins, losses = delta.count(1), delta.count(-1)
    n = wins + losses
    p = min(1.0, 2 * sum(comb(n, j) for j in range(min(wins, losses) + 1)) / 2**n)
    return dict(wins=wins, losses=losses, p=p)


def shared_miss(size, e, positions):
    # At 217 the shared frame fits at position 2. In BM/BA position 3
    # repeats it. At 235 and 236 these positions carry distinct fragments.
    repeat = size == 217 and e["mode"] in ("BM", "BA")
    needed = (2, 3) if size != 217 or repeat else (2,)
    if not positions:
        # The two older commissioning series omit position-level tables.
        # A verified new receipt requires the whole shared frame.
        assert size in (235, 236) and e["stage"] == "smoke" and int(e["next"]) > 0
        return []
    missed = []
    for j in needed:
        rows = [positions[b, j] for b in BOARDS]
        assert all(r["active"] == "1" for r in rows)
        if all(r["hit"] == "0" for r in rows):
            assert len({r["observation"] for r in rows}) == 1
            missed.append(j)
    # Distinguish failure of the entire shared frame from a repeated
    # transmission missed by all four but covered by its other copy.
    received = any((any if repeat else all)(
        positions[b, j]["hit"] == "1" for j in needed) for b in BOARDS)
    assert (not received) == (int(e["next"]) == 0) == bool(missed)
    return missed


def second_only(verified, positions, block, counts):
    for owner, board in verified.items():
        hit = {j for (b, j), row in positions.items() if b == board and row["hit"] == "1"}
        assert hit & {2, 3} and hit & {0, 1, 4, 5}
        seconds = [j for j in (1, 3, 5) if j in hit and j - 1 not in hit]
        assert len(seconds) <= 1
        if seconds:
            counts[block, board, seconds[0]] += 1


def series(size, folder):
    episodes = table(folder, "by_episode")
    assignment = "witness.json" if size == 235 else "schedule.json"
    plans = json.loads((folder / assignment).read_text(encoding="utf-8"))
    positions = defaultdict(dict)
    for r in table(folder, "data_positions"):
        if r["wave"] == "1":
            key = r["board"], int(r["position"])
            assert key not in positions[r["trial"]]
            positions[r["trial"]][key] = r
    outcomes = defaultdict(dict)
    for r in table(folder, "receipts"):
        if r["wave"] == "1":
            group = outcomes[r["trial"]]
            owner = int(r["owner"])
            assert owner not in group
            group[owner] = r["board"] if r["result"] == "verified" else None

    rows, cases, sets = {}, [], {}
    arms = {m: Counter(formal=0, misses=0, commissioning=0, commissioning_misses=0)
            for m in plans}
    copies = {"BA": Counter(), "BM": Counter()}
    for e in episodes:
        mode, block, trial = e["mode"], int(e["block"]), e["id"]
        formal = e["stage"] == "formal"
        missed = shared_miss(size, e, positions[trial])
        arm = arms[mode]
        arm["formal" if formal else "commissioning"] += 1
        arm["misses" if formal else "commissioning_misses"] += int(bool(missed))
        if missed:
            assert len(missed) == 1
            j = missed[0]
            cases.append(dict(stage=e["stage"], block=block, index=int(e["index"]),
                              mode=mode, position=j, observation=positions[trial]["C", j]["observation"]))
            assert int(e["installed"]) == int(e["new_private"]) == 2
            assert int(e["errors"]) == 0
        if not formal:
            continue
        assert (block, mode) not in rows
        rows[block, mode] = e
        assert set(outcomes[trial]) == set(plans[mode]["selected"][1])
        verified = {o: b for o, b in outcomes[trial].items() if b}
        assert len(verified) == int(e["next"])
        sets[block, mode] = set(verified)
        if size == 217 and mode in copies:
            second_only(verified, positions[trial], block, copies[mode])

    blocks = range(1, 17 if size == 235 else 25)
    assert set(rows) == {(i, m) for i in blocks for m in plans}
    assert all(a["commissioning"] == 1 for a in arms.values())
    old = "PR" if size == 235 else "PA"
    assert all(plans[old][k] == plans["AP"][k] for k in ("changed", "requested", "selected"))
    change = {str(o): [plans[old]["initial"][o], plans[old]["requested"][o]]
              for o in plans[old]["changed"]}
    lost = {i: int(rows[i, old]["next_due"]) - len(sets[i, old]) for i in blocks}
    affected = [c["block"] for c in cases if c["stage"] == "formal" and c["mode"] == old]
    result = dict(arms=arms, cases=cases, AP_old_moves=change, AP_old_new_losses=sum(lost.values()),
                  losses_in_shared_miss_blocks={i: lost[i] for i in affected})
    if size == 236:
        common = set(plans["PM"]["selected"][1])
        assert len(common) == 12 and common < set(plans["PA"]["selected"][1])
        scores = {m: [len(sets[i, m] & common) for i in blocks] for m in ("PA", "PM")}
        result["common_verified"] = {m: sum(s) for m, s in scores.items()}
        result["common_PM_minus_PA_in_shared_miss_blocks"] = {
            i: scores["PM"][i - 1] - scores["PA"][i - 1] for i in affected}
    if size == 217:
        result["completion"] = {m: sum(int(rows[i, m]["complete"]) for i in blocks) for m in plans}
        result["new_verified"] = {m: sum(len(sets[i, m]) for i in blocks) for m in plans}
        result["paired_completion"] = {a + "-" + b: discordance(rows, a, b)
                                       for a, b in (("BA", "PA"), ("BA", "AP"), ("BM", "PM"), ("BA", "BM"))}
        result["second_only"] = {m: dict(
            shared=sum(v for (_, _, j), v in counts.items() if j == 3),
            private=sum(v for (_, _, j), v in counts.items() if j != 3),
            breakdown=[dict(block=i, board=b, position=j, receipts=v)
                       for (i, b, j), v in sorted(counts.items())])
            for m, counts in copies.items()}
    return result


def audit(root):
    if (root / "additional_checks").is_dir():
        root = root / "additional_checks"
    report = {size: series(size, root / name) for size, name in SERIES.items()}
    old, others = Counter(), Counter()
    for s in report.values():
        for mode, counts in s["arms"].items():
            (old if mode in ("PR", "PA") else others).update(counts)
    assert (old["misses"], old["formal"], others["misses"], others["formal"]) == (3, 64, 1, 288)
    assert (old["commissioning_misses"], others["commissioning_misses"]) == (1, 0)
    assert report[236]["common_verified"] == {"PA": 254, "PM": 275}
    assert report[236]["common_PM_minus_PA_in_shared_miss_blocks"] == {6: 12}
    assert (report[236]["AP_old_new_losses"], report[217]["AP_old_new_losses"]) == (40, 36)
    shared = Counter()
    for row in report[217]["second_only"]["BA"]["breakdown"]:
        if row["position"] == 3:
            shared[row["block"]] += row["receipts"]
    assert shared == {4: 7, 9: 1, 17: 3}
    assert report[217]["second_only"]["BA"]["private"] == 9
    assert report[217]["paired_completion"]["BA-PA"]["p"] == 0.03125
    assert report[217]["paired_completion"]["BA-AP"]["p"] == 0.125
    # Exploratory only. The pooled table ignores blocking and session differences.
    p = fisher(old["misses"], old["formal"], others["misses"], others["formal"])
    return dict(sessions=report, AP_old=old, other_arms=others,
                post_hoc_unadjusted_fisher_two_sided_formal=p)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    print(json.dumps(audit(path), indent=2))
