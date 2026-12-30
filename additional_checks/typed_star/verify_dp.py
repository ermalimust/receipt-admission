"""Check three-group O and OM maxima, costs, exclusions and certificates by tree DP."""
import argparse
from collections import Counter
import csv
from functools import cache
from itertools import product
import json
from pathlib import Path
import sys

LAYOUTS = ('pairs', 'cyclic', 'skew')
ORDERS = ('P', 'B', 'R')
FORMATS = ('O', 'OM')
BUDGETS = (201, 217, 235)
UPLOAD = (8 + 12) * 85


def notice(u):
    return 0 if u == 0 else 60 + min(1 + u, 2 + 3)


@cache
def local(left, right, mix, leaf_pair):
    """The two child hashes and the parent parity are distinct typed items."""
    # A child hash is needed on the opposite singleton branch. At the
    # bottom level it can also be a selected leaf hash for an ordinary group.
    need_left = (right & ~left) | (left & ~mix if leaf_pair else 0)
    need_right = (left & ~right) | (right & ~mix if leaf_pair else 0)
    parity = left & right & mix
    return tuple((need_left, need_right, parity).count(mask) for mask in range(1, 8))


def roots(positions, mix, old=None):
    """Fix which groups use mixed generation in this wave.

    A singleton ordinary proof is identical to a singleton mixed proof.
    Therefore ordinary generation here includes owned leaves and requires
    at least two owners. A mixed singleton is legal under either format.
    """
    labels = dict(zip(positions, zip(*(v.profile(k) for k in LAYOUTS))))

    def subtree(start, size, depth):
        # Key = groups present, groups with >=2 owners, count, signature.
        # Value = minimum changes separately for each of three label layouts.
        if size == 1:
            states = {} if old is not None else {(0, 0, 0, v.ZERO): (0, 0, 0)}
            if start in labels:
                z = labels[start]
                for g in ([z[old]] if old is not None else range(3)):
                    states[1 << g, 0, 1, v.ZERO] = tuple(int(j != g) for j in z)
            return states
        half = size // 2
        left = subtree(start, half, depth + 1)
        right = subtree(start + half, half, depth + 1)
        states = {}
        for (l, a, q, x), u in left.items():
            for (r, b, h, y), w in right.items():
                add = local(l, r, mix, size == 2)
                sig = tuple(i + j + k for i, j, k in zip(x, y, add))
                # Mixed counts active strict ancestors. Ordinary including
                # owned leaves counts one more. Each remaining level adds
                # at least one item to every currently active group.
                if max(v.inc(sig)) + depth > (2 * max(BUDGETS) - 141) // 34:
                    continue
                key = l | r, a | b | (l & r), q + h, sig
                changes = tuple(i + j for i, j in zip(u, w))
                if key in states:
                    changes = tuple(map(min, changes, states[key]))
                states[key] = changes
        return states

    for (active, multi, q, sig), u in subtree(0, 32 if old is None else 8, 0).items():
        if active & ~mix & ~multi:
            continue  # The owned-leaf rule would overcharge a singleton.
        yield 'OM', active, q, sig, u
        if not (multi & mix):
            yield 'O', active, q, sig, u


def old_costs():
    best = {}
    for j, mix in product(range(3), range(8)):
        for family, active, q, sig, u in roots(range(8), mix, j):
            assert active == 7 and q == 8 and u[j] == 0
            for budget, moves in product(BUDGETS, range(9)):
                cost = v.cost(sig, budget, notice(moves))
                if cost is not None:
                    key = family, j, budget, moves
                    best[key] = min(cost, best.get(key, cost))
    return best


def optimize(order, previous):
    candidates = {}
    for mix in range(8):
        for family, active, q, sig, moves in roots(v.order(order), mix):
            key = family, active, q, sig
            if key in candidates:
                moves = tuple(map(min, moves, candidates[key]))
            candidates[key] = moves
    best = {}
    for (family, active, q, sig), moves in sorted(candidates.items(), key=lambda x: -x[0][2]):
        # Any positive service needs all distinct helpers, the context,
        # its descriptor and at least one envelope.
        lower = 34 * sum(sig) + 135 + 6 + 16 if q else 0
        for j, u in enumerate(moves):
            for budget in BUDGETS:
                old = previous.get((family, j, budget, u))
                if old is None:  # Includes u above the eight-slot limit.
                    continue
                fixed = UPLOAD + 46 * u + old
                for required in ([0, 1] if active == 7 else [0]):
                    for policy in (['allow'] if u else ['keep', 'allow']):
                        key = family, order, LAYOUTS[j], budget, required, policy
                        if key in best and (-q, fixed + lower, u) >= best[key]:
                            continue
                        cost = v.cost(sig, budget, 0)
                        if cost is not None:
                            score = -q, fixed + cost, u
                            best[key] = min(score, best.get(key, score))
    return best


