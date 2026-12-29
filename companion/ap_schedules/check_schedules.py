"""Reproduce the AP schedule comparisons from the de-identified tables."""
from collections import Counter
import json
from pathlib import Path

import numpy as np
from recalculate import extract, recalc, require

HERE = Path(__file__).resolve().parent
MODES = "KSP"
NAMES = ("K", "S", "P", "S-K", "P-S")
SEED, DRAWS = 360021, 20000


def check(x, y, description):
    require(np.allclose(x, y, atol=1e-8, rtol=0), "Mismatch in " + description)


def bootstrap(numerator, denominator):
    """Keep K, S and P together. Recompute the three ratios in every draw."""
    n = len(numerator)
    rng = np.random.Generator(np.random.PCG64(SEED))
    draws = rng.integers(n, size=(DRAWS, n), dtype=np.int64)
    idx = np.vstack((np.arange(n), draws))
    counts = denominator[idx].sum(axis=1)
    require(np.all(counts > 0), "Undefined ratio in this dataset")
    ratios = numerator[idx].sum(axis=1) / counts
    values = np.column_stack((ratios, np.diff(ratios, axis=1)))
    limits = np.quantile(values[1:], [.025, .975, .0125, .9875], axis=0, method="linear")
    return dict(zip(NAMES, np.vstack((values[0], limits)).T))


def show(label, results):
    print(label)
    for name in NAMES[-2:]:
        x, lo, hi = results[name][:3]
        print(f"  {name}  {x:+.5f}  95% CI [{lo:+.5f}, {hi:+.5f}]")


def audit_events(rows):
    events = extract(HERE / "copy_events.csv")
    seen, counts = set(), Counter()
    for e in events:
        i, b, w = int(e["ordinal"]), e["receiver"], e["wave"]
        r = rows[i-1]
        require(1 <= i <= len(rows) and r["mode"] == e["mode"] == "P"
                and (r["block"], r["position"]) == (e["block"], e["position"]),
                "Event does not match its scheduled round")
        require(b in ("E", "F", "G") and w in ("old", "next") and (i, b, w) not in seen,
                "Unknown or duplicated peer receipt")
        seen.add((i, b, w))
        s = int(e["original_slot"])
        require(s in (0, 4) or (w == "next" and s == 2), "Ineligible frame")
        require(e["frame"] == ("shared" if s == 2 else "private") and
                int(e["copy_slot"]) == s + 1, "Invalid copy mapping")
        require(e["original_logged"] == "0" and e["copy_used"] == e["verified"] == "1"
                and r[b + "_" + w] == "verified", "Inconsistent peer outcome")
        counts[i, b] += 1
    for i, r in enumerate(rows, 1):
        for b in "EFG":
            require(counts[i, b] == int(r[b + "_copy_assisted"]), "Peer count mismatch")
    print(f"{len(events)} copy-assisted peer receipts in {len({i for i, b, w in seen})} rounds")


def main():
    rows = extract(HERE / "rounds.csv")
    ref = json.loads((HERE / "summary.json").read_bytes())
    extra = json.loads((HERE / "exploratory.json").read_bytes())
    require((ref["seed"], ref["draws"]) == (SEED, DRAWS), "Unexpected bootstrap settings")
    recalc(rows, extract(HERE / "ranges.csv"))  # Check per-range integration and order.
    data = {(int(r["block"]), r["mode"]): r for r in rows}
    blocks = np.arange(1, 21)
    require(len(data) == 60, "Repeated schedule within a block")
    replacements = set()
    for e in extract(HERE / "exclusions.csv"):
        k = (int(e["block"]), e["mode"])
        r = data[k]
        require(k not in replacements and r["trial"] == e["replacement"]
                and e["trial"] != r["trial"] and e["reason"].strip()
                and (r["position"], r["ordinal"]) == (e["position"], e["ordinal"]),
                "Replacement does not match the original position")
        replacements.add(k)
    for i, r in enumerate(rows, 1):
        k = (int(r["block"]), r["mode"])
        require(int(r["ordinal"]) == i and int(r["attempt"]) == 1 + int(k in replacements),
                "Unmatched ordinal or attempt")
        require(int(r["queued_bytes"]) == {"K": 696, "S": 790, "P": 1221}[r["mode"]],
                "Unexpected advertising bytes")
        for b in "CEFG":
            n = sum(r[b + "_" + w] == "verified" for w in ("old", "next"))
            require(n == int(r[b + "_verified"]), "Receipt count mismatch")

    def matrix(field):
        return np.array([[float(data[i, m][field]) for m in MODES] for i in blocks])

    all_blocks = np.ones(len(blocks), dtype=bool)
    no_replacements = ~np.isin(blocks, list({b for b, m in replacements}))
    flags = matrix("service_flags")
    check(np.all(flags == 0, axis=1).sum(), ref["clean_service"]["blocks"], "unflagged blocks")
    q, successes = matrix("raw_uC"), matrix("C_verified")
    group = matrix("group_verified")
    for j, m in enumerate(MODES):
        rec = ref["modes"][m]
        check(q[:, j].sum(), rec["charge_uC"], m + " charge")
        check([group[:, j].sum(), (group[:, j] == 8).sum(), flags[:, j].sum()],
              [rec["all_verified"], rec["complete"], rec["flags"]], m + " group results")
        for b in "CEFG":
            check(matrix(b + "_verified")[:, j].sum(), rec["verified"][b], m + " by receiver")
        print(f"{m}  C {successes[:, j].sum():.0f}/40, four receivers {group[:, j].sum():.0f}/160,"
              f" all eight {(group[:, j] == 8).sum()}/20")

    for tag, field, keep in (("primary", "raw_uC", all_blocks),
                             ("adjacent", "neighbor_uC", all_blocks),
                             ("no_replacements", "raw_uC", no_replacements)):
        section = ref[tag]
        check(keep.sum(), section["blocks"], tag + " block count")
        for key, den in (("mean_episode_uC", np.ones_like(q)), ("per_verified_uC", successes)):
            estimates = bootstrap(matrix(field)[keep], den[keep])
            for name, result in estimates.items():
                target = section[key][name]
                check(result, [target["estimate"]] + target["ci95"] + target["ci975"], tag + " " + name)
                require(target["undefined_draws"] == 0, "Unexpected undefined draws")
            if key == "per_verified_uC":
                show(f"{tag}, {keep.sum()} blocks, uC per verification", estimates)

    low = matrix("zero_uC").sum(axis=0) / successes.sum(axis=0)
    high = matrix("one_A_uC").sum(axis=0) / successes.sum(axis=0)
    rates = bootstrap(100 * group, np.full_like(group, 8))
    keep = ~np.isin(blocks, [16, 17])
    omission = bootstrap(q[keep], successes[keep])
    for j, name in enumerate(NAMES[-2:]):
        opposite = [low[j+1] - high[j], high[j+1] - low[j]]
        check(opposite, ref["opposite_flags"][name], name + " opposing assignments")
        check(rates[name][:3], extra[name]["four_receivers_percentage_points"], name + " rate")
        check(omission[name][:3], extra[name]["PPK_skip_blocks_16_17_uC"], name + " USB omission")
        check((np.diff(q/successes, axis=1)[:, j] > 0).sum(), extra[name]["positive_blocks"], name)
        print(f"{name} opposing assignments, uC: {opposite[0]:+.3f}, {opposite[1]:+.3f}")
    show("Exploratory, four receivers, percentage points", rates)
    show("Exploratory, omitting blocks 16 and 17, uC per verification", omission)
    audit_events(rows)
    print("All checks passed.")


if __name__ == "__main__":
    main()
