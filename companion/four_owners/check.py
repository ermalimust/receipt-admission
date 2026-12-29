"""Independent S23-A byte packing and a separate check of AP radio outcomes."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
import argparse
import csv
import json
import sys


HERE = Path(__file__).resolve().parent
INITIAL = (0, 1, 0, 1)
LABELS = list(product((0, 1), repeat=4))
OWNERS = (0, 1, 2, 3)
METHODS = {"O": "ordinary", "OM": "ordinary_mixed", "AP": "all_parity"}
N, B, OLD, NEXT = 8, 180, 135, 235


def require(ok, message):
    if not ok:
        raise ValueError(message)


def symbols(owners, family):
    """Typed helper identities only. Negative numbers denote parity items."""
    level = {N + i for i in owners}
    result = set(level) if family == "O" and len(level) > 1 else set()
    while level and 1 not in level:
        parents = {node // 2 for node in level}
        for parent in parents:
            absent = {2 * parent, 2 * parent + 1} - level
            if family == "AP" or (family == "M" and not absent):
                result.add(-parent)
            else:
                result.update(absent)
        level = parents
    return frozenset(result)


@lru_cache(None)
def pack(items0, items1, context, notice):
    """Try every set of shared helpers and every positive shared context length."""
    if not (items0 or items1):
        return 0, (0, 0, 0)
    pool = sorted(items0 | items1)
    best = None
    max_shared = min(len(pool), (B - notice - 6 - 1) // 34)
    for count in range(max_shared + 1):
        for placed in combinations(pool, count):
            common = set(placed)
            private0 = 34 * len(items0 - common)
            private1 = 34 * len(items1 - common)
            shared = 34 * count + notice + 6
            for prefix in range(1, min(context, B - shared) + 1):
                tail = context - prefix + 6 if prefix < context else 0
                sizes = (private0 + tail if items0 else 0,
                         shared + prefix,
                         private1 + tail if items1 else 0)
                if max(sizes) > B:
                    continue
                total = sum(s + 16 for s in sizes if s)
                # Prefer fewer occupied bodies, then fewer shared helpers,
                # then a longer shared context for a deterministic witness.
                score = (total, 3 - sizes.count(0), count, -prefix, sizes)
                if best is None or score < best:
                    best = score
    return None if best is None else (best[0], best[-1])


@lru_cache(None)
def wave(method, groups, context, notice):
    families = ("O", "M") if method == "OM" else (method,)
    pairs = product(*(set(symbols(g, f) for f in families) for g in groups))
    plans = [pack(a, b, context, notice) for a, b in pairs]
    return min((p for p in plans if p is not None), default=None)


def split(selected, labels):
    return tuple(tuple(i for i in selected if labels[i] == j) for j in (0, 1))


def check_timing(labels, changed):
    # Conservative completion offsets for the archived N=8 case, in ms.
    require(len(changed) <= 8, "response limit")
    for i in OWNERS:
        old_end = 200 if INITIAL[i] == 0 else (325 if i in changed else 300)
        require(old_end + 7 + 25 <= 300 + 100 * INITIAL[i], "old deadline")
        require(400 + 200 + 100 * labels[i] + 7 + 25 <= 800, "next deadline")
    for rank in range(len(changed)):
        start = 300 + rank * 25 / 8
        require(200 + 4 <= start and start + 25 / 8 + 50 <= 400, "ACK timing")


def enumerate_case(method):
    grid, winners = [], {}
    for labels in LABELS:
        changed = [i for i in OWNERS if labels[i] != INITIAL[i]]
        check_timing(labels, changed)
        notice = min(60 + 2, 61 + len(changed)) if changed else 0
        old = wave(method, split(OWNERS, INITIAL), OLD, notice)
        row = ""
        for mask in range(16):
            selected = tuple(i for i in OWNERS if mask & (1 << i))
            if old is None:
                row += "o"
                continue
            new = wave(method, split(selected, labels), NEXT, 0)
            if new is None:
                row += "n"
                continue
            row += "+"
            total = 8 * 85 + old[0] + new[0] + 46 * len(changed)
            policy = "change" if changed else "keep"
            order = (-len(selected), total, selected, labels)
            if policy not in winners or order < winners[policy][0]:
                winners[policy] = (order, dict(
                    q=len(selected), selected=list(selected), labels=list(labels),
                    notice=notice, ACKs=[46] * len(changed), old=list(old[1]),
                    next=list(new[1]), total_application_bytes=total))
        grid.append(row)
    return dict(grid=grid, counts=dict(Counter("".join(grid))),
                best={p: w[1] for p, w in winners.items()})


def original_oracle(directory, results):
    """Optional cross-check against the separately archived review_plan package."""
    sys.path.insert(0, str(directory.resolve()))
    import joint
    case = json.loads((directory / "input.json").read_text(encoding="utf-8"))
    for method, full_name in METHODS.items():
        result = joint.oracle(case, full_name)
        require(result["status"] == "COMPLETE" and
                result["candidates_total"] == result["candidates_visited"] == 256,
                "incomplete oracle run")
        ev = joint.Evaluator(case)
        for labels, row in zip(LABELS, results[method]["grid"]):
            for mask, expected in enumerate(row):
                selected = [i for i in OWNERS if mask & (1 << i)]
                status = ev.evaluate(full_name, selected, labels)
                reason = status.get("reason", status["status"])
                require(reason == {"+": "FEASIBLE", "o": "old_packing",
                                   "n": "next_packing"}[expected],
                        (method, labels, mask, reason))
        require(len(result["witnesses"]) > 0, "missing witnesses")
        for w in result["witnesses"].values():
            require(joint.replay(case, w)["status"] == "PASS", "replay failed")
        for policy, answer in results[method]["best"].items():
            w = result["witnesses"][policy + ":q" + str(answer["q"])]
            for field in ("selected", "labels", "q"):
                require(answer[field] == w[field], field)
            require(answer["total_application_bytes"] == w["cost"]["total_application_bytes"],
                    "application bytes")
            require(len(bytes.fromhex(w["notice_hex"])) == answer["notice"] and
                    [a["bytes"] for a in w["acks"]] == answer["ACKs"], "control")
            for name in ("old", "next"):
                slots = [0, 0, 0]
                for f in w[name + "_plan"]["frames"]:
                    slots[f["slot"]] = len(bytes.fromhex(f["hex"])) - 16
                require(slots == answer[name], (name, slots))
        print(method, "archived oracle and all 256 candidate statuses agree")


def radio_totals():
    with (HERE / "starts.csv").open(encoding="utf-8", newline="") as src:
        rows = list(csv.DictReader(src))
    require([r["run"] for r in rows] == ["reference"] + [f"run{i}" for i in range(1, 6)],
            "start identifiers")
    totals = {}
    for field, cap in (("old_of_4", 4), ("next_of_4", 4), ("ACK_of_2", 2)):
        values = [int(r[field]) for r in rows]
        require(all(0 <= v <= cap for v in values), field)
        totals[field] = sum(values)
    return dict(starts=len(rows), **totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, help="optional archived review_plan directory")
    parser.add_argument("--print", action="store_true", help="print the recomputed JSON")
    args = parser.parse_args()
    results = {method: enumerate_case(method) for method in METHODS}
    combined = dict(full_context=results, provisioned_root_AP=radio_totals())
    if args.print:
        print(json.dumps(combined, indent=2))
        return
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    require(combined == expected, "replay differs from expected.json")
    for method, data in results.items():
        best = data["best"]
        print(method, "keep", best["keep"]["q"], "change",
              best.get("change", {}).get("q", "infeasible"), data["counts"])
    if args.plan:
        original_oracle(args.plan, results)
    print("Separate AP radio starts with provisioned roots:", combined["provisioned_root_AP"])
    print("All checks passed.")


if __name__ == "__main__":
    main()
