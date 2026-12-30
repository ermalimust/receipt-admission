"""ID 41 block contrasts and on-air diagnostics. Uses Python 3.12 standard library."""
from pathlib import Path
import argparse, csv, hashlib, io, json, math, random
from collections import Counter,defaultdict
from statistics import median
import replay41 as replay
import positions41 as trace
HERE=Path(__file__).resolve().parent
O,OM,AP,PR=MODES=replay.MODES
def check_order(allcases):
    pool=[(r,tuple(MODES[k] for k in order)) for r in range(4)
          for order in ((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))]
    pool.sort(key=lambda z:hashlib.sha256(('ID41.61.'+str(z)).encode('ascii')).digest())
    assert len(allcases)==68
    design=[(0,MODES)]+pool
    for j,c in enumerate(allcases):
        block=j//4
        rot,order=design[block]
        mode=order[j%4]
        idx=j+1-(4 if block else 0)
        stage='formal' if block else 'smoke'
        run=c['run']
        assert (stage,idx,max(block,1),rot,mode)==tuple(run[k] for k in ('stage','index','block','rotation','mode'))
        pid=0x61000000 | (rot<<16) | (MODES.index(mode)<<12) | (run['retry']<<8) | ((200 if block else 64)+idx)
        assert 0<=run['retry']<=15 and run['id']==f'{pid:08x}'
    byrot=Counter((r,t) for r,order in pool for t in order)
    successive=Counter((r,a,b) for r,t in pool for a,b in zip(t,t[1:]))
    assert set(byrot.values())=={4} and len(successive)==48 and set(successive.values())=={1}

def analyze_case(case):
    run=case['run']
    status,_=replay.episode(case)
    p,rr,m=trace.reconstruct(case)
    assert len(m)==2
    assert len(rr)==status['next_due']+status['old_due']
    successes=[r for r in rr if r['result']=='verified']
    assert len(successes)==status['old']+status['next']
    assert all(x['requested']<=x['valid'] and x['installed']<=x['requested'] for x in m)
    stats={k:sum(x[k] for x in m) for k in ('valid','requested','installed','private_seen','trigger')}
    assert stats['installed']==status['installed'] and stats['private_seen']==status['new_private']
    # Pre-service Bluetooth setup can retry before all four radios are ready.
    devices=case['events']
    g=devices['gateway']
    barrier=replay.one(g,'REGISTRY_BARRIER')[1]
    errors=[(k,r) for k,d in devices.items() for r in replay.events(d,'ERROR')]
    before=sum(k=='gateway' and r[1]<barrier and r[3]==2 for k,r in errors)
    assert len(errors)==status['errors']
    assert all(replay.one(d,'EPISODE_CLOSED')[2]==0 for d in devices.values())
    info=dict(id=run['id'],retry=run['retry'],**status,
              notices_to_movers=stats['valid'],requests=stats['requested'],old_triggers_at_movers=stats['trigger'],
              setup_errors=before,other_errors=len(errors)-before,
              timely=sum(r['end_upper_ms']<=r['limit_ms']for r in successes),
              rejected=sum(r['result']=='rejected' for r in rr),
              unassembled=sum(r['result']=='unassembled' for r in rr),
              mismatch=sum(r['mask_differs'] for r in rr))
    assert len(successes)+info['rejected']+info['unassembled']==len(rr)
    for a in p:
        assert a['observation']!='delivered_trace_mismatch'
        if a['active'] and not a['hit']:assert a['observation'] not in ('no_trace','delivered')
    keys=('cpp_us','solve_ns','pack_ns','validate_ns','ready_to_checked_ns','gap_to_write_ns','transfer_ns')
    info.update({k:case['timing'][k] for k in keys})
    return info,p,rr,m

def exact(x):
    plus=sum(v>0 for v in x)
    minus=sum(v<0 for v in x)
    m=plus+minus
    p=min(1.0,2*sum(math.comb(m,i) for i in range(1+min(plus,minus)))/2**m)
    return dict(first_only=plus,second_only=minus,tied=len(x)-m,p=p)

