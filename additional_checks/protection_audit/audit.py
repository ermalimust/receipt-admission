"""Check S17-I shared bursts and S23-E notice availability using public evidence."""
import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PLANS = (1, 37, 39, 41)
SEEDS = range(202611140000, 202611140300)
ARMS = dict(P0=("private", "split"), B0=("both", "split"),
            PP=("private", "private"), BP=("both", "private"), BS=("both", "shared"))
PAIRS = (("B0", "P0"), ("BP", "PP"), ("BP", "BS"))


def joint(x):
    """Good states are 1. A shared path is common to all receivers."""
    private = (x[0] or x[1]) and (x[4] or x[5])
    p = private and x[2] and x[3]
    b = private and (x[2] or x[3])
    split = all(x[8:14])
    copies = (x[8] or x[9]) and x[10] and x[11] and (x[12] or x[13])
    common = x[8] and x[9] and (x[10] or x[11]) and x[12] and x[13]
    return dict(P0=p and split, B0=b and split, PP=p and copies,
                BP=b and copies, BS=b and common)


def exact(k):
    """Integer path weights for stationary bad-state probability k/20."""
    g = 20 - k
    transition = ((3*g, g), (k, 4*g-k))
    denominator = 20 * (4*g)**13
    mass = 0
    hits = Counter()
    for x in itertools.product((0, 1), repeat=14):
        w = (k, g)[x[0]]
        for a, b in zip(x, x[1:]):
            w *= transition[a][b]
        mass += w
        out = joint(x)
        assert out["P0"] <= out["B0"] and out["PP"] <= out["BP"]
        for arm in ARMS:
            hits[arm] += w * out[arm]
    assert mass == denominator
    return {a: 100 * hits[a] / mass for a in ARMS}


def sign_test(w, l):
    n = w + l
    return min(1., 2 * sum(math.comb(n, i) for i in range(min(w, l) + 1)) / 2**n)


def shared(model, archive, checks):
    for c in PLANS:
        q = json.loads(archive.read(f"analysis/replay/revision/proof_engine/network_cell{c:02}_migrate.json"))
        f, h = q["fixture"], q["primary"]
        assert len(f["selected"]) == 14 and {f["initial"][i] for i in range(8)} == {0, 1}
        assert {h["requested"][i] for i in f["selected"]} == {0, 1}
        size = [[len(bytes.fromhex(q["inner_frames"][f"{e}/{i}"])) for i in range(3)] for e in (0, 1)]
        assert size[0][1] == 251 and max(size[0][::2])+18 <= 233 and size[1] == [234, 251, 234]

    def rows(name):
        text = (checks / "protection" / name).read_text(encoding="utf8")
        return [r for r in csv.DictReader(text.splitlines()) if r["model"] == "shared"]

    results, winners = [], {}
    for k in (1, 3):
        p = k/20
        theory = exact(k)
        sample = {}
        for seed in SEEDS:
            ch = model.Channel(seed, "shared", p)
            sample[seed] = joint([int(not ch.state(0, i)) for i in range(14)])
        totals = {a: len(PLANS)*sum(x[a] for x in sample.values()) for a in ARMS}
        for a, layout in ARMS.items():
            ref, = (r for r in rows("policies.csv") if float(r["p"]) == p and (r["old"], r["new"]) == layout)
            assert totals[a] == int(ref["all_promises_success"])
        for a, b in PAIRS:
            winners[k, a, b] = {s for s, x in sample.items() if x[a] > x[b]}
            w = len(winners[k, a, b])
            l = sum(x[a] < x[b] for x in sample.values())
            signs = w, len(SEEDS)-w-l, l
            ref, = (r for r in rows("paired.csv") if float(r["p"]) == p and r["metric"] == "joint_pp"
                    and (r["old"], r["new"], r["ref_old"], r["ref_new"]) == ARMS[a]+ARMS[b])
            assert signs == tuple(int(ref["seeds_"+t]) for t in ("positive", "equal", "negative"))
            results.append([p, b, a, totals[b], totals[a], *signs, f"{sign_test(w, l):.10g}",
                            f"{theory[b]:.6f}", f"{theory[a]:.6f}", f"{theory[a]-theory[b]:.6f}"])
        assert winners[k, "B0", "P0"] == winners[k, "BP", "PP"]
    assert len(winners[1, "B0", "P0"] & winners[3, "B0", "P0"]) == 4
    return results


def repack(board, fixture, parts):
    """Move one complete helper to both private frames, retaining the notice."""
    src = {0: parts[0], 1: parts[2]+parts[3], 2: parts[4]}
    assert len(parts[2]) == 233 and len(parts[3]) == 13
    helper = src[1][48:82]
    dst = {}
    for i, raw in src.items():
        n, notice = struct.unpack_from("!HH", raw, 12)
        body = raw[48:]
        after = body[34:] if i == 1 else helper + body
        dst[i] = raw[:12]+struct.pack("!HH", n+len(after)-len(body), notice)+raw[16:48]+after
        assert len(dst[i]) <= 233
    assert len(dst[1]) == 212 and src[1][-62:] == dst[1][-62:]
    for d in range(4):
        for data in (src, dst):
            pair = {i: data[i] for i in (1, 2*(d%2))}
            assert board.verify(fixture, 0, d, pair) == fixture["roots"][0]
    return tuple(map(len, dst.values()))


