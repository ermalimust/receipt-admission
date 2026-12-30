"""Reconstruct the pre-ID1 receiver/position tables using Python 3.10+ only."""
import argparse
import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARDS = 'CEFG'
MODES = {'swap': {'O': 100, 'AP': 99}, 'equal': {'O': 20, 'AP': 20},
         'policy': {'K': 20, 'S': 20, 'P': 20}, 'fixed': {'G2': 30, 'G3': 30}}
KEY = ('study', 'mode', 'board', 'telemetry', 'wave')
DATA = 'psdPS'


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def indexed(rows):
    by_event = defaultdict(dict)
    for r in rows:
        key = r['study'], int(r['episode']), r['board']
        assert r['board'] in tuple(BOARDS) and r['wave'] not in by_event[key]
        by_event[key][r['wave']] = r
    for study, counts in MODES.items():
        start = 2 if study == 'swap' else 1
        seq = {}
        for episode in range(start, start + sum(counts.values())):
            for board in BOARDS:
                obj = by_event[study, episode, board]
                assert set(obj) == ({'single'} if study == 'fixed' else {'old', 'next'})
                for r in obj.values():
                    assert seq.setdefault(episode, r['mode']) == r['mode']
                if study == 'fixed':
                    r = obj['single']
                    assert r['telemetry'] == 'USB_positive' and r['plan'] == r['mask']
                    assert r['plan'] in ('dfdf..m', 'df..dfm', '..dfdfm')
                    assert r['notice'] == r['change'] == ''
                    continue
                old, new = obj['old'], obj['next']
                measured = study in ('equal', 'policy') and board == 'C'
                assert old['telemetry'] == new['telemetry'] == ('GPIO' if measured else 'USB_HCI')
                arm = old['mode']
                changing = arm != 'K'
                assert new['notice'] == new['change'] == ''
                if changing:
                    assert old['change'] in ('0', '1')
                    if measured:
                        assert old['notice'] == '' and old['change'] == '1'
                    else:
                        assert old['notice'] == old['change'] == str(int(old['status'][2:4] == 'RR'))
                else:
                    assert old['change'] == old['notice'] == ''
                first = ('pPsspPt' if arm == 'P' else 'pfsspft') if changing else 'pfsfpff'
                second = 'pPsSpPf' if arm == 'P' else 'pfsfpff'
                label = int(board in 'EG')
                assert old['mask'] == old['plan'] == selection(first, label)
                assert new['plan'] == selection(second, label ^ changing)
                assert new['mask'] == selection(second, label ^ (old['change'] == '1'))
        assert Counter(seq.values()) == Counter(counts)
    assert len(by_event) == 4*sum(sum(d.values()) for d in MODES.values()) == 1436
    return by_event


def selection(layout, label):
    return ''.join(ch if i in (2, 3, 6, 4*label, 4*label+1) else '.'
                   for i, ch in enumerate(layout))


def groups(r):
    """Original position, or original and its replica. A split shared frame needs both originals."""
    plan = r['plan']
    for s, role in enumerate(plan):
        if role in 'psd':
            sites = [s]
            if plan[s+1] == role.upper():
                sites.append(s+1)
            yield sites


def needed_copy(r):
    """Only a logged success with an absent original can establish assistance."""
    if r['telemetry'] == 'GPIO' or r['verified'] != '1':
        return []
    return [pair for pair in groups(r) if r['status'][pair[0]] != 'R']


def tables(rows):
    rx, positions = defaultdict(Counter), defaultdict(Counter)
    for r in rows:
        key = tuple(r[k] for k in KEY)
        plan, mask, status = r['plan'], r['mask'], r['status']
        assert len(plan) == len(mask) == len(status) == 7
        assert plan.count('.') == mask.count('.') == 2
        attempted, verified = int(r['attempted']), int(r['verified'])
        assert 0 <= verified <= attempted <= 1
        if r['telemetry'] == 'GPIO':
            assert attempted == verified == 1
        else:
            complete = all(any(status[s] == 'R' for s in sites) for sites in groups(r))
            assert complete == attempted == verified, (r, complete)
        rx[key].update(offered=1, verified=verified, not_started=1-attempted,
                       failed=attempted-verified, assisted=int(bool(needed_copy(r))))
        for slot, (a, b, c) in enumerate(zip(plan, mask, status)):
            assert (b == '.') == (c == '.')
            if b != '.':
                allowed = {'GPIO': '?', 'USB_HCI': 'RFG', 'USB_positive': 'RM'}
                assert c in allowed[r['telemetry']]
            if a == b == '.':
                continue
            assert a == b or '.' in (a, b)
            scope = 'planned_active' if a == b else 'unrequested' if b == '.' else 'stale'
            role = b if a == '.' else a
            target = positions[key + (slot, role, scope)]
            target['positions'] += 1
            if c != '.':
                target['unknown' if c == '?' else c] += 1
    return rx, positions