def intervals(vectors):
    # Reuse each sampled set of block indices across all contrasts.
    rng=random.Random(61041)
    n=16
    assert all(len(row)==n for row in vectors.values())
    results={k:[] for k in vectors}
    for j in range(100000):
        take=rng.choices(range(n),k=n)
        for k,v in vectors.items():
            results[k].append(sum(v[i] for i in take))
    out={}
    for k,arr in results.items():
        arr.sort()
        out[k]=[sum(vectors[k])/n,arr[2499]/n,arr[97499]/n]
    return out

def stats(cases):
    check_order(cases)
    rows=[];positions=[];receipts=[];changes=[]
    for c in cases:
        row,p,q,m=analyze_case(c)
        rows.append(row)
        if row['stage']=='formal':
            positions+=p;receipts+=q;changes+=m
    formal=rows[4:]
    by={(r['mode'],r['block']):r for r in formal}
    assert len(by)==64
    def diff(first,second,column):
        return [by[first,i][column]-by[second,i][column] for i in range(1,17)]
    pairs=[(AP,O),(AP,OM),(PR,AP)]
    cols=['next','old','complete','notices_to_movers','installed','new_private']
    vec={a+'-'+b+'_'+col:diff(a,b,col) for a,b in pairs for col in cols}
    boot=intervals(vec)
    mcnemar={a+'-'+b:exact(diff(a,b,'complete')) for a,b in pairs}
    visits=trace.summary(cases[4:])
    summaries={}
    for f in MODES:
        subset=[r for r in formal if r['mode']==f]
        assert len(subset)==16
        fields=list(subset[0])[7:]
        result={k:sum(r[k] for r in subset) for k in fields if not k.endswith(('_ns','_us'))}
        for col in ['cpp_us','solve_ns','pack_ns','validate_ns','ready_to_checked_ns','gap_to_write_ns','transfer_ns']:
            values=[r[col] for r in subset]
            result[col]=[min(values),median(values),max(values)]
        summaries[f]=result
    return rows,positions,receipts,changes,dict(by_method=summaries,paired_means95=boot,episode_tests=mcnemar,
        descriptive=evidence(rows,positions,receipts,changes),traces=visits,old_pr_copies=copies(positions,receipts,changes),frame_bytes=overhead(cases),
        retries=sum(r['retry'] for r in formal),
        setup_episodes=sum(r['setup_errors']>0 for r in formal),
        setup_blocks=sorted({r['block'] for r in formal if r['setup_errors']}),
        deadlines={str(a):deadline_summary([r for r in receipts if r['limit_ms']==a and r['result']=='verified'])for a in (300,400,800)})

def deadline_summary(items):
    return dict(verified=len(items),late=sum(x['end_upper_ms']>x['limit_ms'] for x in items),
                latest_local_ms=max((x['end_upper_ms'] for x in items),default=None))

def evidence(rows,ps,receipts,changes):
    formal=[r for r in rows if r['stage']=='formal']
    out={}
    # These are descriptive counts by role and scheduled position. The block
    # remains the independent unit in all paired comparisons.
    active=[p for p in ps if p['position']!=6 and p['active']]
    grouped=defaultdict(list)
    for p in active:
        grouped[p['trial'],p['wave'],p['position']].append(p)
    all_words=[]
    for (trial,w,s),members in sorted(grouped.items()):
        if s not in (2,3):continue
        assert len(members)==4
        if any(m['hit'] for m in members):continue
        z,=[r for r in formal if r['id']==trial]
        all_words.append(dict(index=z['index'],mode=z['mode'],wave=w,position=s,
             failed_null=sum(m['observation']=='failed_null' for m in members),
             neither=sum(m['observation']=='neither' for m in members),
             old=z['old'],next=z['next']))
    out['four_radio_shared_gaps']=all_words
    out['board_wave']={}
    for name in MODES:
        out['board_wave'][name]={}
        for e in (0,1):
            v=[p for p in active if p['mode']==name and p['wave']==e]
            m=[r for r in receipts if r['mode']==name and r['wave']==e]
            v0=[p for p in v if not p['hit']]
            out['board_wave'][name][str(e)]=dict(n=len(v),missing=len(v0),
                coincident=sum(sum(1-q['hit'] for q in grouped[p['trial'],e,p['position']])>1 for p in v0),
                status=Counter(p['observation'] for p in v),
                receipts=Counter(r['result'] for r in m),old_mask=sum(r['mask_differs'] for r in m),
                no_complete_notice=sum(1-r['valid']for r in changes if r['mode']==name))
    out['overall_host_ms']={}
    for k in ('cpp_us','solve_ns','pack_ns','validate_ns','ready_to_checked_ns','gap_to_write_ns','transfer_ns'):
        v=[r[k] for r in formal]
        out['overall_host_ms'][k]=[round(x/(1000 if k=='cpp_us'else 1000000),6) for x in (min(v),median(v),max(v))]
    out['ready_over_300ms']=[
        dict(index=r['index'],mode=r['mode'],solver_kernel_us=r['cpp_us'],
             subprocess_ns=r['solve_ns'],ready_to_checked_ns=r['ready_to_checked_ns'])
        for r in formal if r['ready_to_checked_ns']>300000000]
    return out


