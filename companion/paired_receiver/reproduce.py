"""Recompute charge and the paired analysis from the accompanying CSV files."""
import csv
from collections import Counter, defaultdict
from math import fsum, isclose
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
RATE = 100_000
SEED = 340021
DRAWS = 20_000
MODES = ("O", "AP")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(stem):
    with (HERE / (stem + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def key(row):
    return int(row["pair"]), int(row["position"])


def unique(rows, get_key=key):
    result = {get_key(r): r for r in rows}
    require(len(result) == len(rows), "Duplicate row key")
    return result


def integrate(r, moments, coefficients):
    """Weights are twice the trapezoid weights, including the two endpoints."""
    unique(moments, lambda x: x["range"])

    def charge(prefix):
        terms = []
        for m in moments:
            c = coefficients[m["range"]]
            terms.extend(int(m[prefix + suffix]) * float(c[col]) for suffix, col in
                         [("_w", "offset_uA"), ("_wd", "linear_uA"), ("_wd2", "quadratic_uA")])
        return fsum(terms) / (2 * RATE)

    full = sum(int(m["all_w"]) for m in moments)
    flagged = sum(int(m["flag_w"]) for m in moments)
    require(full == 2 * (int(r["window_samples"]) - 1), "Window length")
    require(flagged == 2 * int(r["flagged"]) - int(r["flagged_endpoints"]), "Flag weights")
    require(sum(int(m["switch_delta_w"]) for m in moments) == 0, "Neighbor weights")
    raw = charge("all")
    low = raw - charge("flag")
    q = dict(Q_uC=raw, Q_0A_uC=low, Q_1A_uC=low + flagged * 1e6 / (2 * RATE),
             Q_adjacent_uC=raw + charge("switch_delta"))
    for name, value in q.items():
        require(isclose(value, float(r[name]), rel_tol=0, abs_tol=1e-8),
                f"Charge discrepancy at {key(r)} in {name}")
    return q


def inputs():
    rounds = unique(read("rounds"))
    times = unique(read("timings"))
    coeff = unique(read("transfer"), lambda r: r["range"])
    moments = defaultdict(list)
    for m in read("moments"):
        moments[key(m)].append(m)
    require(set(rounds) == set(times) == set(moments) ==
            {(i, j) for i in range(1, 21) for j in (1, 2)}, "Missing or extra window")

    excluded = read("exclusions")
    attempts = defaultdict(list)
    for e in excluded:
        require(rounds[key(e)]["mode"] == e["mode"], "Replaced mode changed")
        attempts[key(e)].append(int(e["attempt"]))
    print("Exclusions by cause", dict(Counter(e["cause"] for e in excluded)))
    print("Total attempts", len(rounds) + len(excluded))

    pairs = defaultdict(dict)
    for (i, j), r in sorted(rounds.items()):
        t = times[i, j]
        require(t["mode"] == r["mode"] and t["C_verified"] == r["C_verified"], "Timing mismatch")
        counts = [int(t[b + "_verified"]) for b in "CEFG"]
        require(int(r["C_offered"]) == 2 and all(0 <= n <= 2 for n in counts)
                and sum(counts) == int(r["group_verified"]), "Receipt count")
        require(sorted(attempts[i, j]) == list(range(1, int(r["attempt"]))), "Attempt sequence")
        require(all(int(v) > 0 and int(v) % 10 == 0 for k, v in t.items() if k.endswith("_us")),
                "Marker width")
        pairs[i][r["mode"]] = {**r, **t, **integrate(r, moments[i, j], coeff)}
    require(all(set(p) == set(MODES) for p in pairs.values()), "Mode mismatch")
    require(sum(int(p["O"]["position"]) == 1 for p in pairs.values()) == 10, "Order imbalance")
    return list(pairs.values()), sorted({key(e)[0] for e in excluded})


def rates(q, n):
    totals = n.sum(axis=-2)
    require(np.all(totals > 0), "Undefined ratio due to zero total verifications")
    by_mode = q.sum(axis=-2) / totals
    o, ap = by_mode[..., 0], by_mode[..., 1]
    return np.stack((o, ap, ap - o, 100 * (ap - o) / o), axis=-1)


def estimate(pairs, fields=("Q_uC", "Q_uC"), bootstrap=False):
    q = np.array([[p[m][f] for m, f in zip(MODES, fields)] for p in pairs])
    n = np.array([[int(p[m]["C_verified"]) for m in MODES] for p in pairs])
    point = rates(q, n)
    if not bootstrap:
        return point
    rng = np.random.Generator(np.random.PCG64(SEED))
    idx = rng.integers(0, len(pairs), size=(DRAWS, len(pairs)), dtype=np.int64)
    draws = rates(q[idx], n[idx])
    ci = np.quantile(draws, [.025, .975], axis=0, method="linear")
    return np.vstack((point, ci)).T


def report(pairs, name):
    estimates = estimate(pairs, bootstrap=True)
    print(f"\n{name} ({len(pairs)} pairs)      estimate          95% paired percentile interval")
    for label, (x, lo, hi) in zip(("O (uC)", "AP (uC)", "AP - O (uC)", "change (%)"), estimates):
        print(f"{label:23} {x:12.6f}        [{lo:.6f}, {hi:.6f}]")
    return estimates


def main():
    pairs, replaced = inputs()
    for m in MODES:
        rows = [p[m] for p in pairs]
        print("\nMode", m)
        for f in ("C_offered", "C_verified", "E_verified", "F_verified", "G_verified",
                  "group_verified", "window_samples", "flagged", "startup_code", "reconnections"):
            print(f"{f:23} {sum(int(r[f]) for r in rows)}")
        print("Total C charge (uC)    ", round(fsum(r["Q_uC"] for r in rows), 6))
        for f in ("verify_old_us", "verify_next_us", "ack_api_us", "install_api_us", "restore_api_us"):
            print(f"Median {f:20} {np.median([int(r[f]) for r in rows]):.0f}")
    primary = report(pairs, "All")
    print("Nominal 5 V estimate in uJ per verification (estimate, lower, upper)")
    for m, row in zip(("O", "AP", "AP - O"), primary[:3]):
        print(m, (5 * row).round(6))
    print("Pairs omitted in the replacement check", replaced)
    report([p for i, p in enumerate(pairs, 1) if i not in replaced], "No replacements")
    print("\nSensitivity checks in uC per verification, AP minus O")
    for m in MODES:
        print(m, "first", round(estimate([p for p in pairs if p[m]["position"] == "1"])[2], 6))
    print("Both windows free of flags (pairs)",
          sum(all(int(p[m]["flagged"]) == 0 for m in MODES) for p in pairs))
    for label, fields in [("O 1 A, AP 0 A", ("Q_1A_uC", "Q_0A_uC")),
                          ("O 0 A, AP 1 A", ("Q_0A_uC", "Q_1A_uC")),
                          ("Adjacent samples", ("Q_adjacent_uC", "Q_adjacent_uC"))]:
        print(label, round(estimate(pairs, fields)[2], 6))
    loo = [estimate(pairs[:i] + pairs[i+1:])[2] for i in range(len(pairs))]
    print("Leave-one-pair-out range", np.round([min(loo), max(loo)], 6))


if __name__ == "__main__":
    main()
