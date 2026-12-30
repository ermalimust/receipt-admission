"""Independent admission, order and energy checks. No radio or network access."""
import argparse
from collections import Counter
import csv
from itertools import combinations, product
import json
from pathlib import Path
import random
from zipfile import ZipFile


def ancestors(positions, leaves):
    """Strict ancestors in a complete binary tree with heap indexing."""
    return {(leaves + i) >> level for i in positions
            for level in range(1, leaves.bit_length())}


def pack(left, right, notice):
    """Minimize AP bytes for these two sets of required helper indices."""
    a, b, overlap = len(left), len(right), len(left & right)
    assert a > 0
    best = None
    for common, private0, private1 in product(
            range(overlap + 1), range(a - overlap + 1), range(b - overlap + 1)):
        # The shared body carries the notice, context prefix and shared helpers.
        fixed = 6 + notice + 34 * (common + private0 + private1)
        for prefix in range(1, 136):
            suffix = 0 if prefix == 135 else 6 + 135 - prefix
            bodies = (34 * (a - common - private0) + suffix,
                      fixed + prefix,
                      34 * (b - common - private1) + suffix if b else 0)
            if max(bodies) <= 235:
                size = sum(n + 16 for n in bodies if n)
                option = (size, bodies)
                if best is None or option < best:
                    best = option
    assert best is not None
    return best