def verify_wave(plan, family, positions, assigned, leaves, budget, fee):
    """Reconstruct demand by individual owner paths, independently of the DP."""
    rules = plan['generator']
    assert len(rules) == 3 and set(rules) <= set(family)
    prefix = plan['prefix']
    assert 1 <= prefix <= 135
    common = set(plan['common'])
    assert len(common) == len(plan['common']) and len(plan['private']) == 3
    bodies = [6 + fee + prefix + 34 * len(common)]
    masks = Counter()
    for g, rule in enumerate(rules):
        members = {leaves + x for x, j in zip(positions, assigned, strict=True) if j == g}
        paths = {x >> d for x in members for d in range(leaves.bit_length())}
        need = set(members) if rule == 'O' and len(members) > 1 else set()
        for x in members:
            while x > 1:
                if (x ^ 1) not in paths:
                    need.add(x ^ 1)
                elif rule == 'M':
                    need.add(0x8000 + (x >> 1))
                x >>= 1
        for x in need:
            masks[x] |= 1 << g
        assert sorted(need - common) == sorted(plan['private'][g])
        tail = 141 - prefix if prefix < 135 and members else 0
        bodies.append(tail + 34 * len(need - common))
    frequencies = Counter(masks.values())
    sig = tuple(frequencies[g] for g in range(1, 8))
    assert common <= masks.keys() and list(sig) == plan['signature']
    assert bodies == plan['bodies'] and max(bodies) <= budget
    assert sum(16 + n for n in bodies if n) == plan['size'] == v.cost(sig, budget, fee)
    return plan['size']


def compare(source, scores):
    proofs = json.loads((source / 'certificates.json').read_text(encoding='utf8'))
    certificates = {tuple(p['key']): p for p in proofs}
    assert len(proofs) == len(certificates) and set(certificates) == set(scores)
    keys = set(product(FORMATS, ORDERS, LAYOUTS, BUDGETS, (0, 1), ('keep', 'allow')))
    with (source / 'typed.csv').open(encoding='utf8', newline='') as stream:
        for row in csv.DictReader(stream):
            family, order, layout = row['format'], row['order'], row['layout']
            budget, req, policy = int(row['body']), int(row['require_all']), row['policy']
            key = family, order, layout, budget, req, policy
            keys.remove(key)
            if key not in scores:
                assert all(not row[k] for k in ('q', 'total_bytes', 'changes', 'assignment', 'old', 'new')), key
                continue
            p = certificates[key]
            assert p['assignment'] == row['assignment'] and set(p['assignment']) <= set('-012')
            y = tuple(-1 if j == '-' else int(j) for j in p['assignment'])
            z = v.profile(layout)
            q = sum(g >= 0 for g in y)
            u = sum(i >= 0 and i != j for i, j in zip(y, z, strict=True))
            assert u <= 8 and (not u or policy == 'allow') and (not req or {0, 1, 2} <= set(y))
            assert row['old'] == p['old']['generator'] and row['new'] == p['new']['generator']
            old = verify_wave(p['old'], family, range(8), z[:8], 8, budget, notice(u))
            new = verify_wave(p['new'], family, v.order(order), y, 32, budget, 0)
            total = UPLOAD + 46 * u + old + new
            assert q == p['q'] == int(row['q']) and total == p['total'] == int(row['total_bytes'])
            assert u == p['changes'] == int(row['changes'])
            assert scores[key] == (-q, total, u), (key, scores[key], (-q, total, u))
    assert not keys
    print(f'All 216 cases matched. {len(scores)} optimal certificates and {216-len(scores)} exclusions.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parents[1])
    base = parser.parse_args().base
    sys.path.insert(0, str(base / 'experiments'))
    import verify_star as v

    previous = old_costs()
    all_scores = {}
    for name in ORDERS:
        scores = optimize(name, previous)
        print(name, len(scores), 'feasible settings out of 72', flush=True)
        all_scores.update(scores)
    compare(base / 'typed_star', all_scores)
