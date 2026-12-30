"""Paired notice and new-wave protection replay. See README.md."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import statistics as stats
import struct
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
# Four original Archive 9 arms, the other old-wave arms in S17-I, then both
# layouts of the new wave under each shifted old-wave copy policy.
REFERENCE = {("original", "split"): "235_original", ("private", "split"): "235_repeat_short",
             ("original", "short"): "236_original", ("private", "private"): "236_repeat_short"}
ARMS = [*REFERENCE, ("shift", "split"), ("shared", "split"), ("both", "split"),
        ("shared", "private"), ("both", "private"), ("shared", "shared"), ("both", "shared")]
NATIVE = {("private", "split"), ("both", "split"), ("private", "private"),
          ("both", "private"), ("both", "shared")}


def new_layout(q, cut, wire):
    """Change only the split of the same 135-byte record, then refragment."""
    inner = q["inner_frames"].copy()
    fixture = q["fixture"].copy()
    pdus = fixture["pdus"] = [r.copy() for r in fixture["pdus"]]
    frames = [bytes.fromhex(inner[f"1/{i}"]) for i in range(3)]
    assert list(map(len, frames)) == [234, 251, 234]
    context = frames[1][22:149] + frames[0][22:30]
    for i, raw in enumerate(frames):
        off, n = (0, 127) if i == 1 else (127, 8)
        assert raw[16:22] == struct.pack("!HHH", 0, off, n)
        assert raw[22:22 + n] == context[off:off + n]
        start, part = (0, context[:cut]) if i == 1 else (cut, context[cut:])
        body = struct.pack("!HHH", 0, start, len(part)) + part + raw[22 + n:]
        new = bytes([15 + len(body)]) + raw[1:16] + body
        assert len(new) == {128: [233, 252, 233], 109: [252, 233, 252]}[cut][i]
        if wire:
            assert wire.parse(new) == (1, [(0, start, part)] + wire.parse(raw)[1][1:])
        inner[f"1/{i}"] = new.hex()
        blocks = [new[j:j + 233] for j in range(0, len(new), 233)]
        for j in range(2):
            row, = [r for r in pdus if r["epoch"] == 1 and r["subevent"] == 2*i+j]
            row["adv_data_hex"] = ""
            if j < len(blocks):
                ad = m.FRAGMENT.pack(b"PRF1", 1, i, j, len(blocks), len(new)) + blocks[j]
                row["adv_data_hex"] = (bytes([len(ad)+3, 255, 255, 255]) + ad).hex()
    return dict(q, fixture=fixture, inner_frames=inner)


def setup(base, checks, deps, native):
    global m, prior, verifier, cases
    sys.path[:0] = [str(base), str(checks / "logs")] + ([str(deps)] if deps else [])
    import model as m
    import notice_replay as prior
    assert Path(m.__file__).resolve() == base / "model.py"
    m.uniform = lru_cache(60000)(m.uniform)
    standard = m.transport_pdus

    def schedule(q, pair):
        packets = standard(q, "repeat_short")
        for row in packets:
            if row["ad"] and not row["adv_data_hex"]:
                slot = row["subevent"]
                assert slot in (1, 3, 5)
                kind = "shared" if slot == 3 else "private"
                if pair[row["epoch"]] not in (kind, "both"):
                    row["ad"] = b""
        return packets

    m.transport_pdus = schedule
    verifier = m.NativeVerifier() if native else None
    wire = verifier.wire if native else None
    cases = {}
    for c in prior.CELLS:
        q = m.load_witness(c, "migrate")
        options = (q, prior.repack(q, m, wire))
        for pair in ARMS:
            old, new = pair
            plan = options[prior.POLICIES[old][0]]
            if new != "split":
                plan = new_layout(plan, 109 if new == "shared" else 128, wire)
            cases[c, pair] = plan, prior.budget(m, plan, pair)


def direct(plan, ch, pair, cost):
    """Independent delivery test for nominal timing, including ACK attempts."""
    old, new = pair
    change = set(plan["primary"]["changed"])

    @lru_cache(None)
    def got(d, e, s):
        return not ch.lost(d, e, s)

    def notice(d):
        x, y = got(d, 0, 2), got(d, 0, 3)
        if old in ("original", "private"):
            return x and y
        return x or (old != "shift" and y)

    n0 = n1 = 0
    for d in range(8):
        s = 4 * plan["fixture"]["initial"][d]
        n0 += notice(d) and (got(d, 0, s) or (old in ("private", "both") and got(d, 0, s+1)))
    for d in plan["fixture"]["selected"]:
        if d in change and not notice(d):
            continue
        s = 4 * plan["primary"]["requested"][d]
        x, y, u, v = (got(d, 1, i) for i in (s, s+1, 2, 3))
        private = (x or y) if new == "private" else (x if new == "short" else x and y)
        n1 += private and ((u or v) if new == "shared" else (u and v))
    installed = {d for d in change if notice(d)}
    replies = [d for d in installed if got(d, 0, 6)]
    ack = sum(not ch.lost(d, 0, 6, "ack") for d in replies)
    return (n0, n1, int((n0, n1) == (8, 14)), len(installed), len(replies), ack,
            cost["upload"] + cost["down"] + 46 * len(replies), cost["carrier"] + 73 * len(replies))


def run(condition):
    channel, p = condition
    outcomes = defaultdict(dict)
    for seed in prior.SEEDS:
        ch = m.Channel(seed, channel, p)
        for (c, pair), (plan, cost) in cases.items():
            row = direct(plan, ch, pair, cost)
            if verifier and pair in NATIVE:
                r = m.simulate(plan, seed, channel, p, "nominal", pair, verifier)["metrics"]
                assert tuple(r[k] for k in prior.METRICS) == row and not r["deadline_violations"], (
                    channel, p, seed, c, pair, r, row)
            outcomes[pair][seed, c] = row
    print(channel, p, "checked", flush=True)
    return dict(outcomes)


def verify(records, base, checks):
    """Match Archive 9 seed by seed and all 15% S17-I totals."""
    seen = set()
    with gzip.open(base / "pairs.csv.gz", "rt", encoding="utf8") as f:
        for row in csv.DictReader(f):
            key = row["model"], float(row["p"])
            if key not in records:
                continue
            trial = int(row["seed"]), int(row["cell"])
            assert (key, trial) not in seen
            seen.add((key, trial))
            for pair, prefix in REFERENCE.items():
                result = records[key][pair][trial]
                assert result[:3] + result[-2:] == tuple(
                    int(row[f"{prefix}_{k}"]) for k in ("old", "new", "all", "app", "carrier"))
    assert len(seen) == 7200
    before = json.loads((checks / "logs/notice_replay.json").read_text(encoding="utf8"))["results"]
    for channel in prior.MODELS:
        for policy in prior.POLICIES:
            values = records[channel, .15][policy, "split"].values()
            assert dict(zip(prior.METRICS, map(sum, zip(*values)))) == before[channel]["totals"][policy]


def interval(values):
    mean = stats.mean(values)
    half = 1.96 * stats.stdev(values) / math.sqrt(len(values))
    return [f"{x:.6f}" for x in (mean, mean - half, mean + half)]


def tables(records):
    totals = [["model", "p", "B", "old", "new", *prior.METRICS, "mean_down_bytes", "mean_app_bytes"]]
    comparisons = [["model", "p", "old", "new", "ref_old", "ref_new", "metric",
                    "mean", "lo95", "hi95", "seeds_positive", "seeds_equal", "seeds_negative"]]
    for (channel, p), policies in records.items():
        for pair, runs in policies.items():
            assert len(runs) == 1200
            raw = list(map(sum, zip(*runs.values())))
            down = stats.mean(cases[c, pair][1]["down"] for c in prior.CELLS)
            totals.append([channel, p, 235 if pair[1] == "split" else 236, *pair, *raw,
                           f"{down:.3f}", f"{raw[-2]/1200:.6f}"])
        for a, b in [(("both", "split"), ("private", "split")),
                     (("both", "private"), ("private", "private")),
                     (("both", "private"), ("both", "split")),
                     (("both", "private"), ("private", "split")),
                     (("both", "private"), ("both", "shared")),
                     (("both", "private"), ("shared", "private")),
                     (("both", "shared"), ("shared", "shared"))]:
            for j, label, factor in ((0, "old_pp", 100/8), (1, "new_pp", 100/14),
                                     (2, "joint_pp", 100), (6, "app_bytes", 1)):
                delta = [factor * stats.mean(policies[a][s, c][j] - policies[b][s, c][j]
                                             for c in prior.CELLS) for s in prior.SEEDS]
                if channel == "shared" and j == 2 and b[0] == "private" and a[1] == b[1]:
                    assert set(delta) == {0, 100} and delta.count(100) == 5
                comparisons.append([channel, p, *a, *b, label, *interval(delta),
                                    sum(x > 0 for x in delta), delta.count(0), sum(x < 0 for x in delta)])
    return {"policies.csv": totals, "paired.csv": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path, help="Local receipt-admission repository")
    parser.add_argument("--checks", type=Path, default=HERE.parent, help="Directory containing logs/")
    parser.add_argument("--deps", type=Path, help="Optional native Python package directory")
    parser.add_argument("--native", action="store_true", help="Run the five packet-level checks")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--write", action="store_true", help="Regenerate both CSV files")
    args = parser.parse_args()
    if not __debug__ or args.jobs < 1:
        parser.error("Enable assertions and use a positive job count")
    checks = args.checks.resolve()
    deps = args.deps.resolve() if args.deps else None
    archive = args.repo / "archives/09/design_alternatives_R27.zip"
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == (
        "b86a8c87030c83353cadc68ab5e3233dc2c40cc2e10471e3c53a2e236c700eea")
    with tempfile.TemporaryDirectory() as tmp, ZipFile(archive) as z:
        base = Path(tmp).resolve() / "analysis/replay"
        for name in z.namelist():
            if name.startswith("analysis/replay/") and name.endswith((".py", ".json", "pairs.csv.gz")):
                assert (Path(tmp) / name).resolve().is_relative_to(base)
                z.extract(name, tmp)
        setup(base, checks, deps, args.native and args.jobs == 1)
        grid = [(ch, p) for p in (.05, .15) for ch in prior.MODELS]
        if args.jobs == 1:
            results = {g: run(g) for g in grid}
        else:
            with ProcessPoolExecutor(args.jobs, initializer=setup,
                                     initargs=(base, checks, deps, args.native)) as pool:
                results = dict(zip(grid, pool.map(run, grid)))
        verify(results, base, checks)
        for name, rows in tables(results).items():
            stream = io.StringIO()
            csv.writer(stream, lineterminator="\n").writerows(rows)
            path = HERE / name
            if args.write:
                path.write_text(stream.getvalue(), encoding="utf8", newline="\n")
            else:
                assert path.read_text(encoding="utf8") == stream.getvalue(), name
            print(name, "verified")


if __name__ == "__main__":
    main()
