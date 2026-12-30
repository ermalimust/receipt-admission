"""Direct typed-helper enumeration for O and OM on the three-group star."""
from pathlib import Path
from functools import cache
from collections import Counter
import argparse,csv,io,json,subprocess,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'experiments'))
import star
from star import LABELS,ORDERS,BUDGETS,OLD

def kinds(m):
    return ''.join('M'if m&(1<<i)else 'O'for i in range(3))

def footprint(n,p,y,gen):
    masks={}
    for j in range(3):
        leaves={n+v for v,l in zip(p,y,strict=True)if l==str(j)}
        if not leaves:continue
        need=leaves.copy() if len(leaves)>1 and gen[j]=='O' else set()
        while leaves!={1}:
            parents={x//2 for x in leaves}
            for a in parents:
                missing={a*2,a*2+1}-leaves
                if missing:need.update(missing)
                elif gen[j]=='M':need.add(0x8000+a)
            leaves=parents
        for k in sorted(need): masks[k]=masks.get(k,0)|(1<<j)
    freq=Counter(masks.values())
    return tuple(freq[k]for k in range(1,8)),masks

@cache
def prev(layout,B,moves,family):
    z=LABELS[layout][:8]
    out=[]
    for code in range(8 if family=='OM' else 1):
        t=footprint(8,OLD,z,kinds(code))[0]
        a=star.pack(t,B,star.notice(moves))
        if a:out.append((a[0],code))
    return min(out,default=None)

def cert(n,p,y,gen,B,eta):
    t,h=footprint(n,p,y,gen)
    total,body,x,take=star.pack(t,B,eta)
    common=set()
    for k,c in enumerate(take,1):
        common.update(sorted(v for v in h if h[v]==k)[:c])
    private=[]
    for j in range(3):
        demand={v for v in h if h[v]&(1<<j)}
        private.append(sorted(demand-common))
        overhead=(141-x)if x<135 and demand else 0
        assert body[j+1]==34*len(private[j])+overhead
    assert body[0]==6+eta+x+34*len(common)
    assert sum(16+b for b in body if b)==total and max(body)<=B
    return dict(generator=gen,signature=list(t),common=sorted(common),private=private,prefix=x,
                bodies=list(body),size=total)

def run(records):
    best={}
    for row in records:
        idx,num,k,u,q,r,w=map(int,row.split())
        order,layout=list(ORDERS)[idx],list(LABELS)[k]
        t=tuple((num>>(4*j))&15 for j in range(7))
        all_served=all(star.counts(t))
        for B in BUDGETS:
            new=star.pack(t,B)
            if not new:continue
            for family in (('OM',)if r else ('O','OM')):
                a=prev(layout,B,u,family)
                if not a:continue
                cand=(-q,1700+46*u+a[0]+new[0],u,a[1],r,w,t)
                for require in ((0,1)if all_served else(0,)):
                    for policy in (('allow',)if u else('keep','allow')):
                        key=family,order,layout,B,require,policy
                        if key not in best or cand<best[key]:best[key]=cand
    rows=[];proofs=[]
    for family in ('O','OM'):
        for order,p in ORDERS.items():
            for layout,z in LABELS.items():
                for B in BUDGETS:
                    for req in (0,1):
                        for policy in ('keep','allow'):
                            key=family,order,layout,B,req,policy
                            if key not in best:
                                rows.append((*key,None,None,None,'','',''))
                                continue
                            a,t,u,o,r,w,sig=best[key]
                            y=''.join('-012'[(w>>(2*i))&3]for i in range(12))
                            assert not req or set('012')<=set(y)
                            assert -a==12-y.count('-') and (not u or policy=='allow')
                            assert u==sum(v not in ('-',i)for i,v in zip(z,y))<=8
                            h=cert(8,OLD,z[:8],kinds(o),B,star.notice(u))
                            n=cert(32,p,y,kinds(r),B,0)
                            assert tuple(n['signature'])==sig
                            assert 1700+h['size']+n['size']+46*u==t
                            rows.append((*key,-a,t,u,kinds(o),kinds(r),y))
                            proofs.append(dict(key=key,q=-a,total=t,changes=u,assignment=y,old=h,new=n))
    return rows,proofs

def verify():
    rows=list(csv.DictReader((HERE/'typed.csv').open(encoding='utf8',newline='')))
    proofs=json.loads((HERE/'certificates.json').read_bytes())
    decoded={tuple(w['key']):w for w in proofs}
    assert len(decoded)==len(proofs)
    scores={}
    for a in rows:
        f,g,l,B,req,policy=(a[k]for k in ('format','order','layout','body','require_all','policy'))
        key=f,g,l,int(B),int(req),policy
        assert key not in scores
        if not a['q']:
            assert key not in decoded
            scores[key]=None
            continue
        d=decoded.pop(key)
        q,u,t=int(a['q']),int(a['changes']),int(a['total_bytes'])
        y,z=d['assignment'],LABELS[l]
        assert q==d['q']==12-y.count('-') and y==a['assignment']
        assert not int(req) or set('012')<=set(y)
        assert u==d['changes']==sum(i not in ('-',j)for i,j in zip(y,z))<=8 and (not u or policy=='allow')
        for b in ('old','new'):
            gen=a[b]
            assert len(gen)==3 and set(gen)<=set(f)
        assert cert(8,OLD,z[:8],a['old'],int(B),star.notice(u))==d['old']
        assert cert(32,ORDERS[g],y,a['new'],int(B),0)==d['new']
        assert t==d['total']==1700+46*u+d['old']['size']+d['new']['size']
        scores[key]=q,t,u
    assert len(scores)==216 and not decoded
    with (HERE.parent/'experiments/star.csv').open(encoding='utf8',newline='')as file:
        for a in csv.DictReader(file):
            k=(a['order'],a['layout'],int(a['body']),int(a['require_all']),a['policy'])
            scores['AP',*k]=(int(a['q']),int(a['total_bytes']),int(a['changes']))
            if scores['O',*k]:
                assert scores['OM',*k] and scores['O',*k][0]<=scores['OM',*k][0]
    assert len(scores)==324
    for req in (0,1):
        for b in (*BUDGETS,None):
            line=[]
            for f in ('O','OM','AP'):
                pairs=[(a,scores[F,g,l,B,t,'allow'])for (F,g,l,B,t,p),a in scores.items()
                        if (b is None or b==B)and t==req and F==f and p=='keep']
                yes=[(a,c)for a,c in pairs if a]
                assert all(bool(a)==bool(c)for a,c in pairs)
                assert all(a[0]<=c[0]and(a[0]!=c[0]or a[1]>=c[1])for a,c in yes)
                line.append((f,len(yes),sum(a[0]for a,c in yes),sum(c[0]for a,c in yes),sum(a[0]<c[0]for a,c in yes),sum(c[2]for a,c in yes)))
            print('require_all',req,b,line)
    return scores

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if not __debug__ or args.write and not args.binary:parser.error('Need assertions and a binary to write.')
    if args.binary:
        data=''.join(str(i)+' '+' '.join(map(str,v))+'\n'for i,v in enumerate(ORDERS.values()))
        output=subprocess.check_output([str(args.binary.resolve())],text=True,input=data)
        values,proofs=run(output.splitlines())
        s=io.StringIO(newline='')
        writer=csv.writer(s,lineterminator='\n')
        writer.writerow('format order layout body require_all policy q total_bytes changes old new assignment'.split())
        writer.writerows(values)
        for fn,t in (('typed.csv',s.getvalue()),('certificates.json',json.dumps(proofs,separators=(',',':'))+'\n')):
            if args.write:(HERE/fn).write_text(t,encoding='utf8',newline='\n')
            else:assert (HERE/fn).read_text(encoding='utf8')==t
    verify()
