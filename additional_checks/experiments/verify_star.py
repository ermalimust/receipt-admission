"""Independently recompute the two-wave three-group star scores by tree DP.

This implementation never calls star.cpp or star.py. At an internal node
add one item of the union type. For packing, fold each item into the list
of possible residual private loads and try all shared prefix lengths.
"""
import csv
from functools import lru_cache
from pathlib import Path

ZERO=(0,)*7
HERE=Path(__file__).resolve().parent
BODIES=(201,217,235)


def order(key):
    x=20261008
    p=list(range(32))
    if key=='R':
        for j in reversed(range(1,32)):
            x^=(x<<13)&0xffffffff
            x^=x>>17
            x^=(x<<5)&0xffffffff
            k=x%(j+1)
            p[k],p[j]=p[j],p[k]
    elif key=='B':
        p=[sum(((i>>j)&1)<<(4-j)for j in range(5))for i in p]
    return tuple(p[:12])


def profile(k):
    if k=='pairs':
        return tuple((i//2)%3 for i in range(12))
    if k=='cyclic':
        return tuple(i%3 for i in range(12))
    return tuple(int(i%6>=3)+int(i%6==5) for i in range(12))


@lru_cache(None)
def inc(t):
    return tuple(sum(t[i-1]for i in (1,2,3,4,5,6,7) if i&bit) for bit in (1,2,4))


def tree(z,fixed=False):
    if len(z)==1:
        leaves={} if fixed else {(0,ZERO,0):0}
        if z[0]>=0:
            for j in ([z[0]] if fixed else range(3)):
                leaves[1<<j,ZERO,int(j!=z[0])]=1
        return leaves
    n=len(z)//2
    left,right=tree(z[:n],fixed),tree(z[n:],fixed)
    merged={}
    for (l,x,u),a in left.items():
        for (r,y,v),b in right.items():
            if u+v>8:
                continue
            m=l|r
            t=tuple(x[i]+y[i]+int(i+1==m)for i in range(7))
            if max(inc(t))>9:
                continue
            k=(m,t,u+v)
            if k not in merged or a+b>merged[k]:
                merged[k]=a+b
    return merged


@lru_cache(700)
def residual(t):
    if not any(t):
        return ((0,0,0,0),)
    i=next(j for j,x in enumerate(t)if x)
    idx=i+1
    prev=residual(t[:i]+(t[i]-1,)+t[i+1:])
    new=set()
    for n,a,b,c in prev:
        if n<6:
            new.add((n+1,a,b,c))
        new.add((n,a+int(idx&1>0),b+int(idx&2>0),c+int(idx&4>0)))
    return tuple(new)


@lru_cache(None)
def bounds(B,eta,n,mask):
    left=B-34*n-eta-6
    # Each k-placed common item permits a prefix in [1, min(left,135)].
    # For each distinct residual capacity retain all shortest private costs.
    opts={}
    for x in range(1,136):
        if x>left:
            break
        desc=141-x if x<135 else 0
        cap=(B-desc)//34
        overhead=16+eta+6+34*n+x+bin(mask).count('1')*(16+desc)
        key=(cap,desc==0)
        opts[key]=min(opts.get(key,10**9),overhead)
    return tuple((cap,empty,v) for (cap,empty),v in opts.items())


@lru_cache(None)
def cost(t,B,eta):
    active=sum(1<<i for i,n in enumerate(inc(t))if n)
    if not active:
        return 0
    if max(inc(t))*34+141+eta>2*B:
        return None
    best=10**9
    groups=bin(active).count('1')
    for n,a,b,c in residual(t):
        most=max(a,b,c)
        for cap,empty,overhead in bounds(B,eta,n,active):
            if most<=cap:
                removed=groups-sum(h>0 for h in (a,b,c)) if empty else 0
                best=min(best,overhead+34*(a+b+c)-16*removed)
    return best if best<10**9 else None


def solve(g,z):
    (_,old,_),=tree(z[:8],True)
    assigned=[-1]*32
    for i,j in enumerate(g):
        assigned[j]=z[i]
    ans={}
    for (mask,t,u),q in tree(tuple(assigned)).items():
        fee=0 if not u else 60+min((12+7)//8+(24+7)//8,1+u)
        for B in BODIES:
            prev=cost(old,B,fee)
            if prev is None:
                continue
            cur=cost(t,B,0)
            if cur is None:
                continue
            score=(-q,prev+cur+1700+46*u)
            for req in ([0,1] if mask==7 else [0]):
                for policy in (['allow'] if u else ['keep','allow']):
                    k=B,req,policy
                    ans[k]=min(score,ans.get(k,score))
    return ans


def main():
    if not __debug__:
        raise SystemExit("Use Python without -O.")
    results={}
    with (HERE/'star.csv').open(encoding='utf8',newline='') as f:
        for row in csv.DictReader(f):
            case=row['order'],row['layout']
            if case not in results:
                results[case]={}
            key=int(row['body']),int(row['require_all']),row['policy']
            assert key not in results[case]
            results[case][key]=-int(row['q']),int(row['total_bytes'])
    assert len(results)==9
    for (geo,layout),published in results.items():
        calc=solve(order(geo),profile(layout))
        assert len(published)==12 and published==calc,(geo,layout,published,calc)
        print(geo,layout,'all twelve service and minimum-byte comparisons match',flush=True)
    print('Checked 108 results.')


if __name__=='__main__':
    main()
