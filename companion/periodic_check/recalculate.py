"""Recalculate the periodic-current sensitivity checks from the three local tables."""
import csv
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
FITS = (2, 1)
SERIES = ((("O", "AP"), 340021), (("K", "S", "P"), 360021))
METHODS = ("raw", "adjusted", "neighbor", "adjusted_neighbor")


def check(valid, reason):
    if not valid:
        raise ValueError(reason)


def match(value, target, name):
    if not np.isclose(value, float(target), atol=1e-7, rtol=0):
        raise ValueError(f"{name} differs, computed {value}, expected {target}")


def read(name):
    with (HERE / name).open(encoding="ascii", newline="") as f:
        return [{k: v if k in {"mode", "contrast", "method"} else float(v)
                 for k, v in row.items()} for row in csv.DictReader(f)]


def primitive(row, t_ms):
    """The derivative alternates between +step/2 and -step/2 every half period."""
    period = row["period_ms"]
    x = (np.asarray(t_ms) - row["phase_ms"]) % period
    return 0.5 * row["step_mA"] * np.minimum(x, period - x)


def projection(x, period):
    """Complex coefficient at the fitted frequency, using 1 ms bin centers."""
    t = np.arange(x.size) + 0.5
    w = np.hanning(x.size)
    return 2 * ((x - x.mean()) * w) @ np.exp(-2j * np.pi * t / period) / w.sum()


def episodes():
    rows = read("episodes.csv")
    by_key = {(r["fit_s"], r["block"], r["mode"]): r for r in rows}
    keys = {(s, b, m) for s in FITS for b in range(1, 21) for modes, _ in SERIES for m in modes}
    check(len(rows) == len(keys) and set(by_key) == keys, "Incomplete or duplicate episodes")
    for (seconds, block, mode), r in by_key.items():
        other = by_key[3 - seconds, block, mode]
        for key in ("verified", "service_ms", "full_bins_uC", "tail_uC", "neighbor_uC"):
            check(r[key] == other[key], "Unequal input for the same episode")
        check(r["verified"] == 2 and r["service_ms"] >= 1000, "Denominator or length")
        raw = r["full_bins_uC"] + r["tail_uC"]
        removed = primitive(r, r["service_ms"]) - primitive(r, 0)
        match(raw, r["raw_uC"], "Raw charge")
        match(raw - removed, r["adjusted_uC"], "Adjusted charge")
        r["values"] = [raw, raw - removed, r["neighbor_uC"], r["neighbor_uC"] - removed]
        measured = complex(r["real_mA"], r["imag_mA"])
        model = np.diff(primitive(r, np.arange(1001)))
        residual = measured - projection(model, r["period_ms"])
        match(abs(measured), r["before_mA"], "First-second amplitude")
        match(abs(residual), r["after_mA"], "Adjusted first-second amplitude")
        r["reduction"] = 100 * (1 - abs(residual) / abs(measured))
    for s in FITS:
        subset = [r for r in rows if r["fit_s"] == s]
        before, after, reduction = (np.array([r[k] for r in subset])
                                    for k in ("before_mA", "after_mA", "reduction"))
        print(f"{s} s fit, first 1000 ms of 100 episodes. Median amplitude "
              f"{np.median(before):.6f} to {np.median(after):.6f} mA. "
              f"Individual reductions {reduction.min():.3f}% to {reduction.max():.3f}%, "
              f"median {np.median(reduction):.3f}%. Smaller in {sum(reduction > 0)}/100.")
        for key in ("period_ms", "step_mA"):
            vals = [r[key] for r in subset]
            print(f"  {key} min/median/max", *np.round(np.percentile(vals, [0, 50, 100]), 6))
    return by_key


