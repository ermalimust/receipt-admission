"""Read the two 450-byte ID 41 witnesses in Archive 9. No device access."""
from csv import DictReader
from io import StringIO
from json import loads
from pathlib import Path
from zipfile import ZipFile
import sys


def data(repo):
    path = repo / 'archives/09/design_alternatives_R27.zip'
    with ZipFile(path) as z:
        def rows(stem):
            content = z.read('analysis/capacity/' + stem + '.csv').decode('utf-8-sig')
            return list(DictReader(StringIO(content)))
        cases = rows('by_id')
        plans = rows('capacity')
        witnesses = loads(z.read('analysis/capacity/witnesses.json'))
        cross = rows('reference_sweep')
    for cap, expected in [(217, (10, 12)), (450, (32, 32))]:
        case, = [r for r in cases if r['id'] == '41' and int(r['B']) == cap]
        assert [case[k] for k in ('M', 'G', 'L', 'A')] == ['32', 'R', 'P', '135']
        assert tuple(int(case[k + '_allow']) for k in ('OM', 'AP')) == expected
        if cap == 217:
            continue
        for family, index in [('OM', 1103), ('AP', 1119)]:
            def match(r):
                return (r['ids'] == '41' and r['family'] == family and r['policy'] == 'allow'
                        and int(r['B']) == cap and r['G'] == 'R' and r['A'] == '135')
            plan, = [r for r in plans if match(r) and r['order'] == 'fixed']
            ref, = [r for r in cross if match(r)]
            assert int(plan['witness']) == index and plan['q'] == ref['q'] == '32'
            item = witnesses[index]
            assert sorted(sum(item['groups'], [])) == list(range(32))
            assert item['u'] == sum(i // 2 % 2 != label for label, group in
                                    enumerate(item['groups']) for i in group) <= 8
            assert max(item['old'][-1][-1]) <= cap
            shared, left, right = item['new'][-1][-1]
            frames = [x + 16 for x in (left, shared, right)]
            assert all(233 < x <= 466 for x in frames)
            print(f'ID 41, R, B=450, {family}: 32 owners, {item["u"]} changes, '
                  f'new frame bytes {frames}, witness {index}')
    # Several original IDs share the same input once the old body cap is removed.
    matched = {}
    for c in cases:
        if c['B'] == '450' and c['in_original_common'] == '1':
            key = tuple(c[k] for k in ('M', 'G', 'L', 'A'))
            values = tuple(int(c[f + '_allow']) for f in ('OM', 'AP'))
            assert matched.setdefault(key, values) == values
    assert len(matched) == 18
    assert tuple(map(sum, zip(*matched.values()))) == (372, 380)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions.')
    data(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2])
