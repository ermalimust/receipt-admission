"""Recompute pooled ID 1 estimates and order gains from public data. Python 3.12."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from math import comb
from pathlib import Path
from random import Random

MODES = ('O', 'OM', 'AP')
SEED, DRAWS = 5801, 100_000


def episode(stream, plan):
    run = stream['run']
    verified, misses, affected = [0, 0], 0, 0
    movers = []
    required = {2, 3} if len(bytes.fromhex(plan['frames'][0][1])) > 233 else {2}
    for i in range(4):
        owners = plan['assigned'][(i + run['rotation']) % 4]
        events = stream['events'][str(i)]['rows']
        expected = [set(owners) & set(sel) for sel in plan['selected']]
        passed = [[r[3] for r in events if r[0] == 'VERIFY_END' and r[2] == wave and r[4] == 0]
                  for wave in (0, 1)]
        for wave in (0, 1):
            ok = passed[wave]
            assert len(ok) == len(set(ok)) and set(ok) <= expected[wave]
            verified[wave] += len(ok)
        moving, = {d in plan['changed'] for d in owners}
        if moving:
            movers.append(i)
            heard = {r[3] for r in events if r[0] == 'RX_WIRE' and r[3] in (2, 3)
                     and len(r[5]) > 10 and bytes.fromhex(r[5])[8] == 0}
            valid = any(r[0] == 'NOTICE_RX_VALID' for r in events)
            assert valid == (required <= heard) == any(r[0] == 'MASK_NEW_WINDOW_OBSERVED' for r in events)
            if not valid:
                assert not any(passed)
                misses += 1
                affected += len(expected[1])
    assert len(movers) == 2
    due = list(map(len, plan['selected']))
    return dict(old=verified[0], new=verified[1], both=sum(verified), due=sum(due),
                complete=int(verified == due), movers=tuple(movers), missed=misses,
                new_misses_after_gap=affected)


def read_series(file, plans, count):
    blocks = defaultdict(dict)
    with file.open(encoding='utf8') as stream:
        for line in stream:
            event = json.loads(line)
            run = event['run']
            if run['stage'] != 'formal':
                continue
            b, mode = run['block'], run['mode']
            assert mode not in blocks[b]
            blocks[b][mode] = episode(event, plans[mode])
    assert sorted(blocks) == list(range(1, count + 1))
    for b in blocks.values():
        assert set(b) == set(MODES) and len({r['movers'] for r in b.values()}) == 1
    return [blocks[i] for i in sorted(blocks)]


def paired_binary(rows, a, b, field):
    """Two-sided exact McNemar test. Each pair is one block."""
    x = sum(bool(r[a][field]) and not r[b][field] for r in rows)
    y = sum(bool(r[b][field]) and not r[a][field] for r in rows)
    n = x + y
    p = min(1, 2 * sum(comb(n, i) for i in range(min(x, y) + 1)) / 2**n)
    return dict(first_only=x, second_only=y, exact_p=p)


def summarize(rows):
    totals = {}
    for mode in MODES:
        t = {k: sum(r[mode][k] for r in rows)
             for k in ('old', 'new', 'both', 'due', 'complete', 'missed', 'new_misses_after_gap')}
        t['moving_radios'] = 2 * len(rows)
        t['verified_pct'] = 100 * t['both'] / t['due']
        totals[mode] = t
    tests = {a + '_vs_' + b: {k: paired_binary(rows, a, b, k) for k in ('complete', 'missed')}
             for a, b in combinations(MODES, 2)}
    return dict(counts=totals, matched=tests)


def radio_cost(plan):
    """Two waves, separate radios for 16 owners, one ACK per scheduled mover."""
    heard = 0
    for frames, labels, trigger in zip(plan['frames'], (plan['initial'], plan['requested']), plan['triggers']):
        sizes = [len(bytes.fromhex(f)) for f in frames]
        ad = [size + 16 * ((size + 232) // 233) for size in sizes]
        assert len(labels) == 16 and len(bytes.fromhex(trigger)) == 26
        heard += sum(ad[2 * label] + ad[1] + 26 for label in labels)
    ack = len(plan['changed']) * 3 * 4.8 * 0.004 * (46 + 12)
    positions = 16 * 2 * 5
    return dict(packet=3 * 5.2 * 0.004 * (heard + 12 * positions) + ack,
                fixed=3 * 5.2 * 1.10 * positions + ack)


def statistics(rows, costs, stratified):
    # Preserve all three runs whenever a block is selected.
    blocks = [tuple(r[m][k] for k in ('both', 'new') for m in MODES) for r in rows]
    rng = Random(SEED)
    original, diagnostic = blocks[:24], blocks[24:]
    ratios = [[], []]
    gaps = [[], []]
    for _ in range(DRAWS):
        if stratified:
            sample = rng.choices(original, k=24) + rng.choices(diagnostic, k=8)
        else:
            sample = rng.choices(blocks, k=32)
        o, om, ap, new_o, new_om, new_ap = map(sum, zip(*sample))
        ratios[0].append(o / ap)
        ratios[1].append(om / ap)
        gaps[0].append((new_ap - new_o) / 32)
        gaps[1].append((new_ap - new_om) / 32)
    for values in gaps + ratios:
        values.sort()
    lo, hi = DRAWS // 40 - 1, 39 * DRAWS // 40 - 1
    total = {m: sum(r[m]['both'] for r in rows) for m in MODES}
    results = {}
    for i, other in enumerate(('O', 'OM')):
        gap = sum(r['AP']['new'] - r[other]['new'] for r in rows) / len(rows)
        outcome = dict(next_gain=[gap, gaps[i][lo], gaps[i][hi]])
        for model in ('packet', 'fixed'):
            c = costs['AP'][model] / costs[other][model]
            # The reduction decreases as the comparator-to-AP success ratio rises.
            outcome[model + '_reduction_pct'] = [
                100 * (1 - c * x) for x in (total[other] / total['AP'], ratios[i][hi], ratios[i][lo])]
        results['AP_vs_' + other] = outcome
    return results


def permutation_check(base):
    cells = defaultdict(dict)
    with (base / 'experiments/service.csv').open(encoding='utf8', newline='') as file:
        for row in csv.DictReader(file):
            if (row['A'], row['B'], row['policy']) == ('135', '235', 'allow'):
                table = cells[row['M'] + row['layout']]
                draw = int(row['draw'])
                assert draw not in table
                table[draw] = int(row['OM']), int(row['AP'])
    assert set(cells) == {'16P', '16H', '16S', '32P'}
    results = {}
    for key, records in sorted(cells.items()):
        assert sorted(records) == list(range(1, 2049))
        om, ap = map(sum, zip(*records.values()))
        gaps = Counter(b - a for a, b in records.values())
        if key == '32P':
            assert set(records.values()) == {(12, 14)}
        else:
            assert (om, ap) == (17968, 19131) and gaps == {0: 887, 1: 1159, 2: 2}
        results[key] = dict(OM=om, AP=ap, gap_counts=dict(sorted(gaps.items())),
                            gain_pct=100 * (ap - om) / om, ties_pct=100 * gaps[0] / 2048,
                            mean_of_percentages=sum(100 * (b - a) / a for a, b in records.values()) / 2048)
    return results


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parents[1])
    base = parser.parse_args().base
    plans = json.loads((base / 'radio/witness.json').read_text(encoding='utf8'))
    first = read_series(base / 'radio/episodes.jsonl', plans, 24)
    later = read_series(base / 'id1/diagnostic.jsonl', plans, 8)
    pooled = first + later
    report = dict(original=summarize(first), diagnostic=summarize(later), pooled=summarize(pooled))
    t = report['pooled']['counts']
    assert [t[m]['both'] for m in MODES] == [534, 558, 638]
    assert [t[m]['missed'] for m in MODES] == [5, 8, 5]
    assert report['diagnostic']['matched']['O_vs_AP']['complete']['exact_p'] == 0.125
    costs = {m: radio_cost(plans[m]) for m in MODES}
    report['projected_uJ_per_success'] = {
        m: {k: 32 * c / t[m]['both'] for k, c in costs[m].items()} for m in MODES}
    report['blocks32'] = statistics(pooled, costs, False)
    report['stratified24_8'] = statistics(pooled, costs, True)
    report['orders'] = permutation_check(base)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
