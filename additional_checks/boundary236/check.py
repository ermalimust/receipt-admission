"""Matched six-condition radio test at B=236. Python standard library only.

The unit of resampling is a whole six-episode block. Each radio can host
multiple owners. Verify the logical placement and the reported outcomes
without requiring identifiers, received packet bytes or device credentials.
"""
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median
import csv, hashlib, json, math, random

HERE=Path(__file__).resolve().parent
O,OM,AP,PO,PM,PA=MODES=('O','OM','AP','PO','PM','PA')
SCHEDULE=json.loads((HERE/'schedule.json').read_text(encoding='utf8'))

def records(name):
    def convert(key,value):
        if key in ('id','stage','trial','mode','board','observation','result'):
            return value
        if not value:
            return None
        return float(value) if key=='end_upper_ms' else int(value)
    with (HERE/(name+'.csv')).open(encoding='utf8',newline='') as f:
        return [{k:convert(k,v) for k,v in r.items()} for r in csv.DictReader(f)]

def lengths(layout,wave):
    private,shared,other=layout['frame_lengths'][wave]
    assert max(private,other)<=233
    if wave:
        assert (private,shared,other)==(233,252,233)
        return [16+private,5,249,16+shared-233,16+other,5,26]
    assert shared<=233
    return [length for v in (private,shared,other)
            for length in (v+16,v+16 if layout['copies'] else 5)]+[26]

def verify_layouts():
    assert set(SCHEDULE)==set(MODES)
    for j,k in enumerate(MODES):
        v=SCHEDULE[k]
        assert v['copies']==(j>=3)
        assert v['initial']==[0,0,1,1]*8
        assert v['changed']==[i for i in range(32) if v['initial'][i]!=v['requested'][i]]
        assert sorted(sum(v['assigned'],[]))==list(range(32))
        assert v['selected'][0]==list(range(8))
        assert len(v['selected'][1])==(10,12,14)[j%3]
        for wave in [0,1]:
            groups=v['groups'][wave]
            selected=sum(groups,[])
            labels=v['requested'] if wave else v['initial']
            assert sorted(set(selected))==v['selected'][wave]
            assert all([i for i in selected if labels[i]==g]==groups[g] for g in range(2))
        assert [len(set((v['initial'][i],v['requested'][i]) for i in group))
                for group in v['assigned']]==[1]*4
        shifts=v['old_body_shift']
        assert shifts==(0,19,19)[j%3]
        assert sum(v['frame_lengths'][0])==v['packing'][0][0]+shifts
        assert sum(v['frame_lengths'][1])==v['packing'][1][0]
        assert v['score']==[len(v['selected'][1]),sum(a[0] for a in v['packing'])+46*len(v['changed'])]
    assert set(SCHEDULE[AP]['selected'][1])-set(SCHEDULE[OM]['selected'][1])=={1,20}
    assert set(SCHEDULE[O]['selected'][1]).isdisjoint(SCHEDULE[AP]['selected'][1])

