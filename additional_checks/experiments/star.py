"""Two-wave AP service for a star. Exact over the specified subscriptions.

star.cpp enumerates 4**12 choices per placement. This file minimizes the
shared/private packing cost of each distinct helper signature. It also
validates the winning certificates from their actual sets of tree nodes.
"""
from collections import defaultdict, Counter
import argparse
import csv
from functools import lru_cache
import io
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
LABELS = {'pairs':'001122001122','cyclic':'012012012012','skew':'000112000112'}
BUDGETS = (201,217,235)
ORDERS = {'P':list(range(12)),
          'B':[int(f'{i:05b}'[::-1],2) for i in range(12)],
          'R':[24,0,27,19,8,26,22,17,30,29,2,16]}
OLD = list(range(8))
A,H,E,D = 135,34,16,6


def footprint(n, positions, assignment):
    masks = defaultdict(int)
    for pos,z in zip(positions,assignment,strict=True):
        if z=='-':
            continue
        node=(pos+n)//2
        while node:
            masks[node] |= 1 << int(z)
            node//=2
    freq=Counter(masks.values())
    return tuple(freq[k]for k in range(1,8)),dict(masks)


def counts(sig):
    return tuple(sum(n for k,n in enumerate(sig,1) if (k>>j)&1) for j in range(3))


def notice(moves):
    # M=12. A changed mask and two-bit labels use two + three dense bytes.
    return 0 if not moves else min(65,61+moves)


@lru_cache(512)
def allocation(sig):
    # For each shared count k, record distinct numbers of helper
    # incidences covered for the three groups. Multiplicity classes suffice.
    states = {(0,0,0,0):()}
    for h,limit in enumerate(sig,1):
        result={}
        for (n,a,b,c),row in states.items():
            for cnt in range(min(limit,6-n)+1):
                val=(n+cnt,a+cnt*(h&1),b+cnt*((h>>1)&1),c+cnt*((h>>2)&1))
                result.setdefault(val,row+(cnt,))
        states=result
    # Identical values discard interchangeable allocations only.
    return states


@lru_cache(None)
def pack(sig,B,eta=0):
    active=counts(sig)
    if max(active)*H+A+D+eta>2*B:
        return None
    best=None
    for (n,*covered),take in allocation(sig).items():
        x=min(A,B-eta-D-n*H)
        if x<=0:
            continue
        suffix=A-x+D if x<A else 0
        common=x+eta+D+n*H
        private=tuple((m-v)*H+suffix if m else 0 for m,v in zip(active,covered))
        if max(private)>B:
            continue
        bodies=(common,*private)
        total=sum(v+E for v in bodies if v)
        record=(total,bodies,x,take)
        if best is None or record<best:
            best=record
    return best


def certificate(n,positions,assignment,B,eta,packed):
    sig,masks=footprint(n,positions,assignment)
    assert pack(sig,B,eta)==packed
    total,bodies,x,allocation_counts=packed
    common=set()
    for k,c in enumerate(allocation_counts,1):
        selected=[v for v,mask in sorted(masks.items()) if mask==k][:c]
        assert len(selected)==c
        common.update(selected)
    copies=[]
    rebuilt=[D+x+H*len(common)+eta]
    for j in range(3):
        need={v for v,mask in masks.items() if (mask>>j)&1}
        copies.append(sorted(need-common))
        extra=(A-x+D if x<A and need else 0)
        rebuilt.append(extra+H*len(copies[-1]))
        heard=common | set(copies[-1])
        for owner,g in enumerate(assignment):
            if g!=str(j):
                continue
            v=n+positions[owner]
            while v>1:
                v//=2
                assert v in heard
            assert x+(extra-D if extra else 0)==A
    assert tuple(rebuilt)==bodies and max(bodies)<=B
    assert sum(x+E for x in rebuilt if x)==total
    return dict(prefix=x,shared=sorted(common),private=copies,bodies=bodies,bytes=total)


