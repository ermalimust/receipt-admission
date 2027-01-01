"""Secondary accounting checks for the two 24-block ID 41 sessions."""
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
BLOCKS = range(1, 25)


def costs(plan):
    """Return application and net queue increments, then two radio costs in uJ."""
    frames = plan['frame_lengths']
    changes = len(plan['changed'])
    shift = plan.get('old_body_shift', 0)
    repeats = plan['copies']
    if isinstance(repeats, bool):  # At 236 bytes only old frames repeat.
        repeats = [repeats, False]
    # Planner score counts one transmission per frame and each logical reply.
    assert sum(map(sum, frames)) + 46 * changes == plan['score'][1] + shift
    copies = [f for wave, repeat in zip(frames, repeats, strict=True) if repeat for f in wave]
    assert all(f <= 233 for f in copies)
    added = sum(copies)
    queued = added + len(copies) * (4 + 12 - 5)

    # One receiver listens to a private and a shared window plus control.
    octets = 0
    for (left, shared, right), repeat in zip(frames, repeats, strict=True):
        assert left == right
        octets += 26 + 5 * 12  # control and on-air overhead at five positions
        for frame in (left, shared):
            if frame > 233:
                octets += frame + 2 * 16
            else:
                octets += frame + 16 + (frame + 16 if repeat else 5)
    reply = changes * 4.8 * 0.232
    fixed = 3 * (32 * 5.2 * 10 * 1.10 + reply)
    packet = 3 * (32 * 5.2 * octets * 0.004 + reply)
    return shift, added, queued, fixed, packet


def session(limit, seed):
    folder = ROOT / f'boundary{limit}'
    plans = json.loads((folder / 'schedule.json').read_text(encoding='utf8'))

    def rows(name):
        with (folder / (name + '.csv')).open(encoding='utf8', newline='') as f:
            return [row for row in csv.DictReader(f) if row['stage'] == 'formal']

    episodes = rows('by_episode')
    by_arm = {(r['mode'], int(r['block'])): r for r in episodes}
    assert len(episodes) == len(by_arm) == 144
    fields = ('ready_to_checked_ns', 'gap_to_write_ns', 'transfer_ns')
    elapsed = [sum(int(r[k]) for k in fields) / 1e6 for r in episodes]
    wait = [int(r['gap_to_write_ns']) / 1e6 for r in episodes]
    print(limit, 'host ms (min/median/max) including intervening wait',
          [round(f) for f in (min(elapsed), median(elapsed), max(elapsed))],
          'wait range', [min(wait), max(wait)])
    moves = rows('movers')
    counts = Counter(r['trial'] for r in moves)
    for r in episodes:
        assert counts[r['id']] == (1 if limit == 217 and r['mode'] in ('OM', 'PM', 'BM') else 2)
    if limit == 217:
        cross = Counter((int(r['reply_seen']), int(r['private_seen'])) for r in moves)
        assert cross == {(1, 1): 203, (1, 0): 5, (0, 1): 5, (0, 0): 3}
        print('Radio changes by (reply seen, new private data seen)', dict(cross))
    print('Changes, valid notices, successful calls, new private observations',
          len(moves), *(sum(int(r[k]) for r in moves) for k in ('valid', 'installed', 'private_seen')))

    due = {m: {(wave, owner) for wave, ids in enumerate(p['selected']) for owner in ids}
           for m, p in plans.items()}
    common = due['AP'] & due['OM']
    assert len(common) == (12 if limit == 217 else 20)
    seen, ok = defaultdict(set), defaultdict(set)
    for row in rows('receipts'):
        key = row['mode'], int(row['block'])
        item = int(row['wave']), int(row['owner'])
        assert item not in seen[key] and row['trial'] == by_arm[key]['id']
        seen[key].add(item)
        if row['result'] == 'verified':
            assert float(row['end_upper_ms']) <= float(row['limit_ms'])
            ok[key].add(item)

    fixed, packet, all_count, common_count = {}, {}, {}, {}
    print('Mode, new recipients per class, layout shift B, copies B, net added queue B,',
          'fixed uJ, packet uJ, successes, successes in OM/AP intersection')
    for m, p in plans.items():
        for b in BLOCKS:
            assert seen[m, b] == due[m]
            assert len(ok[m, b]) == int(by_arm[m, b]['timely'])
        role = [len(set(c) & set(p['selected'][1])) for c in p['assigned']]
        shift, added, queued, fixed[m], packet[m] = costs(p)
        all_count[m] = [len(ok[m, b]) for b in BLOCKS]
        common_count[m] = [len(ok[m, b] & common) for b in BLOCKS]
        matched = '-' if m in ('O', 'PO') else sum(common_count[m])
        print(m, role, shift, added, queued, round(fixed[m], 4), round(packet[m], 4),
              sum(all_count[m]), matched)

    # Draw complete blocks, using the same index list for all contrasts in a session.
    rng = random.Random(seed)
    draws = [bytes(rng.choices(range(24), k=24)) for _ in range(100_000)]
    comparisons = [('BA', 'BM'), ('BA', 'AP')] if limit == 217 else [('AP', 'OM'), ('PA', 'PM')]
    models = [('fixed', fixed, all_count), ('packet', packet, all_count)]
    if limit == 236:
        models.append(('fixed, common only', fixed, common_count))
    print('Reduction in cost per timely verification (%), estimate and 95% interval')
    for a, ref in comparisons:
        for name, energy, totals in models:
            u, v = totals[a], totals[ref]
            ratio = energy[a] / energy[ref]

            def reduction(x, y):
                return 100 * (1 - ratio * y / x)

            sample = sorted(reduction(sum(map(u.__getitem__, ix)), sum(map(v.__getitem__, ix)))
                            for ix in draws)
            print(a, 'vs', ref, name,
                  [round(x, 3) for x in (reduction(sum(u), sum(v)), sample[2499], sample[97499])])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions to check the inputs.')
    session(217, 64041)
    session(236, 63041)
