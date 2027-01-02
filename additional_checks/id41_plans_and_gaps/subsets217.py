"""ID 41, 217-byte frame bodies: test both directions of recipient containment.

Run with Python 3.10+ from a full checkout. The default check uses the
standard library and does not execute archive code. Optional --wire also
rebuilds the alternative OM frames and verifies the 18 receipts using the
published native decoder. See additional_checks/README.md for dependencies.
All results concern offline feasibility. No trial outcomes are replaced.
"""
from argparse import ArgumentParser
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import sys

BODY, HEADER, CONTEXT, PIECE, HELPER = 217, 16, 135, 6, 34
LIMIT, REPLY = 8, 46
OM_MODES = ("MM", "MO", "OM", "OO")
ARCHIVE9 = "b86a8c87030c83353cadc68ab5e3233dc2c40cc2e10471e3c53a2e236c700eea"


def inputs(repo):
    archive = repo / "archives/09/design_alternatives_R27.zip"
    assert sha256(archive.read_bytes()).hexdigest() == ARCHIVE9
    with ZipFile(archive) as z:
        item = json.loads(z.read("analysis/replay/revision/proof_engine/network_cell41_migrate.json"))
    positions = item["fixture"]["next_positions"]
    initial = item["fixture"]["initial"]
    data = json.loads((repo / "additional_checks/boundary217/schedule.json").read_bytes())
    om, ap = data["OM"], data["AP"]
    assert sorted(positions) == list(range(32))
    assert om["initial"] == ap["initial"] == initial == [0, 0, 1, 1] * 8
    assert om["groups"][0] == ap["groups"][0] == [[0, 1, 4, 5], [2, 3, 6, 7]]
    assert om["selected"][0] == ap["selected"][0] == list(range(8))
    assert om["assigned"] == ap["assigned"]
    assert sorted(sum(om["assigned"], [])) == list(range(32))
    assert om["score"] == [10, 1300] and ap["score"] == [12, 1396]
    return positions, initial, om, ap