def render(name, data, labels, counts, rebuild):
    buffer = io.StringIO()
    output = csv.writer(buffer, lineterminator='\n')
    output.writerow(labels + tuple(counts.split()))
    for key, freq in sorted(data.items()):
        row = [freq[col] for col in counts.split()]
        if name == 'by_board':
            if key[3] == 'GPIO':
                row[-1] = ''  # no slot evidence
        elif key[3] == 'GPIO' or key[-1] == 'unrequested':
            row[1:5] = ['']*4
        elif key[3] == 'USB_positive':
            row[2:4] = ['', '']
        else:
            row[4] = ''
        output.writerow([*key, *row])
    file = HERE / (name + '.csv')
    if rebuild:
        with file.open('w', encoding='ascii', newline='') as f:
            f.write(buffer.getvalue())
    assert buffer.getvalue() == file.read_text(encoding='ascii'), file.name


def report(rows, label, expected):
    obs = [r for r in rows if r['telemetry'] != 'GPIO']
    avail, masks = Counter(), Counter()
    events = defaultdict(list)
    for r in obs:
        for s, (p, a, c) in enumerate(zip(r['plan'], r['mask'], r['status'])):
            if a != '.':
                masks[c] += 1
            if p in DATA:
                avail[c] += 1
                if a != '.':
                    events[r['study'], r['episode'], r['wave'], s].append(c)
    misses = [len(v) - v.count('R') for v in events.values() if any(c != 'R' for c in v)]
    multi = [n for n in misses if n >= 2]
    count = [sum(r['board'] == b and r['verified'] == '0' for r in rows) for b in BOARDS]
    assert (count, avail['F'], avail['G'], avail['M'], avail['.'], sum(multi)) == expected
    assert sum(misses) == avail['F'] + avail['G'] + avail['M']
    active = sum(avail.values()) - avail['.']
    assert active == sum(len(v) for v in events.values())
    print(label, 'unverified C/E/F/G', count,
          'active data including copies', str(sum(misses))+'/'+str(active),
          'absent from mask', avail['.'], 'multi-board misses', sum(multi),
          'affected slots (multi/all)', str(len(multi))+'/'+str(len(misses)),
          'all mask roles', dict(masks))
    return events


def series(rows, index):
    grouped = {s: [r for r in rows if r['study'] == s] for s in MODES}
    events = report(grouped['swap'], 'swap', ([47, 42, 40, 12], 50, 62, 0, 39, 84))
    assert len([r for r in grouped['swap'] if r['change'] == '0' and r['status'][6] == 'R']) == 38
    for slot, pair in {0: (18, 781), 2: (59, 1592), 3: (20, 796), 4: (15, 772)}.items():
        values = [c for k, val in events.items() if k[-1] == slot for c in val]
        assert (len(values)-values.count('R'), len(values)) == pair
    report(grouped['fixed'], 'fixed', ([2, 0, 0, 0], 0, 0, 2, 0, 0))
    assert sum(r['plan'][2] == 'd' for r in grouped['fixed']) == 120
    assert all(r['mode'] == 'G3' and r['status'][2] == 'M'
               for r in grouped['fixed'] if r['verified'] == '0')
    energy = grouped['equal'] + grouped['policy']
    events = report(energy, 'energy', ([0, 11, 20, 17], 28, 23, 0, 15, 34))
    values = [c for k, val in events.items() if k[-1] == 2 for c in val]
    assert (len(values)-values.count('R'), len(values)) == (32, 600)
    assert sum(bool(needed_copy(r)) for r in energy) == 5
    unreplicated = []
    for c in energy:
        if c['board'] != 'C':
            continue
        peers = [index[c['study'], int(c['episode']), b][c['wave']] for b in 'EFG']
        assert c['plan'] == peers[1]['plan'] and c['verified'] == '1'
        if c['plan'][3] != 'S':
            assert all(r['plan'][2] == r['mask'][2] == 's' for r in peers)
            unreplicated.append(all(r['status'][2] in 'FG' for r in peers))
    assert (sum(unreplicated), len(unreplicated)) == (5, 180)
    print('All three USB peers lacked unreplicated slot 2 while C verified:', sum(unreplicated),
          'of', len(unreplicated), 'opportunities.')


