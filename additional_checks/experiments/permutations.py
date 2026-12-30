"""Matched permutation sensitivity, independent count implementation with archive cross-checks."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import random
from statistics import mean
import subprocess
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LAYOUTS = ((16, 'P'), (16, 'H'), (16, 'S'), (32, 'P'))
SIZES = (201, 217, 235, 450)
FAMILIES = ('O', 'OM', 'AP')
POLICIES = ('keep', 'allow')
J = [5,18,17,15,22,27,23,6,8,13,10,24,7,21,25,9,29,19,12,1,3,28,16,2,14,30,20,31,4,26,0,11]
R = [24,0,27,19,8,26,22,17,30,29,2,16,13,14,23,31,20,21,12,25,1,5,28,18,15,10,11,6,9,4,7,3]
BASE = list(range(32))
REF_DIGEST = '62930fef1b9a98c3e81528f4e16ed1b134fecc96e79ae477d08d7964034183ca'


def permutation_stream(n):
    gen = random.Random(20261113)
    seen = set()
    for t in range(n+1):
        p = BASE[:]
        gen.shuffle(p)
        if t == 0:
            assert p == J
            continue
        assert tuple(p) not in seen and p != J and p != R
        seen.add(tuple(p))
        yield p


def query(m, layout, pos):
    lab = {'P': '0011'*8, 'H': '0'*(m//2)+'1'*(m//2), 'S': '0001'*8}[layout]
    z = ['-']*32
    for i, p in enumerate(pos[:m]):
        z[p] = lab[i]
    return f"{m} {lab[:8]} {''.join(z)}\n"


def run(binary, queries):
    raw = subprocess.run([str(binary)], input=''.join(queries), text=True,
                         capture_output=True, check=True)
    lines = raw.stdout.splitlines()
    assert len(lines) == len(queries)
    for line in lines:
        x = list(map(int, line.split()))
        assert len(x) == 48
        yield {(f, a, b, pol): x[k*16+i*8+j*2+p]
               for k, f in enumerate(FAMILIES) for i, a in enumerate((135,215))
               for j, b in enumerate(SIZES) for p, pol in enumerate(POLICIES)}


def benchmark(binary, repo):
    archive, = (repo/'archives'/'09').glob('design_alternatives*.zip')
    with ZipFile(archive) as z:
        data = z.read('analysis/capacity/capacity.csv')
    assert hashlib.sha256(data).hexdigest() == REF_DIGEST
    rows = [r for r in csv.DictReader(io.StringIO(data.decode('utf-8-sig').replace('\r','')))
            if r['order'] == 'fixed']
    pos = {'P':BASE, 'B':[int(f'{x:05b}'[::-1],2) for x in BASE], 'R':R, 'J':J}
    jobs = sorted(set((int(r['M']), r['L'], r['G']) for r in rows))
    sols = dict(zip(jobs, run(binary, [query(m,l,pos[g]) for m,l,g in jobs])))
    for r in rows:
        x = sols[int(r['M']), r['L'], r['G']]
        v = x[r['family'], int(r['A']), int(r['B']), r['policy']]
        assert v == int(r['q'] or -1), (r,v)
    print('Archive 9, matched fixed-order service or infeasibility entries:',len(rows),flush=True)


def output(path, header, rows, compare):
    tmp = io.StringIO(newline='')
    writer = csv.writer(tmp,lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    data = tmp.getvalue()
    if compare:
        assert path.read_text(encoding='utf8') == data,path
    else:
        path.write_text(data,encoding='utf8',newline='\n')


def compute(args):
    binary = args.binary.resolve()
    if not __debug__:
        raise SystemExit('Run without -O so the checks execute.')
    benchmark(binary, args.repo)
    n = args.draws
    orders = list(permutation_stream(n))
    blocks = {}
    detail = []
    for start in range(0,n,32):
        cases = [(i+1,m,l,query(m,l,p)) for i,p in enumerate(orders[start:start+32],start)
                 for m,l in LAYOUTS]
        answers = run(binary, [x[3] for x in cases])
        for (i,m,l,_),sol in zip(cases,answers):
            for a in (135,215):
                for b in SIZES:
                    for pol in POLICIES:
                        v = tuple(sol[f,a,b,pol] for f in FAMILIES)
                        assert -1 <= v[0] <= v[1] <= v[2] <= m
                        assert all(sol[f,a,b,'keep']<=sol[f,a,b,'allow'] for f in FAMILIES)
                        blocks.setdefault((m,l,a,b,pol), []).append(v)
                        detail.append([i,m,l,a,b,pol,*v])
        if (start+32)%256==0 or start==0 or start+32>=n:
            print('Permutations:',min(start+32,n),flush=True)
    summary = []
    for key,rows in blocks.items():
        assert len(rows)==n
        for j in (1,0):
            diffs=sorted(v[2]-v[j] for v in rows if v[j]>=0)
            k=len(diffs)
            assert k in (0,n)  # old-wave feasibility is independent of next order
            if not k:
                continue
            ref=sum(v[j] for v in rows)
            ap=sum(v[2] for v in rows)
            quantile=lambda t:diffs[(k*t-1)//100]
            hist=' '.join(f'{d}={diffs.count(d)}'for d in sorted(set(diffs)))
            summary.append([*key,FAMILIES[j],k,ref,ap,diffs.count(0),k-diffs.count(0),
                            f'{mean(diffs):.6f}',diffs[0],quantile(5),quantile(50),
                            quantile(95),diffs[-1],hist])
    dest=args.output
    dest.mkdir(parents=True,exist_ok=True)
    output(dest/'orders.csv', ['draw',*map(str,BASE)],
           ([j,*p]for j,p in enumerate(orders,1)),args.check)
    output(dest/'service.csv','draw M layout A B policy O OM AP'.split(),detail,args.check)
    output(dest/'distribution.csv',
           'M layout A B policy reference draws sum_reference sum_AP ties wins mean_gap min p05 median p95 max gap_counts'.split(),
           summary,args.check)
    print('Checked' if args.check else 'Wrote',len(detail),'rows and',len(summary),'comparisons.')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--binary',type=Path,required=True)
    p.add_argument('--draws',type=int,default=2048)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--check',action='store_true')
    compute(p.parse_args())