def contrasts(lookup):
    refs = read("contrasts.csv")
    targets = {(r["fit_s"], r["contrast"], r["method"]): r for r in refs}
    check(len(targets) == len(refs) == 24, "Missing or duplicate contrasts")
    print("Fit   Contrast  Method               Reference     Compared     Difference [95%] [97.5%]")
    for modes, seed in SERIES:
        draws = np.random.Generator(np.random.PCG64(seed)).integers(0, 20, size=(20000, 20))
        for seconds in FITS:
            for j, method in enumerate(METHODS):
                estimate, bootstrap = {}, {}
                for mode in modes:
                    group = [lookup[seconds, b, mode] for b in range(1, 21)]
                    q = np.array([r["values"][j] for r in group])
                    n = np.array([r["verified"] for r in group])
                    check(n.sum() == 40, "Unexpected success count")
                    estimate[mode] = q.sum() / n.sum()
                    bootstrap[mode] = q[draws].sum(axis=1) / n[draws].sum(axis=1)
                for ref, cmp in zip(modes, modes[1:]):
                    label = cmp + "-" + ref
                    row = targets.pop((seconds, label, method))
                    check(row["groups"] == 20, "Wrong number of groups")
                    delta = estimate[cmp] - estimate[ref]
                    bounds = np.percentile(bootstrap[cmp] - bootstrap[ref],
                                           [2.5, 97.5, 1.25, 98.75], method="linear")
                    names = ("baseline", "comparison", "difference", "lo95", "hi95", "lo975", "hi975")
                    for name, value in zip(names, (estimate[ref], estimate[cmp], delta, *bounds)):
                        match(value, row[name], label + " " + name)
                    print(f"{seconds} s   {label:8}  {method:20} {estimate[ref]:11.5f}  "
                          f"{estimate[cmp]:11.5f}   {delta:+8.5f} "
                          f"[{bounds[0]:+.5f}, {bounds[1]:+.5f}] "
                          f"[{bounds[2]:+.5f}, {bounds[3]:+.5f}]")


def blanks():
    rows = read("blanks.csv")
    by_key = {(r["fit_s"], r["startup"], r["lag_ms"]): r for r in rows}
    keys = {(s, i, lag) for s in FITS for i in (1, 2, 3) for lag in (1200, 1600)}
    check(len(rows) == len(keys) and set(by_key) == keys, "Incomplete blank comparisons")
    print("Blank windows, later minus first. Charge in uC and RMS current difference in mA.")
    for s in FITS:
        changes, reductions = [], []
        for i in (1, 2, 3):
            for lag in (1200, 1600):
                r = by_key[s, i, lag]
                for k in ("first_uC", "period_ms", "phase_ms", "step_mA"):
                    check(r[k] == by_key[s, i, 1200][k], "Fit or first window changed between lags")
                for k in ("first_uC", "later_uC", "mean_square_mA2"):
                    check(r[k] == by_key[3-s, i, lag][k], "Control data differ across fits")
                t = np.arange(801)
                predicted = np.diff(primitive(r, t+lag) - primitive(r, t))
                raw = r["later_uC"] - r["first_uC"]
                adjusted = raw - predicted.sum()
                rms = np.sqrt(r["mean_square_mA2"])
                rms_after = np.sqrt(rms**2 - 2*r["cross_mA2"] + np.mean(predicted**2))
                for v, k in zip((raw, adjusted, rms, rms_after),
                                ("raw_uC", "adjusted_uC", "rms_raw_mA", "rms_adjusted_mA")):
                    match(v, r[k], "Blank " + k)
                changes.append(round(abs(adjusted) - abs(raw), 5))
                reductions.append(100 * (1 - rms_after / rms))
                print(f"{s} s fit, start {i}, lag {lag} ms    "
                      f"{raw:+.5f} to {adjusted:+.5f} uC    {rms:.5f} to {rms_after:.5f} mA")
        smaller, equal = sum(x < 0 for x in changes), changes.count(0)
        print(f"Absolute endpoint difference smaller in {smaller}/6, unchanged in {equal}/6. "
              f"RMS reduction {min(reductions):.2f}% to {max(reductions):.2f}%.")


if __name__ == "__main__":
    contrasts(episodes())
    blanks()
    print("All checks passed.")