def validate_records(rows,pos,rc,changes):
    # The six commissioning summaries are deliberately excluded below.
    episodes={x['id']:x for x in rows[6:]}
    assert len(episodes)==len(rows)-6
    pp=defaultdict(dict)
    rr=defaultdict(dict)
    cm=defaultdict(dict)
    for a in pos+rc+changes:
        run=episodes[a['trial']]
        assert all(a[k]==run[k] for k in ['stage','block','rotation','mode'])
        assert a['usb']==1 and a['board'] in list('CEFG')
        ix=('CEFG'.index(a['board'])+run['rotation'])%4
        assert a['owners']==len(SCHEDULE[run['mode']]['assigned'][ix])
        g=(a['trial'],a['board'])
        if 'position' in a:
            assert (a['wave'],a['position']) not in pp[g]
            pp[g][a['wave'],a['position']]=a
        elif 'owner' in a:
            assert (a['wave'],a['owner']) not in rr[g]
            rr[g][a['wave'],a['owner']]=a
        else:
            assert a['board'] not in cm[a['trial']]
            cm[a['trial']][a['board']]=a
    assert set(pp)=={(t,b) for t in episodes for b in 'CEFG'}
    assert set(rr)<=set(pp)
    # peer_index only affects which event index is used to categorize
    # a missing report. It never supplies any observation or acceptance.
    for t,ep in episodes.items():
        anchored=[]
        for board in 'CEFG':
            items=list(pp[t,board].values())
            rx={a['wave']for a in items if a['hit']}
            assert {a['peer_index']for a in items}=={int(not rx)}
            if rx=={0,1}:
                anchored.append(board)
            if not rx:
                assert all(a['observation']in ('failed_null','neither','outside_mask')for a in items)
                assert all(a['result']=='unassembled' for a in rr[t,board].values())
                assert all(any(a['wave']==i and a['observation']=='failed_null'for a in items)for i in (0,1))
        if any(a['peer_index'] for k in 'CEFG' for a in pp[t,k].values()):
            assert len(anchored)==3
        mode=ep['mode']
        cfg=SCHEDULE[mode]
        assert len(cm[t])==2
        assert ep['setup_errors']+ep['other_errors']==ep['errors']
        assert ep['logical_acks']==ep['responses']*len(cfg['changed'])//2
        assert ep['ack_due']==len(cfg['changed'])
        assert ep['ready_to_checked_ns']==ep['solve_ns']+ep['pack_ns']+ep['validate_ns']
        assert 0<=ep['responses']<=2
        count=Counter()
        success=[set(),set()]
        for i,b in enumerate('CEFG'):
            group=cfg['assigned'][(i+ep['rotation'])%4]
            z,y=[cfg[k][group[0]] for k in ['initial','requested']]
            p=pp[t,b]
            records=rr[t,b]
            move=cm[t].get(b)
            assert (z!=y)==bool(move)
            active=z
            if move:
                assert 0<=move['installed']<=move['requested']<=move['valid']<=1
                if move['installed']:
                    active=y
                assert move['trigger']==p[0,6]['hit']
                assert not move['valid'] or any(p[0,v]['hit'] for v in (2,3) if (0,v) in p)
                assert move['private_seen']==p[1,4*y]['hit']
                for key,field in [('valid','notices_to_movers'),('installed','installed'),
                                  ('requested','requests'),('private_seen','new_private'),
                                  ('trigger','old_triggers_at_movers')]:
                    count[field]+=move[key]
            expected_positions=set()
            expected_receipts=set()
            for e in (0,1):
                requested=y if e else z
                label=active if e else z
                needed={j for j in group if j in cfg['selected'][e]}
                lengths_by_pos=lengths(cfg,e)
                wanted=[j for j,n in enumerate(lengths_by_pos)
                        if n>5 and j//2 in (2*requested,1,3)]
                expected_positions.update((e,j) for j in wanted)
                expected_receipts.update((e,o) for o in needed)
                missing=off=0
                seen=set()
                for j in wanted:
                    a=p[e,j]
                    assert a['length']==lengths_by_pos[j]
                    assert a['active']==int(j//2 in (2*label,1,3))
                    assert 0<=a['hit']<=a['active']
                    assert bool(a['hit'])==(a['rssi'] is not None)==(a['observation']=='delivered')
                    if a['hit']:
                        seen.add(j)
                    elif j!=6:
                        missing+=a['active']
                        off+=1-a['active']
                if e or not cfg['copies']:
                    complete=missing+off==0
                else:
                    complete=bool({2,3}&seen and {4*z,4*z+1}&seen)
                for o in needed:
                    v=records[e,o]
                    assert v['scheduled']==len(needed)
                    assert (v['mask_differs'],v['active_gaps'],v['off_mask'])==(int(requested!=label),missing,off)
                    assert v['limit_ms']==(800 if e else 300+100*z)
                    assert v['result'] in ('verified','unassembled','rejected')
                    count[v['result']]+=1
                    count['mismatch']+=v['mask_differs']
                    assert complete==(v['result']=='verified')
                    if complete:
                        assert v['end_upper_ms']>0
                        count['timely']+=v['end_upper_ms']<=v['limit_ms']
                        success[e].add(o)
                    else:
                        assert v['end_upper_ms'] is None
            assert set(p)==expected_positions and set(records)==expected_receipts
        for k in ['notices_to_movers','installed','requests','new_private','old_triggers_at_movers',
                  'timely','rejected','unassembled','mismatch']:
            assert ep[k]==count[k],(t,k)
        assert ep['restored']<=ep['installed']
        for e,key in enumerate(('old','next')):
            assert ep[key+'_due']==len(cfg['selected'][e])
            assert ep[key]==len(success[e])
        assert ep['complete']==int(ep['old']==8 and ep['next']==ep['next_due'])
        assert ep['old_all']==int(ep['old']==8)
        assert ep['credited']==ep['old_all']*ep['next']
        for k,s in [('common',set(SCHEDULE[OM]['selected'][1])),('extra',{1,20})]:
            assert ep[k]==len(success[1]&s)
            assert ep['credited_'+k]==ep['old_all']*ep[k]
        if mode in (AP,PA):
            assert ep['extra'] in (0,2)
            assert sum({1,20}<=set(g) for g in cfg['assigned'])==1

def check_order(allcases,partial=False):
    pool=[(r,tuple(MODES[k] for k in order)) for r in range(4)
          for order in [tuple((v+j)%6 for v in (0,1,5,2,4,3)) for j in range(6)]]
    pool.sort(key=lambda z:hashlib.sha256(('ID41.63.'+str(z)).encode('ascii')).digest())
    assert 6<len(allcases)<=150 if partial else len(allcases)==150
    design=[(0,MODES)]+pool
    for j,c in enumerate(allcases):
        block=j//6
        rot,order=design[block]
        mode=order[j%6]
        idx=j+1-(6 if block else 0)
        stage='formal' if block else 'smoke'
        run=c
        assert (stage,idx,max(block,1),rot,mode)==tuple(run[k] for k in ('stage','index','block','rotation','mode'))
        pid=0x63000000 | (rot<<16) | (MODES.index(mode)<<12) | (run['retry']<<8) | ((32 if block else 0)+idx)
        assert 0<=run['retry']<=15 and run['id']==f'{pid:08x}'
    byrot=Counter((r,t) for r,order in pool for t in order)
    successive=Counter((r,a,b) for r,t in pool for a,b in zip(t,t[1:]))
    assert set(byrot.values())=={6} and len(successive)==120 and set(successive.values())=={1}

def exact(x):
    plus=sum(v>0 for v in x)
    minus=sum(v<0 for v in x)
    m=plus+minus
    p=min(1.0,2*sum(math.comb(m,i) for i in range(1+min(plus,minus)))/2**m)
    return dict(first_only=plus,second_only=minus,tied=len(x)-m,p=p)

def intervals(vectors):
    # Reuse each sampled set of block indices across all contrasts.
    rng=random.Random(63041)
    n=24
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

def stats(rows,pos,rc,changes):
    formal=rows[6:]
    d={(x['mode'],x['block']):x for x in formal}
    assert len(d)==144
    by={}
    for k in MODES:
        v=[x for x in formal if x['mode']==k]
        assert len(v)==24
        s={j:sum(x[j]for x in v)for j in v[0] if isinstance(v[0][j],int) and j not in ('block','index','rotation','cpp_us')and not j.endswith('_ns')}
        s['extra_two_together']=sum(x['extra']==2 for x in v)
        s['affected_by_setup']=sum(x['setup_errors']>0 for x in v)
        if k in MODES[3:]:
            s['copies']=copies(pos,rc,changes,k)
        by[k]=s
    pairs=[(PO,O),(PM,OM),(PA,AP),(AP,OM),(PA,PM),(AP,O),(PA,PO)]
    def vec(a,b,col):return [d[a,j][col]-d[b,j][col]for j in range(1,25)]
    comparisons={a+'-'+b+'_'+col:vec(a,b,col) for a,b in pairs
        for col in ['old_all','credited','old','next','complete','common','credited_common','notices_to_movers']}
    pct=intervals(comparisons)
    paired={}
    for nm,arr in comparisons.items():
        binary=nm.endswith(('_old_all','_complete'))
        paired[nm]=dict(sum_difference=sum(arr),mean_lo_hi=pct[nm],sign=exact(arr)if binary else
            dict(first_higher=sum(x>0 for x in arr),second_higher=sum(x<0 for x in arr),tied=arr.count(0)),
            loo_range=[(sum(arr)-max(arr))/23,(sum(arr)-min(arr))/23])
    durations={k:[min(t),median(t),max(t)] for k in ['cpp_us','ready_to_checked_ns','solve_ns','pack_ns','validate_ns','transfer_ns','gate_ns']
        for t in [[x['ready_to_checked_ns']+x['transfer_ns']if k=='gate_ns'else x[k] for x in formal]]}
    totals=summary(pos,rc,changes)
    assert sum(by[k]['old']+by[k]['next'] for k in MODES)==totals['all']['verified']
    assert sum(by[k]['timely']for k in MODES)==totals['all']['timely']
    return dict(by_method=by,paired=paired,times=durations,
                counts=totals,traffic=overhead())

def copies(positions,receipts,changes,mode):
    ps=defaultdict(dict)
    for r in positions:
        if r['mode']==mode and not r['wave'] and r['position']!=6:
            ps[r['trial'],r['board']][r['position']]=r['hit']
    assert len(ps)==96
    stats=Counter()
    movers={(r['trial'],r['board']):r for r in changes if r['mode']==mode}
    old=Counter((r['trial'],r['board']) for r in receipts if r['mode']==mode and not r['wave'] and r['result']=='verified')
    new=Counter((r['trial'],r['board']) for r in receipts if r['mode']==mode and r['wave'] and r['result']=='verified')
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

def summary(pos,rr,mov):
    metrics=defaultdict(Counter)
    def split(x):
        yield 'all'
        yield 'board_'+x['board']
        yield x['mode']
        yield 'wave_'+str(x['wave'])
    affected=Counter((x['trial'],x['wave'],x['position']) for x in pos if x['active'] and not x['hit'] and x['position']!=6)
    for x in pos:
        if x['position']==6:
            t=metrics['triggers']
            t['n']+=1;t['lost']+=1-x['hit']
            continue
        for g in list(split(x))+['pos_'+str(x['position']),f"w{x['wave']}_pos{x['position']}",f"{x['board']}_pos{x['position']}"]:
            t=metrics[g]
            t['planned']+=1
            t['off_mask']+=1-x['active']
            t['active']+=x['active']
            t['missing']+=x['active']-x['hit']
            t['common']+=int(x['active'] and not x['hit'] and affected[x['trial'],x['wave'],x['position']]>1)
            if x['active']:t[x['observation']]+=1
    for x in rr:
        for g in list(split(x))+['due_'+str(x['limit_ms']),x['mode']+'_'+x['board']]:
            t=metrics[g]
            t['admitted']+=1
            t[x['result']]+=1
            t['max_selected_on_board']=max(t['max_selected_on_board'],x['scheduled'])
            t['max_owners']=max(t['max_owners'],x['owners'])
            if x['result']=='verified':
                t['timely']+=int(x['end_upper_ms']<=x['limit_ms'])
                t['latest_upper_ms']=max(t['latest_upper_ms'],x['end_upper_ms'])
            else:
                t['not_verified']+=1
                t['other_mask']+=x['mask_differs']
    for board in 'CEFG':
        sig=[x['rssi'] for x in pos if x['board']==board and x['active'] and x['hit'] and x['position']!=6]
        if sig: metrics['board_'+board]['received_median_dBm']=median(sig)
    metrics['changes']=dict(n=len(mov),**{k:sum(r[k] for r in mov)for k in ('valid','requested','installed','private_seen','trigger')})
    metrics['events']=dict(affected=len(affected),multiple=sum(v>1 for v in affected.values()))
    return dict(metrics)


def overhead():
    layout={}
    for mode in MODES:
        raw=lengths(SCHEDULE[mode],0)+lengths(SCHEDULE[mode],1)
        assert len(raw)==14
        n=sum(1 for x in raw[:6] if x>5)
        packets=sum(x for x in raw[:6] if x>5)
        v=dict(application=packets-16*n,nonempty_wire=packets,with_padding=sum(raw[:6]),next=raw[7:13])
        assert layout.setdefault(mode,v)==v
    for a,b,k0 in zip(MODES[:3],MODES[3:],(660,591,595)):
        assert all(SCHEDULE[a][k]==SCHEDULE[b][k] for k in SCHEDULE[a] if k!='copies')
        assert all(layout[k]['next']==[249,5,249,35,249,5] for k in MODES)
        t={k:layout[b][k]-layout[a][k]for k in ('application','nonempty_wire','with_padding')}
        assert list(t.values())==[k0,k0+48,k0+33]
        layout[b+'_minus_'+a]=t
    return layout

def main():
    if not __debug__:
        raise SystemExit('Please enable assertions.')
    verify_layouts()
    args=[records(n) for n in ['by_episode','data_positions','receipts','movers']]
    check_order(args[0])
    validate_records(*args)
    ans=stats(*args)
    assert json.loads((HERE/'results.json').read_text(encoding='utf8'))==ans
    for k,v in ans['by_method'].items():
        print(k,'old',v['old'],'new',v['next'],'all old',v['old_all'],
              'credit',v['credited'],'complete',v['complete'])
    print('144 formal episodes checked across 24 balanced blocks. Six pilots excluded.')

if __name__=='__main__':
    main()
