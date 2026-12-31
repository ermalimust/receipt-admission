"""Recount fixed matched inputs in Archive 9 and the additional random orders."""
from pathlib import Path
from collections import defaultdict, Counter
import sys, csv, io, zipfile, itertools, json
if not __debug__:raise SystemExit('Run with assertions enabled')
xs=Path(__file__).resolve().parents[1]
arch=Path(sys.argv[1]).resolve()/'archives' if len(sys.argv)>1 else xs.parent/'archives'
with zipfile.ZipFile(arch/'09/design_alternatives_R27.zip') as z:
 def csvz(fn):
  return list(csv.DictReader(io.StringIO(z.read('analysis/capacity/'+fn+'.csv').decode('utf8'))))
 raw=csvz('capacity')
 ordering=csvz('ordering')
def table(b):
 n=defaultdict(dict)
 for r0 in raw:
  if r0['G']=='J' or r0['order']!='fixed' or r0['B']!=str(b): continue
  key=tuple(r0[c]for c in ['M','G','L','A'])
  assert (k:=(r0['family'],r0['policy'])) not in n[key]
  n[key][k]=int(r0['q']) if r0['q'] else -1
 return n
n=table(217)

assert len(n)==24
def vals(n,flt=lambda k:True):
 return {k:v for k,v in n.items() if v['O','allow']>=0 and v['OM','allow']>=0 and v['AP','allow']>=0 and flt(k)}
fixed=vals(n)
assert len(fixed)==18 and set(fixed)==set(vals(table(235))) and sum(int(k[0])for k in fixed)==384
res={}
for b in [217,235,450]:
 dif=vals(table(b),lambda k:k in fixed); assert len(dif)==18
 for a in ['all','135','215']:
  dd=vals(dif,lambda k:a=='all' or k[-1]==a)
  for policy in ['keep','allow']:
   os,ms,qs=[sum(v[f,policy]for v in dd.values()) for f in ('O','OM','AP')]
   res[b,a,policy]={'O':os,'OM':ms,'AP':qs,'n':len(dd),'incO':100*(qs/os-1),'incOM':100*(qs/ms-1),'ties':sum(v['AP',policy]==v['OM',policy]for v in dd.values()),'chg':sum(v['AP','allow']>v['AP','keep']for v in dd.values())}
   if (a=='all'or b==217)and policy=='allow':print(b,a,res[b,a,policy])
assert res[217,'all','allow']['OM']==125
with (xs/'experiments/service.csv').open() as f:
 random_rows=[z for z in csv.DictReader(f)if z['policy']=='allow'and z['A']=='135'and z['B'] in ('217','235')]
rnd={}
for b,sz,ll in itertools.product(['217','235'],['16','32'],['P','H','S']):
 sub=[z for z in random_rows if (z['B'],z['M'],z['layout'])==(b,sz,ll)]
 if not sub:continue
 assert len(sub)==2048
 tot=[sum(int(z[f])for z in sub)for f in ('O','OM','AP')]
 hist=Counter(int(z['AP'])-int(z['OM'])for z in sub)
 rnd[b,sz,ll]=dict(tot=tot,delta=hist,gain=100*(tot[2]/tot[1]-1))
 print(b,sz,ll,rnd[b,sz,ll])
recount=dict(table={'/'.join(map(str,k)):v for k,v in res.items()},orders={'/'.join(k):v for k,v in rnd.items()},ordering=[r for r in ordering if r['design']=='distinct24_B217' and r['domain']=='common'])
assert json.loads(json.dumps(recount))==json.loads((Path(__file__).parent/'matched.json').read_text('utf8'))
print('Recounted the 18 matched inputs and order variation at B=217 and B=235.')