def reply_limit():
    """S22 uniform allowances. One reporting opportunity per moving owner."""
    labels = [(i // 2) % 2 for i in range(32)]
    old = [ancestors([i for i in range(8) if labels[i] == j], 8) for j in (0, 1)]
    old_ms, next_ms = (8 - 1) + 25, (128 - 1) + 25
    eligible = [j for j in (0, 1) if 600 + 100 * j + next_ms <= 800]
    assert eligible == [0]
    moves = sum(j not in eligible for j in labels)
    assert 8 < moves == 16
    # All old label-1 owners wait until 325 ms. The old deadlines are 300 and 400 ms.
    assert 200 + old_ms <= 300 and 325 + old_ms <= 400
    assert 5 + 1.25 * moves == 25
    last_end_ms = 305 + (moves - 1) * 1.25 + (46 + 16 + 11) * 8 / 1000
    assert last_end_ms <= 325
    notice = min(60 + 2 * (len(labels) // 8), 61 + moves)
    old_bytes, old_bodies = pack(*old, notice)
    uploads, replies = 85 * (8 + len(labels)), 46 * moves
    assert (notice, old_bytes, old_bodies) == (68, 583, (150, 235, 150))

    # All next owners hear only one private body and the shared body.
    limit = (2 * 235 - 135 - 6) // 34
    # At level j, each ancestor covers at most 2**j distinct selected leaves.
    min_five = sum((5 + (1 << j) - 1) >> j for j in range(1, 8))
    assert limit == 9 < min_five == 10
    result = dict(old_bodies=old_bodies, old_bytes=old_bytes, uploads=uploads,
                  movers=moves, notice=notice, replies=replies, last_end_ms=last_end_ms,
                  uniform_finish_ms=[600 + next_ms, 700 + next_ms],
                  U8_feasible=False, U16={})
    for geometry, count, cost in (('prefix', 24, 5164), ('seeded_random', 1, 5204)):
        pos = list(range(128))
        if geometry == 'seeded_random':
            random.Random(20261114).shuffle(pos)
        candidates = []
        for ids in combinations(range(32), 4):
            nodes = ancestors([pos[i] for i in ids], 128)
            if len(nodes) <= limit:
                size, bodies = pack(nodes, set(), 0)
                candidates.append((size, ids, bodies, len(nodes)))
        size, ids, bodies, h = min(candidates)
        total = uploads + replies + old_bytes + size
        assert (len(candidates), total) == (count, cost)
        result['U16'][geometry] = dict(admitted=len(ids), feasible_quartets=count,
                                      owners=ids, positions=[pos[i] for i in ids],
                                      helpers=h, next_bodies=bodies, next_bytes=size,
                                      total_application_bytes=total)
    return result


def records(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream)


def orders(base):
    results = {}
    values = [x for x in records(base / 'experiments/service.csv')
              if (x['A'], x['B'], x['policy']) == ('135', '235', 'allow')]
    for n, layout in ((16, 'P'), (16, 'H'), (16, 'S'), (32, 'P')):
        rows = [x for x in values if (x['M'], x['layout']) == (str(n), layout)]
        assert sorted(int(x['draw']) for x in rows) == list(range(1, 2049))
        gaps = Counter(int(x['AP']) - int(x['OM']) for x in rows)
        om, ap = (sum(int(x[k]) for x in rows) for k in ('OM', 'AP'))
        if n == 16:
            assert gaps == {0: 887, 1: 1159, 2: 2} and (om, ap) == (17968, 19131)
        else:
            assert all((x['OM'], x['AP']) == ('12', '14') for x in rows)
        results[f'{n}_{layout}'] = dict(
            OM=om, AP=ap, differences=dict(sorted(gaps.items())),
            mean_gap=(ap - om) / len(rows), tie_pct=100 * gaps[0] / len(rows),
            gain_pct=100 * (ap - om) / om)
    return results


def grouped_outcomes(base, plans):
    """Count radio-wave groups independently of the number of hosted owners."""
    result = {}
    for mode, p in plans.items():
        due = [[len(set(group) & set(wave)) for group in p['assigned']]
               for wave in p['selected']]
        assert max(map(max, due)) == 4
        result[mode] = dict(registered=list(map(len, p['assigned'])),
                            admissions=due, active=[0, 0], incomplete=[0, 0],
                            missed_receipts=[0, 0])
    with (base / 'radio/episodes.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            episode = json.loads(line)
            run = episode['run']
            if run['stage'] != 'formal':
                continue
            mode = run['mode']
            p, counts = plans[mode], result[mode]
            for board in range(4):
                ids = set(p['assigned'][(board + run['rotation']) % 4])
                logs = episode['events'][str(board)]['rows']
                for wave in (0, 1):
                    expected = ids & set(p['selected'][wave])
                    passed = [r[3] for r in logs
                              if r[0] == 'VERIFY_END' and r[2] == wave and r[4] == 0]
                    assert len(passed) == len(set(passed)) and set(passed) <= expected
                    missed = len(expected) - len(passed)
                    assert missed in (0, len(expected))
                    counts['active'][wave] += bool(expected)
                    counts['incomplete'][wave] += bool(missed)
                    counts['missed_receipts'][wave] += missed
    for mode, count in zip(('O', 'OM', 'AP'), (10, 17, 8)):
        assert result[mode]['active'][1] == 96 and result[mode]['incomplete'][1] == count
    return result


def energy(base):
    """Apply grouped two-wave verification fractions to a 16-radio scenario."""
    rows = [x for x in records(base / 'radio/by_episode.csv') if x['stage'] == 'formal']
    plans = json.loads((base / 'radio/witness.json').read_text(encoding='utf-8'))
    assert len(rows) == 72
    groups = grouped_outcomes(base, plans)
    checks, costs = {}, {}
    for mode, expected in zip(('O', 'OM', 'AP'), ((390, 432, 6), (410, 480, 8), (482, 528, 6))):
        runs = [x for x in rows if x['mode'] == mode]
        p = plans[mode]
        assert len(runs) == 24
        successes = sum(int(x['old']) + int(x['next']) for x in runs)
        due = sum(int(x['old_due']) + int(x['next_due']) for x in runs)
        assert (successes, due, max(map(len, p['assigned']))) == expected
        assert due == len(runs) * sum(map(len, p['selected']))
        assert due - successes == sum(groups[mode]['missed_receipts'])
        # Reconstruct the modeled advertisement length without copies. The
        # envelope is already present. Each nonempty fragment adds 16 bytes.
        heard = 0
        for frames, labels, trigger in zip(p['frames'], (p['initial'], p['requested']), p['triggers']):
            sizes = [len(bytes.fromhex(f)) for f in frames]
            ad = [size + 16 * ((size + 232) // 233) for size in sizes]
            assert len(labels) == 16 and len(bytes.fromhex(trigger)) == 26
            heard += sum(ad[2 * label] + ad[1] + 26 for label in labels)
        ack = len(p['changed']) * 3 * 4.8 * 0.004 * (46 + 12)
        positions = 16 * 2 * 5
        rx_packet = 3 * 5.2 * 0.004 * (heard + 12 * positions)
        rx_fixed = 3 * 5.2 * 1.10 * positions
        costs[mode] = [rx_packet + ack, rx_fixed + ack]
        checks[mode] = dict(verified=successes, due=due, rate_pct=100 * successes / due,
                            per_admission_uJ=[x * len(runs) / due for x in costs[mode]],
                            per_verification_uJ=[x * len(runs) / successes for x in costs[mode]])
    benefit = {}
    for other in ('O', 'OM'):
        benefit[other] = [100 * (1 - a / b) for a, b in zip(
            checks['AP']['per_verification_uJ'], checks[other]['per_verification_uJ'])]
    assert [round(x, 2) for v in benefit.values() for x in v] == [19.44, 18.89, 14.46, 14.73]
    # Resample whole blocks. Only the transferred completion fractions vary.
    blocks = [{} for _ in range(24)]
    for r in rows:
        blocks[int(r['block']) - 1][r['mode']] = int(r['old']) + int(r['next'])
    rng = random.Random(5801)
    ratios = {'O': [], 'OM': []}
    for _ in range(100000):
        sample = rng.choices(blocks, k=24)
        ap = sum(x['AP'] for x in sample)
        for m in ratios:
            ratios[m].append(sum(x[m] for x in sample) / ap)
    ci = {}
    for other in ratios:
        ci[other] = []
        for a, b in zip(costs['AP'], costs[other]):
            estimates = sorted(100 * (1 - x * a / b) for x in ratios[other])
            ci[other].append([estimates[2499], estimates[97499]])
    # Diagnostic sensitivity, separate cohort and new logging, same packet layouts.
    trace=json.loads((base/'id1/results.json').read_text(encoding='utf8'))['diagnostic_formal']
    alt={}
    for m in ('O','OM','AP'):
        assert trace[m]['admitted']*3==checks[m]['due']
        alt[m]=[q*8/trace[m]['verified'] for q in costs[m]]
    reductions={m:[100*(1-x/y) for x,y in zip(alt['AP'],alt[m])] for m in ('O','OM')}
    assert [round(x,2)for m in ('O','OM')for x in reductions[m]]==[8.10,7.47,4.60,4.90]
    return dict(groups=groups, model_order=['packet', 'fixed'], scenarios=checks, reduction_pct=benefit,
                paired_interval95_pct=ci,diagnostic_per_verification_uJ=alt,diagnostic_reduction_pct=reductions)


def source_checks(repo):
    """Cross-check the baseline settings and published companion data."""
    with ZipFile(repo / 'archives/03/evidence-03-01.zip') as z:
        for layout in ('prefix', 'seeded_random'):
            name, = [n for n in z.namelist() if n.endswith('/N128_' + layout + '_uniform.json')]
            ref = json.loads(z.read(name))
            c = ref['condition']['definition']
            assert [c[k] for k in ('M', 'N', 'old_count', 'B', 'U', 'seed')] == [
                32, 128, 8, 235, 8, 20261114]
            assert ref['diagnostic']['allowances_ms'] == {'8': 32, '128': 152}
            assert ref['status'] == 'CERTIFIED_FAMILY_INFEASIBLE'
    with ZipFile(repo / 'archives/09/design_alternatives_R27.zip') as z:
        data = z.read('analysis/scope/old.csv').decode('utf-8-sig').splitlines()
        matrix = list(csv.DictReader(data))
    common = set.intersection(*({x['id'] for x in matrix if x['family'] == m and x['keep8']}
                                for m in ('O', 'OM', 'AP')))
    inputs = [x for x in matrix if x['family'] == 'AP' and x['id'] in common]
    assert common == {x['id'] for x in matrix if x['family'] == 'AP' and x['keep32']}
    totals = [sum(int(x[k]) for x in inputs) for k in ('keep8', 'allow8', 'keep32', 'allow32')]
    assert len(inputs) == 21 and totals == [167, 202, 167, 184]
    fit = sorted(int(x['id']) for x in inputs if int(x['max_changes32']) > 0)
    assert fit == [1, 13, 25, 37, 39, 41]
    improved = sorted(int(x['id']) for x in inputs if int(x['allow32']) > int(x['keep32']))
    assert improved == [1, 25, 37, 41]
    row, = [x for x in records(repo / 'companion/periodic_check/contrasts.csv')
            if (x['contrast'], x['fit_s'], x['method']) == ('P-S', '2', 'adjusted')]
    contrast = {k: round(float(row[k]), 2) for k in ('difference', 'lo95', 'hi95', 'lo975', 'hi975')}
    assert list(contrast.values()) == [2.05, 0.21, 4.10, -0.03, 4.41]
    return dict(old8_keep_allow=totals[:2], old32_keep_allow=totals[2:], notice_fits=fit,
                improved=improved, adjusted_copy_uC_per_verification=contrast)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--repo', type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Run with Python assertions enabled')
    output = dict(reply_limit=reply_limit(), order_counts=orders(args.base), id1=energy(args.base))
    if args.repo:
        output['archive_checks'] = source_checks(args.repo)
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