@lru_cache(None)
def helpers(n, leaves, mode):
    """Positive indices denote hashes and negative parent indices denote parity."""
    active = {n + leaf for leaf in leaves}
    result = set(active) if mode == "O" and len(active) > 1 else set()
    while active and active != {1}:
        parents = {i // 2 for i in active}
        for node in parents:
            children = {2 * node, 2 * node + 1}
            if mode == "A" or (mode == "M" and children <= active):
                result.add(-node)
            else:
                result.update(children - active)
        active = parents
    return frozenset(result)


@lru_cache(None)
def packing(a, b, shared, notice):
    """Find a minimum-byte placement or return None. Counts exclude headers."""
    if max(a, b) * HELPER + CONTEXT + PIECE > 2 * BODY:
        return None
    if (a + b - shared) * HELPER + CONTEXT + PIECE + notice > 3 * BODY:
        return None
    best = None
    for common, left, right in product(range(shared + 1), range(a - shared + 1),
                                        range(b - shared + 1)):
        for x in range(CONTEXT + 1):
            center = notice + HELPER * (common + left + right) + (PIECE + x if x else 0)
            suffix = CONTEXT - x + PIECE if x < CONTEXT else 0
            first = HELPER * (a - common - left) + suffix if a else 0
            last = HELPER * (b - common - right) + suffix if b else 0
            if max(first, center, last) <= BODY:
                cost = sum(v + HEADER for v in (first, center, last) if v)
                option = (cost, common, left, right, x)
                if best is None or option < best:
                    best = option
    return best


def fit(groups, n, modes, notice=0):
    a, b = [helpers(n, tuple(g), t) for g, t in zip(groups, modes)]
    return packing(len(a), len(b), len(a & b), notice)


def forward(positions, ten):
    """Allow all labels, even those exceeding the change budget."""
    paths = [sum(1 << ((32 + p) >> h) for h in range(1, 6)) for p in positions]
    checked = pairs = feasible = 0
    for extras in combinations(sorted(set(range(32)) - ten), 2):
        pairs += 1
        members = sorted(ten.union(extras))
        # The AP helpers for a cohort are its occupied internal nodes.
        masks = [0] * (1 << len(members))
        for i in range(1, len(masks)):
            bit = i & -i
            masks[i] = masks[i ^ bit] | paths[members[bit.bit_length() - 1]]
        for i, a in enumerate(masks):
            b = masks[(len(masks) - 1) ^ i]
            checked += 1
            if packing(a.bit_count(), b.bit_count(), (a & b).bit_count(), 0):
                feasible += 1
    assert (pairs, checked, feasible) == (231, 946176, 0)
    return {"extensions": pairs, "splits": checked, "feasible_splits": feasible}


def reverse(positions, initial, om, twelve):
    """Enumerate 66 owner sets, both labels, both generators and old-wave costs."""
    old_groups = om["groups"][0]
    old = {}
    for moves in range(LIMIT + 1):
        notice = min(68, 61 + moves) if moves else 0
        options = [(fit(old_groups, 8, modes, notice), modes) for modes in OM_MODES]
        old[moves] = min((p for p in options if p[0]), default=None)
    tested = splits = 0
    solutions = {}
    for owners in combinations(sorted(twelve), 10):
        tested += 1
        for labels in product((0, 1), repeat=10):
            splits += 1
            changes = [i for i, label in zip(owners, labels) if label != initial[i]]
            u = len(changes)
            if u > LIMIT or old[u] is None:
                continue
            groups = [[i for i, label in zip(owners, labels) if label == j] for j in (0, 1)]
            leaves = [tuple(positions[i] for i in group) for group in groups]
            for modes in OM_MODES:
                nxt = fit(leaves, 32, modes)
                if not nxt:
                    continue
                prev, first = old[u]
                cost = prev[0] + nxt[0] + REPLY * u
                if owners not in solutions or cost < solutions[owners]["bytes"]:
                    solutions[owners] = dict(bytes=cost, groups=groups, changed=changes,
                                             modes=[first, modes], packing=[prev, nxt])
    assert (tested, splits) == (66, 67584)
    assert len(solutions) == 6
    tied = [v for v in solutions.values() if v["bytes"] == om["score"][1]]
    assert min(v["bytes"] for v in solutions.values()) == om["score"][1]
    assert len(tied) == 1
    return {"subsets": tested, "splits": splits, "feasible_subsets": len(solutions),
            "minimum_byte_subsets": len(tied)}, tied[0]


def verify_wire(repo, om, candidate):
    """Regenerate and decode the offline alternative under complete delivery."""
    sys.path.insert(0, str(repo / "additional_checks/boundary217"))
    import plan
    assert Path(plan.__file__).resolve() == repo / "additional_checks/boundary217/plan.py"
    with TemporaryDirectory() as tmp:
        model, verifier, fixture, contexts = plan.open_input(repo, Path(tmp))
        waves = fixture["publisher_state"]["waves"]
        roots = [bytes.fromhex(w["checkpoint_root_hex"]) for w in waves]
        wire = verifier.wire
        notice = wire.proposal(om["initial"], om["requested"], roots[1])
        queries = {(q["epoch"], q["device"]): q for q in fixture["owned_queries"]}
        checked = []
        for e, groups in enumerate((om["groups"][0], candidate["groups"])):
            leaves = [[fixture["next_positions"][i] if e else i for i in g] for g in groups]
            modes = candidate["modes"][e]
            a, b = [plan.base.make_helpers(waves[e], g, plan.MODES[t]) for g, t in zip(leaves, modes)]
            for values, group, mode in zip((a, b), leaves, modes):
                expected = helpers(waves[e]["n"], tuple(group), mode)
                assert {0x8000 - k if k < 0 else k for k in expected} == set(values)
            cost, c, l, r, x = candidate["packing"][e]
            frames = plan.place(wire, contexts[e], b"" if e else notice, e, a, b,
                                set(a) & set(b), c, l, r, x)
            assert list(map(len, frames)) == om["frame_lengths"][e]
            assert sum(map(len, frames)) == cost
            packets = plan.base.segments(model, frames, e)
            count = 0
            for j, group in enumerate(groups):
                received = plan.base.listen(model, packets, j, e)
                for i in group:
                    advertised = roots[1] if e and i in candidate["changed"] else None
                    assert verifier.verify(queries[e, i], received, advertised)["valid"]
                    count += 1
            checked.append(count)
        assert checked == [8, 10]
        return checked


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--wire", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled.")
    repo = args.repo.resolve()
    positions, initial, om, ap = inputs(repo)
    ten, twelve = set(om["selected"][1]), set(ap["selected"][1])
    assert (len(ten), len(twelve), len(ten & twelve)) == (10, 12, 4)
    result = {"tested_new_overlap": len(ten & twelve), "forward": forward(positions, ten)}
    result["reverse"], candidate = reverse(positions, initial, om, twelve)
    assert candidate["groups"] == [[4, 13, 24, 25, 26, 28], [10, 27, 30, 31]]
    assert candidate["modes"] == ["MM", "MM"]
    assert candidate["changed"] == om["changed"] == [26]
    assert candidate["packing"] == [(589, 1, 0, 0, 115), (665, 1, 1, 0, 135)]
    assert all(set(g) <= set(h) for g, h in zip(candidate["groups"], ap["groups"][1]))
    assert all(om["requested"][i] == j for j, g in enumerate(candidate["groups"]) for i in g)
    assert all(len({om["requested"][i] for i in col}) == 1 for col in om["assigned"])
    candidate["omitted"] = sorted(twelve - set(sum(candidate["groups"], [])))
    assert candidate["omitted"] == [1, 20]
    result["offline_OM"] = candidate
    if args.wire:
        result["wire_verified_old_new"] = verify_wire(repo, om, candidate)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