def swaps(board, archive):
    def rows(path):
        return csv.DictReader(io.StringIO(archive.read(path+".csv").decode("utf-8-sig")))

    fixed = json.loads(archive.read("packets/fixed_inputs.json"))
    windows = {(int(x["episode"]), int(x["receiver"][1:])): x for x in rows("windows/receiver_windows")}
    seen, frames, requests = defaultdict(set), defaultdict(dict), set()
    for event in rows("packets/events"):
        if event["board"] == "D":
            continue
        key = int(event["episode"]), board.BOARDS.index(event["board"])
        if event["event"] == "INSTALL_REQUEST":
            requests.add(key)
        if event["event"] != "RX_WIRE":
            continue
        raw = bytes.fromhex(event["bytes_hex"])
        mode = windows[key]["mode"]
        t = raw[8], int(event["b"])
        assert t not in seen[key] and board.H(raw).hex() == fixed[mode]["data_sha256"]["%d,%d" % t]
        seen[key].add(t)
        if t[0] == 0:
            frames[mode][t[1]] = raw[16:]
    assert len(windows) == 796 and set(windows) == set(seen)
    counts, affected, gaps, active = Counter(), Counter(), Counter(), 0
    for (i, d), win in windows.items():
        bits = seen[i, d]
        initial = 4*(d % 2)
        assert int(win["initial_label"]) == d % 2 and int(win["target_label"]) == 1-d % 2
        got = [(0, j) in bits for j in (2, 3)]
        assert all(got) == bool(int(win["notice_valid"])) == ((i, d) in requests)
        for wave, slot in [(0, initial), (0, 2), (0, 3), (1, 2)] + ([(1, 4-initial)] if all(got) else []):
            active += 1
            if (wave, slot) not in bits:
                gaps[i, wave, slot] += 1
        if not all(got):
            assert sum(got) == 1 and (1, 4-initial) not in bits
            counts["lacked_"+str(2+got.index(False))] += 1
            counts["old_private"] += (0, initial) in bits
            counts["next_shared"] += (1, 2) in bits
            counts["trigger"] += (0, 6) in bits
            affected[i] += 1
    assert len(requests) == 757 and sum(affected.values()) == 39
    coincidence = active, sum(gaps.values()), sum(n for n in gaps.values() if n > 1)
    assert coincidence == (3941, 112, 84) and len(affected) == 18
    assert counts == dict(lacked_2=19, lacked_3=20, old_private=38, next_shared=33, trigger=38)
    print("Swap active positions, missing, coincident", *coincidence)
    for mode, fixture in fixed.items():
        print(mode, "old inner lengths after helper relocation", repack(board, fixture, frames[mode]))
    print("Incomplete notices", sum(affected.values()), "episodes", len(affected), dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=HERE.parents[1])
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled")
    repo = args.repo.resolve()
    z9 = repo / "archives/09/design_alternatives_R27.zip"
    z10 = repo / "archives/10/BENCH1_evidence.zip"
    assert hashlib.sha256(z9.read_bytes()).hexdigest() == "b86a8c87030c83353cadc68ab5e3233dc2c40cc2e10471e3c53a2e236c700eea"
    assert hashlib.sha256(z10.read_bytes()).hexdigest() == "d9b10f494260f6759a6ffb8aaed6492ee1186b2889f65a4b87ef33778f9d2847"
    checks = repo / "additional_checks"
    sys.path[:0] = [str(z9 / "analysis/replay"), str(z10), str(checks / "id1")]
    import model
    import replay_packets
    import positions
    for name, path in (("ID 1", "radio/episodes.jsonl"), ("Diagnostic", "id1/diagnostic.jsonl")):
        cases = [r for r in positions.read_cases(checks / path) if r["run"]["stage"] == "formal"]
        counts = positions.summary(cases)["all"]
        findings = counts["active"], counts["missing"], counts["common"]
        assert findings == ((1894, 63, 40) if name == "ID 1" else (630, 10, 4))
        print(name, "active positions, missing, coincident", *findings)
    with ZipFile(z9) as sim, ZipFile(z10) as air:
        swaps(replay_packets, air)
        data = shared(model, sim, checks)
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(["p", "base", "option", "base_episodes", "option_episodes", "wins", "ties", "losses",
                  "sign_p", "base_exact_pct", "option_exact_pct", "exact_delta_pp"])
    out.writerows(data)
    print(stream.getvalue(), end="")
    assert stream.getvalue() == (HERE / "shared.csv").read_text(encoding="utf8")


if __name__ == "__main__":
    main()