def companion(index, root):
    """Check overlapping fields against the other public files, independently of the summaries."""
    comp = root / 'companion'
    with zipfile.ZipFile(root / 'archives' / '10' / 'BENCH1_evidence.zip') as archive:
        def member(name):
            return list(csv.DictReader(io.StringIO(archive.read(name).decode('utf-8-sig'))))
        waves = member('receiver_waves.csv')
        required = member('windows/required_positions.csv')
    assert (len(waves), len(required)) == (1592, 3980)
    for row in waves:
        r = index['swap', int(row['episode']), row['receiver']][row['wave']]
        assert int(r['verified']) == int(row['outcome'] == 'verified') and row['mode'] == r['mode']
    for row in required:
        r = index['swap', int(row['episode']), BOARDS[int(row['receiver'][1])]][row['wave']]
        s = int(row['position'])
        assert r['plan'][s] in 'ps'
        cause = {'R': 'present', 'G': 'no_report_bracketed', 'F': 'rx_failed_255',
                 '.': 'no_install_request'}[r['status'][s]]
        assert cause == row['diagnostic']
    for study, name in [('equal', 'paired_receiver/timings.csv'), ('policy', 'ap_schedules/rounds.csv')]:
        table = read(comp/name)
        assert len(table) == sum(MODES[study].values())
        for row in table:
            ep = int(row['ordinal']) if study == 'policy' else 2*(int(row['pair'])-1)+int(row['position'])
            for b in BOARDS:
                both = index[study, ep, b]
                assert row['mode'] == both['old']['mode']
                assert sum(int(t['verified']) for t in both.values()) == int(row[b+'_verified'])
    traced = {(ep, b, w, a, z) for (study, ep, b), log in index.items() if study == 'policy'
              for w, r in log.items() for a, z in needed_copy(r)}
    assert traced == {(int(v['ordinal']), v['receiver'], v['wave'], int(v['original_slot']), int(v['copy_slot']))
                      for v in read(comp/'ap_schedules'/'copy_events.csv')}
    rings = read(comp/'ring_radio'/'receivers.csv')
    assert len(rings) == 240
    for row in rings:
        r = index['fixed', int(row['index']), row['board']]['single']
        assert (r['verified'], r['attempted'], r['mode']) == (row['verified'], row['attempted'], row['mode'])
        assert [i for i, c in enumerate(r['plan']) if c == 'd'] == json.loads(row['slots'])
        assert [i for i, c in enumerate(r['plan']) if c == 'd' and r['status'][i] != 'R'] == json.loads(row['missing'])
    print('Cross-checks passed for archive 10 and the three companion datasets.')


def main():
    if not __debug__:
        raise RuntimeError('Run without -O to enable checks')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, help='Optional complete public repository root')
    parser.add_argument('--rebuild', action='store_true', help='Recreate the two by_*.csv summaries')
    args = parser.parse_args()
    rows = read(HERE/'events.csv')
    assert len(rows) == 2632
    index = indexed(rows)
    boards, positions = tables(rows)
    series(rows, index)
    if args.repo:
        companion(index, args.repo)
    render('by_board', boards, KEY, 'offered verified not_started failed assisted', args.rebuild)
    render('by_position', positions, KEY + ('slot', 'role', 'scope'), 'positions R F G M unknown', args.rebuild)
    print('Checked all', len(rows), 'receiver-wave outcomes and both tables.')


if __name__ == '__main__':
    main()
