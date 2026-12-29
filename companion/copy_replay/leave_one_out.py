"""Paired influence check for the 20 AP blocks in S24-M. Standard library only."""
import csv
from decimal import Decimal
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BLOCKS = tuple(range(1, 21))
OUTPUT = HERE / "leave_one_out.csv"


def paired_inputs():
    pairs = {k: {} for k in BLOCKS}
    with (HERE / "blocks.csv").open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            k, mode = int(row["block"]), row["mode"]
            if k not in pairs or mode not in ("S", "P") or mode in pairs[k]:
                raise ValueError(f"Invalid or duplicate row in block {k}")
            q, v = Decimal(row["raw_uC"]), int(row["all_verified"])
            if not (q.is_finite() and q > 0 and 2 <= v <= 8 and row["C_old"] == row["C_next"] == "1"):
                raise ValueError(f"Unexpected charge or count in block {k}")
            pairs[k][mode] = q, v
    if any(set(p) != {"S", "P"} for p in pairs.values()):
        raise ValueError("Missing paired episode")
    return pairs


def recompute(pairs):
    rows = []
    for omit in (None, *BLOCKS):
        keep = [p for k, p in pairs.items() if k != omit]
        qs, qp = (sum(p[m][0] for p in keep) for m in "SP")
        vs, vp = (sum(p[m][1] for p in keep) for m in "SP")
        # Both waves are retained. Under equal draw the factor of four cancels.
        charge = 100 * (qp / qs - 1)
        unit = 100 * ((qp / vp) / (qs / vs) - 1)
        rows.append(dict(omitted_block=omit if omit else "none", retained_blocks=len(keep),
                         offers_per_schedule=8*len(keep), verified_S=vs, verified_P=vp,
                         raw_S_uC=f"{qs:.8f}", raw_P_uC=f"{qp:.8f}",
                         measured_charge_change_pct=f"{charge:.8f}",
                         equal_draw_change_per_success_pct=f"{unit:.8f}"))
    return rows


def check():
    pairs = paired_inputs()
    rows = recompute(pairs)
    with OUTPUT.open(encoding="utf-8-sig", newline="") as src:
        saved = list(csv.DictReader(src))
    if saved != [{key: str(x) for key, x in row.items()} for row in rows]:
        raise ValueError("Leave-one-block-out results differ from the archived table")
    diffs = [p["P"][1] - p["S"][1] for p in pairs.values()]
    counts = (diffs.count(0), sum(d > 0 for d in diffs), sum(d < 0 for d in diffs))
    print("Observed blocks (tie, P higher, S higher)", counts)
    print("Full sample", rows[0])
    for key in ("measured_charge_change_pct", "equal_draw_change_per_success_pct"):
        values = [Decimal(r[key]) for r in rows[1:]]
        print(key, "leave-one-block-out range", min(values), max(values))
    flips = [r["omitted_block"] for r in rows[1:] if Decimal(r["equal_draw_change_per_success_pct"]) > 0]
    print("Omissions reversing the per-success estimate", flips)
    if counts != (15, 3, 2) or flips != [11, 20]:
        raise ValueError("Unexpected block pattern")
    print("All 20 paired omissions matched.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--csv"]:
        rows = recompute(paired_inputs())
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    elif len(sys.argv) == 1:
        check()
    else:
        raise SystemExit("Usage: python -B leave_one_out.py [--csv]")