def run(binary,profile=False):
    args=''.join(str(i)+' '+' '.join(map(str,pos))+'\n' for i,pos in enumerate(ORDERS.values()))
    with subprocess.Popen([str(binary.resolve())], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as child:
        output=child.communicate(args)[0].splitlines()
        if child.returncode:
            raise subprocess.CalledProcessError(child.returncode,child.args)
        if profile:
            from benchmark_star import peak_mib
            print('cpp_peak_mib='+peak_mib(child))
    best={}
    for line in output:
        idx,num,k,u,q,witness=map(int,line.split())
        order=list(ORDERS)[idx]
        layout=list(LABELS)[k]
        sig=tuple((num>>(5*j))&31 for j in range(7))
        assert 0<=u<=min(8,q)
        served=all(counts(sig))
        z=LABELS[layout]
        old,_=footprint(8,OLD,z[:8])
        for B in BUDGETS:
            old_plan=pack(old,B,notice(u))
            if not old_plan:
                continue
            new_plan=pack(sig,B)
            if not new_plan:
                continue
            cost=(8+12)*85+old_plan[0]+new_plan[0]+46*u
            choice=(-q,cost,u,witness,old_plan,new_plan)
            for require in ([0,1] if served else [0]):
                for policy in (['keep','allow'] if u==0 else ['allow']):
                    key=(order,layout,B,require,policy)
                    if key not in best or best[key]>choice:
                        best[key]=choice
    rows=[]
    details=[]
    for order,positions in ORDERS.items():
        for layout,z in LABELS.items():
            for B in BUDGETS:
                for require in (0,1):
                    for policy in ('keep','allow'):
                        key=(order,layout,B,require,policy)
                        if key not in best:
                            rows.append((*key,None,None,None,''))
                            continue
                        nq,total,u,witness,a,b=best[key]
                        y=''.join('-012'[(witness>>(2*i))&3] for i in range(12))
                        assert not require or all(x in y for x in '012')
                        assert u==sum(l!=h and h!='-' for l,h in zip(z,y))
                        assert -nq==sum(h!='-'for h in y)
                        assert not u or policy=='allow'
                        old=certificate(8,OLD,z[:8],B,notice(u),a)
                        new=certificate(32,positions,y,B,0,b)
                        assert max([16+t for t in old['bodies']+new['bodies']])<=251
                        assert old['bytes']+new['bytes']+20*85+46*u==total
                        rows.append((*key,-nq,total,u,y))
                        details.append(dict(key=key,old_labels=z,selected=y,old=old,new=new,
                                            q=-nq,moves=u,notice_bytes=notice(u),total=total))
    for i in range(0,len(rows),2):
        a,b=rows[i:i+2]
        assert a[:4]==b[:4]
        if a[5] is not None:
            assert a[5]<=b[5]
            if a[5]==b[5]:
                assert a[6]>=b[6]
    return rows,details


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary',type=Path,required=True)
    p.add_argument('--write',action='store_true')
    p.add_argument('--profile',action='store_true')
    args=p.parse_args()
    if not __debug__:
        raise SystemExit("Use Python without -O.")
    rows,details=run(args.binary,args.profile)
    f=io.StringIO(newline='')
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow('order layout body require_all policy q total_bytes changes assignment'.split())
    writer.writerows(rows)
    for name,data in [('star.csv',f.getvalue()),('star_certificates.json',json.dumps(details,indent=2)+'\n')]:
        path=HERE/name
        if args.write:
            path.write_text(data,encoding='utf-8',newline='\n')
        else:
            assert path.read_text(encoding='utf-8')==data
    print('Verified feasible certificates',len(details),'of',len(rows),'settings')
    for B in BUDGETS:
        for req in (0,1):
            x=[r for r in rows if r[2:4]==(B,req)]
            print('Body',B,'require_all',req,[(a[5],b[5])for a,b in zip(x[0::2],x[1::2])])


if __name__=='__main__':
    main()
