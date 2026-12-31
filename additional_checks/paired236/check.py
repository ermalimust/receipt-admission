"""Secondary analyses for the 236-byte run. Use Python 3.12 without -O."""
from collections import Counter,defaultdict
from pathlib import Path
from math import comb
from random import Random
import csv, json

here=Path(__file__).resolve().parent
base=here.parent/'boundary236'
modes=('O','OM','AP','PO','PM','PA')
seed=63041
draws=100000

def tab(k):
    with (base/(k+'.csv')).open(encoding='utf8',newline='') as f:
        return [r for r in csv.DictReader(f) if r['stage']=='formal']

def binary(diff):
    x=sum(z>0 for z in diff); y=sum(z<0 for z in diff)
    p=min(1.0,2*sum(comb(x+y,i) for i in range(min(x,y)+1))/2**(x+y))
    return dict(first_only=x,second_only=y,ties=len(diff)-x-y,p=p)

def compute():
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    blocks=list(range(1,25))
    schedule=json.loads((base/'schedule.json').read_bytes())
    episodes=tab('by_episode')
    index={(int(e['block']),e['mode']):e for e in episodes}
    assert len(index)==len(episodes)==144
    due=defaultdict(set); ok=defaultdict(set); missed=defaultdict(list)
    radio_owners={}
    for row in tab('receipts'):
        b,k=int(row['block']),row['mode']
        e=index[b,k]
        assert e['id']==row['trial'] and e['rotation']==row['rotation']
        w,i=int(row['wave']),int(row['owner'])
        g=(b,k,w)
        assert i not in due[g] and i in schedule[k]['selected'][w]
        due[g].add(i)
        radio_owners[b,k,w,i]=row['board']
        if row['result']=='verified':
            assert float(row['end_upper_ms'])<=int(row['limit_ms'])
            ok[g].add(i)
        else:
            missed[b,k].append([w,i,row['board'],row['result']])
    summary={}
    vectors={}
    for k in modes:
        t=Counter()
        both=[]
        for b in blocks:
            ep=index[b,k]
            for w in [0,1]:
                assert due[b,k,w]==set(schedule[k]['selected'][w])
                assert len(ok[b,k,w])==int(ep['next' if w else 'old'])
            nc=len(ok[b,k,1]); oc=len(ok[b,k,0])
            completions=int(nc==len(due[b,k,1]) and oc==8)
            assert completions==int(ep['complete'])
            both.append(nc+oc)
            t.update(dict(old=oc,new=nc,complete=completions))
        t['scheduled']=sum(len(s) for s in schedule[k]['selected'])
        t['verified']=sum(both)
        # One 3 V radio for each of 32 owners. Five slots in each of
        # two waves even if an owner is deferred. Charge every logical
        # reply at its full duration, regardless of reception.
        t['logical_replies']=len(schedule[k]['changed'])
        assert t['logical_replies']==(4 if k in ('AP','PA') else 2)
        t['receive_uJ']=32*2*5*3*5.2*1.10
        t['replies_uJ']=t['logical_replies']*3*4.8*0.004*(46+12)
        t['total_uJ']=t['receive_uJ']+t['replies_uJ']
        t['per_scheduled_uJ']=t['total_uJ']/t['scheduled']
        t['per_verified_uJ']=24*t['total_uJ']/t['verified']
        summary[k]=dict(t)
        vectors[k]=both
    common={}
    for a,m in [('AP','OM'),('PA','PM')]:
        results={}
        for k in [a,m]:
            flags=[]; fixed=[]
            for b in blocks:
                old=due[b,a,0]&due[b,m,0]
                core=due[b,a,1]&due[b,m,1]
                assert old==set(range(8)) and len(core)==12 and core==due[b,m,1]
                changed={(w,i) for w,ids in [(0,old),(1,core)] for i in ids
                         if radio_owners[b,a,w,i]!=radio_owners[b,m,w,i]}
                assert changed=={(0,1),(1,26)}
                flags.append(int(old<=ok[b,k,0] and core<=ok[b,k,1]))
                fixed.append(int(old-{1}<=ok[b,k,0] and core-{26}<=ok[b,k,1]))
            results[k]={'on_same_radio18':sum(fixed),'blocks':flags,'count':sum(flags),
                        'extra_only_shortfall':sum(flags)-summary[k]['complete']}
        results['test']=binary([x-y for x,y in zip(results[a]['blocks'],results[m]['blocks'])])
        results['rotations']=[sum(int(index[b,a]['credited'])-int(index[b,m]['credited'])
                                  for b in blocks if int(index[b,a]['rotation'])==rot)
                              for rot in range(4)]
        common[a+'-'+m]=results
    gaps={}
    for radio in 'CEFG':
        active=[t for t in tab('data_positions') if t['position']!='6' and t['active']=='1' and t['board']==radio]
        moves=[t for t in tab('movers') if t['board']==radio]
        gaps[radio]=dict(positions=len(active),missing=sum(t['hit']=='0' for t in active),
                         notices=len(moves),incomplete=sum(t['valid']=='0' for t in moves))
    problems={}
    for k in ('PM','PA'):
        assert summary[k]['old']==192
        problems[k]=dict(Counter(r[3] for b in blocks for r in missed[b,k]))
        assert all(r[0]==1 for b in blocks for r in missed[b,k])
    # Apply an identical index draw to all six episodes in the block.
    pairs=(('AP','O'),('AP','OM'),('PA','PO'),('PA','PM'))
    deltas={a+'-'+m:[] for a,m in pairs}
    def gain(a,m,s):
        return 100*(1-summary[a]['total_uJ']*s[m]/(summary[m]['total_uJ']*s[a]))
    def totals(ix):
        return {k:sum(v[i] for i in ix) for k,v in vectors.items()}
    rng=Random(seed)
    for _ in range(draws):
        ix=rng.choices(range(24),k=24)
        s=totals(ix)
        for a,m in pairs:
            deltas[a+'-'+m].append(gain(a,m,s))
    overall=totals(range(24))
    for a,m in pairs:
        name=a+'-'+m
        z=sorted(deltas[name])
        omit=[gain(a,m,totals([i for i in range(24) if int(index[i+1,a]['rotation'])!=r]))
              for r in range(4)]
        deltas[name]=dict(scheduled=100*(1-summary[a]['per_scheduled_uJ']/summary[m]['per_scheduled_uJ']),
                          observed=gain(a,m,overall),percentile95=[z[2499],z[97499]],
                          omit_one_rotation=omit)
    return dict(seed=seed,resamples=draws,summary=summary,common20=common,
                radio=gaps,old_copy_misses=problems,reduction_percent=deltas)

if __name__=='__main__':
    import sys
    path=here/'results.json'
    ans=json.dumps(compute(),indent=2,sort_keys=True)+'\n'
    if sys.argv[1:]==['--save']:
        path.write_text(ans,encoding='utf8',newline='\n')
    elif sys.argv[1:]:
        raise SystemExit('Usage: python check.py [--save]')
    assert path.read_text('utf8')==ans
    print('236 bytes: 24 blocks, shared obligations and modeled energy verified.')