def copies(positions,receipts,changes):
    ps=defaultdict(dict)
    for r in positions:
        if r['mode']=='PR' and not r['wave'] and r['position']!=6:
            ps[r['trial'],r['board']][r['position']]=r['hit']
    assert len(ps)==64
    stats=Counter()
    movers={(r['trial'],r['board']):r for r in changes if r['mode']=='PR'}
    old=Counter((r['trial'],r['board']) for r in receipts if r['mode']=='PR' and not r['wave'] and r['result']=='verified')
    new=Counter((r['trial'],r['board']) for r in receipts if r['mode']=='PR' and r['wave'] and r['result']=='verified')
    for k,p in ps.items():
        assert set(p) in ({0,1,2,3},{2,3,4,5})
        a=0 if 0 in p else 4
        for j,t in ((2,'shared'),(a,'private')):
            suffix=('both'if p[j] and p[j+1] else 'first_only' if p[j] else 'second_only' if p[j+1] else 'neither')
            stats[t+'_'+suffix]+=1
            if j==2 and k in movers:
                stats['moving_shared_'+suffix]+=1
                if suffix=='second_only':
                    stats['second_valid']+=movers[k]['valid']
                    stats['second_private_seen']+=movers[k]['private_seen']
                    stats['second_new_verified']+=new[k]
        if (not p[2] or not p[a]) and old[k]>0:
            stats['old_boards_requiring_second']+=1
            stats['old_receipts_requiring_second']+=old[k]
    return dict(stats)

def overhead(cases):
    layout={}
    for item in cases:
        mode=item['run']['mode']
        raw=[len(replay.buf(r)) for r in replay.events(item['events']['gateway'],'TX_QUEUED')]
        assert len(raw)==14
        n=sum(1 for x in raw[:6] if x>5)
        packets=sum(x for x in raw[:6] if x>5)
        v=dict(application=packets-16*n,nonempty_wire=packets,with_padding=sum(raw[:6]),next=raw[7:13])
        assert layout.setdefault(mode,v)==v
    diff={k:layout[PR][k]-layout[AP][k] for k in ('application','nonempty_wire','with_padding')}
    assert list(diff.values())==[613,645,635]
    assert all(q['next']==layout[AP]['next'] for q in layout.values())
    layout['PR_minus_AP']=diff
    return layout

def dump_csv(items):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(items)
    return out.getvalue()

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--write',action='store_true',help='Regenerate the derived files in this directory.')
    args=arg.parse_args()
    if not __debug__:arg.error('Enable assertions.')
    d=replay.cases()
    ep,ps,rs,ch,ans=stats(d)
    files={'results.json':json.dumps(ans,indent=2,sort_keys=True,allow_nan=False)+'\n'}
    for name,items in [('by_episode',ep),('data_positions',ps),('receipts',rs),('movers',ch)]:
        files[name+'.csv']=dump_csv(items)
    for name,data in files.items():
        p=HERE/name
        if args.write:p.write_text(data,encoding='utf8',newline='\n')
        else:assert p.read_text(encoding='utf8')==data,name
    for mode,x in ans['by_method'].items():
        print(mode,'old',x['old'],'new',x['next'],'complete',x['complete'],'timely',x['timely'])
    print('16 complete matched blocks checked. Commissioning is separate.')
if __name__=='__main__':main()
