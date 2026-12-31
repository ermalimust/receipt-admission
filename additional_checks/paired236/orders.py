"""Replay the 2,048 registered orders, changing only one body limit to 236.
The 217, 235 and 450 columns overlap the public reference. Python 3.12, C++17.
"""
import argparse, csv, hashlib, io, json, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent / 'experiments'
sys.path.insert(0, str(EXP))
import permutations as perm


def replay(exe):
    positions = list(perm.permutation_stream(2048))
    with (EXP / 'orders.csv').open(encoding='utf8') as f:
        saved = list(csv.reader(f))[1:]
    assert [[i, *p] for i, p in enumerate(positions, 1)] == [list(map(int,r)) for r in saved]
    with (EXP / 'service.csv').open(encoding='utf8') as f:
        reference = {(int(r['draw']), int(r['A']), int(r['B']), r['policy']):
                     [int(r[k]) for k in perm.FAMILIES]
                     for r in csv.DictReader(f) if r['M'] == '32' and r['layout'] == 'P'}
    perm.SIZES = (236,217,235,450)
    n = 0
    out = io.StringIO(newline='')
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['draw','A','B','policy',*perm.FAMILIES])
    for i, sol in enumerate(perm.run(exe.resolve(), [perm.query(32,'P',p) for p in positions]),1):
        for a in (135,215):
            for b in perm.SIZES:
                for policy in perm.POLICIES:
                    q = [sol[k,a,b,policy] for k in perm.FAMILIES]
                    if b==236:
                        writer.writerow([i,a,b,policy,*q])
                    else:
                        assert q == reference[i,a,b,policy]
                        n += 1
    assert n == 2048*2*3*2
    return out.getvalue()


def summarize(data):
    entries = list(csv.DictReader(io.StringIO(data)))
    assert len(entries) == 8192
    for a in ('135','215'):
        for policy in perm.POLICIES:
            rows=[x for x in entries if x['A']==a and x['B']=='236' and x['policy']==policy]
            assert [int(r['draw']) for r in rows] == list(range(1,2049))
            print(a,policy,sorted(Counter((int(x['OM']),int(x['AP'])) for x in rows).items()))


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Enable assertions.')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,help='Write C++ source for a separate, temporary build.')
    ap.add_argument('--exe',type=Path)
    ap.add_argument('--output',type=Path)
    args=ap.parse_args()
    target=HERE/'orders236.csv'
    if args.source:
        text=(EXP/'capacity.cpp').read_text(encoding='utf8')
        token='{201,217,235,450}'
        assert text.count(token)==1 and args.source.resolve()!=(EXP/'capacity.cpp').resolve()
        args.source.write_text(text.replace(token,'{236,217,235,450}'),encoding='utf8',newline='\n')
    if args.exe:
        data=replay(args.exe)
        if args.output:
            args.output.write_text(data,encoding='utf8',newline='\n')
        else:
            assert target.read_text(encoding='utf8')==data
        summarize(data)
    elif not args.source:
        summarize(target.read_text(encoding='utf8'))
