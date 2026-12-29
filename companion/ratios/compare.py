"""Recompute receiver contrasts and the conditional ID 1 admission comparison."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
DRAWS = 20_000
N = 20


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def interval(values):
    """The original sample is row zero, separate from all bootstrap draws."""
    check(np.isfinite(values).all(), "Undefined estimate or draw")
    lo, hi = np.quantile(values[1:], [.025, .975], method="linear")
    return dict(estimate=float(values[0]), low95=float(lo), high95=float(hi))


def study(directory, unit, modes, charge, seed):
    rows = read(directory / "rounds.csv")
    keys = [(int(r[unit]), r["mode"]) for r in rows]
    expected = {(i, m) for i in range(1, N + 1) for m in modes}
    check(len(keys) == len(expected) and set(keys) == expected, "Incomplete or duplicate blocks")
    keyed = dict(zip(keys, rows))
    counts = read(directory / "timings.csv") if unit == "pair" else rows
    counts_by_key = {(int(r[unit]), r["mode"]): r for r in counts}
    check(len(counts) == len(expected) and set(counts_by_key) == expected, "Missing receiver data")
    block = np.empty((N, len(modes), 3))
    for i in range(1, N + 1):
        positions = [int(keyed[i, m]["position"]) for m in modes]
        check(sorted(positions) == list(range(1, len(modes) + 1)), "Invalid assignment")
        for j, m in enumerate(modes):
            r, peers = keyed[i, m], counts_by_key[i, m]
            verified = [int(peers[b + "_verified"]) for b in "CEFG"]
            check(r["position"] == peers["position"], "Incorrect position")
            check(int(r["C_offered"]) == int(r["C_verified"]) == verified[0] == 2,
                  "The reported series has two successful verifications on C in each trial")
            check(all(0 <= v <= 2 for v in verified) and sum(verified) == int(r["group_verified"]),
                  "Inconsistent four-receiver count")
            check(float(r[charge]) > 0, "Invalid service-window charge")
            block[i-1, j] = float(r[charge]), verified[0], sum(verified)

    # Resample intact experimental units, preserving all observations in each unit.
    generator = np.random.Generator(np.random.PCG64(seed))
    draws = generator.integers(N, size=(DRAWS, N), dtype=np.int64)
    totals = np.concatenate((block.sum(axis=0, keepdims=True), block[draws].sum(axis=1)))
    q, c, v = totals.transpose(2, 0, 1)
    check(np.all(c > 0) and np.all(v > 0), "No denominator in at least one draw")
    observed = q / c
    proxy = 4 * q / v
    rates = v / (8 * N)
    results = {"unit": unit, "seed": seed, "units": N, "conditions": {}, "contrasts": {}}
    for j, m in enumerate(modes):
        results["conditions"][m] = dict(
            monitored_verified=int(c[0, j]), group_verified=int(v[0, j]), group_offered=8 * N,
            measured_uC_per_success=interval(observed[:, j]),
            group_verification_percent=interval(100 * rates[:, j]),
            equal_draw_proxy_uC_per_success=interval(proxy[:, j]))
    for j in range(1, len(modes)):
        i = j - 1
        key = modes[j] + "-" + modes[i]
        row = dict(group_verification_difference_pp=interval(100 * (rates[:, j] - rates[:, i])),
                   monitored_uC_per_episode_difference=interval((q[:, j] - q[:, i]) / N))
        for label, a in (("monitored", observed), ("equal_draw_proxy", proxy)):
            row[label + "_difference_uC_per_success"] = interval(a[:, j] - a[:, i])
            ratio = a[:, j] / a[:, i]
            row[label + "_ratio"] = interval(ratio)
            row[label + "_change_percent"] = interval(100 * (ratio - 1))
        results["contrasts"][key] = row
    return results


def id1(root):
    # Projected next-wave reception with all 16 registrants listening.
    source = root / "receiver_activity" / "admission_radio.csv"
    counts = {"O": 10, "OM": 12, "AP": 14}
    if source.exists():
        case = [r for r in read(source) if r["cell"] == "1"
                and r["policy"] == "migrate" and r["copies"] == "0"]
        check(len(case) == 3 and {r["method"]: int(r["next_q"]) for r in case} == counts,
              "Unexpected ID 1 schedule")
        check(all(int(r["M"]) == 16 and r["next_heard_B0"] == r["next_heard_B1"] == "575"
                  for r in case) and len({r["next_ad_B"] for r in case}) == 1,
              "Unmatched native reception schedules")
    out = {"admissions": counts, "listeners": 16}
    for method in ("O", "OM"):
        ratio = counts[method] / counts["AP"]
        out["AP_vs_" + method] = dict(
            per_admission_ratio_if_equal_totals=ratio,
            reduction_percent_if_equal_totals=100 * (1 - ratio),
            break_even_ratio_of_total_costs=1 / ratio,
            break_even_increase_percent=100 * (1 / ratio - 1))
    return out


def compare(root):
    return dict(draws=DRAWS,
                formats=study(root / "paired_receiver", "pair", ("O", "AP"), "Q_uC", 340021),
                schedules=study(root / "ap_schedules", "block", ("K", "S", "P"), "raw_uC", 360021),
                conditional_native_id_1=id1(root))


def rounded(data):
    if isinstance(data, dict):
        return {k: rounded(v) for k, v in data.items()}
    return round(data, 8) if isinstance(data, float) else data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=HERE.parent,
                        help="Directory containing paired_receiver and ap_schedules")
    parser.add_argument("--check", action="store_true", help="Check reference results")
    args = parser.parse_args()
    data = rounded(compare(args.root))
    if args.check:
        reference = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
        check(data == reference, "Calculated results differ from reference")
        print("All contrasts, percentile intervals and admission ratios agree.")
    else:
        print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
