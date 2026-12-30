"""Recompute the ID 1 radio table and paired differences from the event file (standard library only)."""
from collections import Counter
from pathlib import Path
from statistics import median
import csv, hashlib, io, itertools, json, random
from replay import MODES, cases, episode
from process import timing_and_loss

ROOT = Path(__file__).resolve().parent

def order():
    design=list(itertools.product(range(4),itertools.permutations(MODES)))
    design.sort(key=lambda z:hashlib.sha256(("r58:ID1:20261230:"+str(z)).encode("ascii")).hexdigest())
    return design

def contrast(records):
    z=sorted(records,key=lambda r:r['index'])
    assert len(z)==72 and [x['index'] for x in z]==list(range(1,73))
    for b,(rotation,methods) in enumerate(order(),1):
        triple=z[(b-1)*3:b*3]
        assert tuple(x['mode'] for x in triple)==methods
        assert all(x['block']==b and x['rotation']==rotation for x in triple)
    triplets=[{r['mode']:r['next'] for r in z[k:k+3]} for k in range(0,72,3)]
    rng=random.Random(5801)
    out={}
    for a,b in [('AP','O'),('AP','OM'),('OM','O')]:
        delta=[x[a]-x[b] for x in triplets]
        boot=sorted(sum(rng.choices(delta,k=len(delta)))/len(delta) for _ in range(100000))
        wt=[sum(d>0 for d in delta),delta.count(0),sum(d<0 for d in delta)]
        out[a+'-'+b]=dict(wins_ties_losses=wt,mean=sum(delta)/len(delta),lo=boot[2499],hi=boot[97499],deltas=delta)
    return out

def setup_check(cases,rows):
    """Post hoc sensitivity. Remove whole blocks with a pre-service setup retry."""
    selected=[c for c in cases if c['run']['stage']=='formal']
    retries=[]
    for c in selected:
        run=c['run']
        gateway=c['events']['gateway']
        errors=[z for unit in c['events'].values() for z in unit['rows'] if z[0]=='ERROR']
        if errors:
            assert len(errors)==1 and errors[0] in gateway['rows']
            barrier,=[z for z in gateway['rows'] if z[0]=='REGISTRY_BARRIER']
            assert errors[0][2:5]==[-10,2,0] and errors[0][1]<barrier[1]<0
            retries.append((run['index'],run['block']))
    affected=sorted({b for _,b in retries})
    other=[z for z in rows if z['block'] not in affected]
    n=len(other)//3
    assert n>0 and n+len(affected)==24 and len(other)==3*n
    nxt={m:sum(r['next'] for r in other if r['mode']==m) for m in MODES}
    diffs={'AP-'+m:(nxt['AP']-nxt[m])/n for m in ['O','OM']}
    return dict(pre_service_retries=[i for i,_ in retries],blocks_omitted=affected,
                blocks_remaining=n,next_counts=nxt,mean_differences=diffs)

def recount():
    stream=cases()
    rows=[episode(c)[0] for c in stream]
    smoke=[r for r in rows if r['stage']=='smoke']
    formal=[r for r in rows if r['stage']=='formal']
    assert len(smoke)==3 and len(formal)==72 and len(rows)==75
    assert [r['mode'] for r in smoke]==list(MODES)
    assert len(set(x['run']['id'] for x in stream))==len(stream)
    combined=contrast(formal)
    counts,times,durations,rssi,detail=timing_and_loss(stream)
    assert len(detail)==72*4*2
    assert all(Counter(x['rotation'] for x in formal if x['mode']==m)==Counter({r:6 for r in range(4)}) for m in MODES)
    timing={}
    coverage={}
    for m in MODES:
        group=[r for r in formal if r['mode']==m]
        total=counts[m]
        assert len(group)==24 and total['runs']==24
        assert total['change_due']==48
        assert total['groups_with_misses']<=total['occupied_groups']
        assert total['attempts']-total['rejected']==total['old']+total['new']
        for x,y in [('old','old'),('new','next'),('both','complete'),('installed','installed'),('new_private','new_private'),('ack_received','responses'),('notice_ok','valid_notices'),('restore','restored')]:
            assert total[x]==sum(v[y] for v in group),(m,x)
        timing[m]=[]
        for e in (0,1):
            dt=times[m,e]
            timing[m].append(dict(checks=len(dt),median_us=median(dt),max_batch_us=round(max(durations[m,e]),4)))
        coverage[m]=dict(ack_records=sum(v['logical_acks'] for v in group),ack_due=sum(v['ack_due'] for v in group),
                         old_due=sum(v['old_due'] for v in group),next_due=sum(v['next_due'] for v in group),
                         next_mean=total['new']/24,total_mean=(total['old']+total['new'])/24,
                         rssi_median=median(rssi[m]))
    summary=dict(setup_sensitivity=setup_check(stream,formal),formal=counts,coverage=coverage,replay_times=timing,contrasts=combined,commissioning=smoke)
    return rows,summary

def tables():
    rows,summary=recount()
    stream=io.StringIO()
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return {'by_episode.csv':stream.getvalue(),'comparison.json':json.dumps(summary,indent=2,sort_keys=True)+'\n'}

def main():
    if not __debug__:raise RuntimeError('Use Python with assertions enabled')
    for name,contents in tables().items():
        assert (ROOT/name).read_text(encoding='utf8')==contents,name
        print('Matched',name)
    s=json.loads((ROOT/'comparison.json').read_bytes())
    for m in MODES:
        f=s['formal'][m]
        print(m,'old',f['old'],'next',f['new'],'complete',f['both'],'valid responses',f['ack_received'])
    for label,item in s['contrasts'].items():
        print(label,'mean %.3f (95%% interval %.3f to %.3f)'%(item['mean'],item['lo'],item['hi']))
if __name__=='__main__':main()
