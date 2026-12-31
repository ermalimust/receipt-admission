"""Verify the 217-byte radio trial from the public schedule, outcomes,
positions and timing bounds. No external dependencies, no device access.
"""
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median
import csv, hashlib, json, math, random

HERE=Path(__file__).resolve().parent
OM,AP,PM,PA,BM,BA=MODES=('OM','AP','PM','PA','BM','BA')
CORE={4,25,26,28}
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
    assert max(private,other,shared)<=233
    return [length for v in (private,shared,other)
            for length in (v+16,v+16 if layout['copies'][wave] else 5)]+[26]

def verify_layouts():
    assert set(SCHEDULE)==set(MODES)
    for j,k in enumerate(MODES):
        v=SCHEDULE[k]
        assert v['copies']==[int(j>=2),int(j>=4)]
        assert v['assigned']==SCHEDULE[OM]['assigned'] and [len(g) for g in v['assigned']]==[14,2,1,15]
        assert v['changed']==([1,20,26] if j%2 else [26])
        assert v['frame_lengths']==[[178+2*(j%2),233,178+2*(j%2)],[220,225,220]]
        assert all(v[q]==SCHEDULE[MODES[j%2]][q] for q in v if q!='copies')
        assert v['initial']==[0,0,1,1]*8
        assert v['changed']==[i for i in range(32) if v['initial'][i]!=v['requested'][i]]
        assert sorted(sum(v['assigned'],[]))==list(range(32))
        assert v['selected'][0]==list(range(8))
        assert len(v['selected'][1])==(10,12)[j%2]
        for wave in [0,1]:
            groups=v['groups'][wave]
            selected=sum(groups,[])
            labels=v['requested'] if wave else v['initial']
            assert sorted(set(selected))==v['selected'][wave]
            assert all([i for i in selected if labels[i]==g]==groups[g] for g in range(2))
        assert [len(set((v['initial'][i],v['requested'][i]) for i in group))
                for group in v['assigned']]==[1]*4
        shifts=v['old_body_shift']
        assert shifts==0
        assert sum(v['frame_lengths'][0])==v['packing'][0][0]+shifts
        assert sum(v['frame_lengths'][1])==v['packing'][1][0]
        assert v['score']==[len(v['selected'][1]),sum(a[0] for a in v['packing'])+46*len(v['changed'])]
    assert set(SCHEDULE[AP]['selected'][1])&set(SCHEDULE[OM]['selected'][1])==CORE

def validate_records(rows,pos,rc,changes):
    # All six commissioning episodes are checked but reported separately.
    episodes={x['id']:x for x in rows}
    assert len(episodes)==len(rows)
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
        assert len(cm[t])==1+(mode in (AP,PA,BA))
        assert ep['setup_errors']+ep['other_errors']==ep['errors']
        assert ep['logical_acks']==sum(v['reply_seen']*v['logical_moves'] for v in cm[t].values())
        assert ep['responses']==sum(v['reply_seen'] for v in cm[t].values())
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
                assert move['logical_moves']==len(group)
                assert move['reply_seen'] in (0,1)
                assert move['private_seen']==any(p[1,v]['hit'] for v in [4*y,4*y+1] if (1,v) in p)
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
                if not cfg['copies'][e]:
                    complete=missing+off==0
                else:
                    complete=bool({2,3}&seen and {4*requested,4*requested+1}&seen)
                for o in needed:
                    v=records[e,o]
                    assert v['scheduled']==len(needed)
                    assert (v['mask_differs'],v['active_gaps'],v['off_mask'])==(int(requested!=label),missing,off)
                    assert v['limit_ms']==(800 if e else 300+100*z)
                    assert v['result'] in ('verified','unassembled','rejected')
                    count[v['result']]+=1
                    count['mismatch']+=v['mask_differs']
                    if v['result']=='verified':
                        assert complete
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
        assert ep['common']==len(success[1]&CORE)
        assert ep['common_all']==int(ep['old_all'] and CORE<=success[1])
        assert ep['timely']==ep['old']+ep['next']

def check_order(allcases,partial=False):
    pool=[(r,tuple(MODES[k] for k in order)) for r in range(4)
          for order in [tuple((v+j)%6 for v in (0,1,5,2,4,3)) for j in range(6)]]
    pool.sort(key=lambda z:hashlib.sha256(('ID41.64.'+str(z)).encode('ascii')).digest())
    assert 6<=len(allcases)<=150 if partial else len(allcases)==150
    design=[(0,MODES)]+pool
    protocol=HERE/'protocol.md'
    external=HERE.parents[1]/'protocols/delivery217.md'
    if external.exists():
        assert external.read_bytes()==protocol.read_bytes()
    assert hashlib.sha256(protocol.read_bytes()).hexdigest()=='1ec2233fc7c8fd18e0890dea05cbfe8145e12ea87ca57450cd84ead9e725df3f'
    for k,line in enumerate(protocol.read_text('utf8').split('---:|---:|:---\n')[1].splitlines(),1):
        block,r,names=line.split(' | ')
        assert k==int(block) and (int(r),tuple(names.split(', ')))==design[k]
    assert k==24
    for j,c in enumerate(allcases):
        block=j//6
        rot,order=design[block]
        mode=order[j%6]
        idx=j+1-(6 if block else 0)
        stage='formal' if block else 'smoke'
        run=c
        assert (stage,idx,max(block,1),rot,mode)==tuple(run[k] for k in ('stage','index','block','rotation','mode'))
        pid=0x64000000 | (rot<<16) | (MODES.index(mode)<<12) | (run['retry']<<8) | ((32 if block else 0)+idx)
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
    rng=random.Random(64041)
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


def binom_interval(k,n):
    # Invert exact binomial tails. Each endpoint is a marginal proportion.
    def solve(j,node):
        lo,hi=0.,1.
        for _ in range(70):
            p=(lo+hi)/2
            tail=sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in range(j+1))
            if tail>node:lo=p
            else:hi=p
        return (lo+hi)/2
    return [0. if k==0 else solve(k-1,.975),1. if k==n else solve(k,.025)]

def paired(data):
    contrasts=[(BA,BM),(BA,PA),(BM,PM),(PA,PM),(AP,OM),(PA,AP),(PM,OM)]
    binary={'complete','common_all','old_all'}
    vectors={}
    out={}
    for a,b in contrasts:
        pair=a+'-'+b
        out[pair]={}
        for what in ('credited','complete','old_all','old','next','common_all'):
            v=[x[what]-y[what] for x,y in zip(data[a],data[b],strict=True)]
            vectors[pair,what]=v
            byrot=[sum(d for d,x in zip(v,data[a]) if x['rotation']==r) for r in range(4)]
            row=dict(differences=v,rotation_sums=byrot,
                     omit_one_rotation=[(sum(v)-d)/18 for d in byrot],
                     omit_one_block=[(sum(v)-d)/23 for d in v])
            if what in binary:
                row.update(exact(v))
                row['constant_difference']=len(set(v))==1
            out[pair][what]=row
    for (k,v),values in intervals(vectors).items():
        out[k][v]['estimate_lo_hi']=values
    # Exploratory projection using the same fixed radio model as the
    # independent analysis of the 236-byte run. The two waves use the same
    # number of listening positions with zero, three or six repeated frames.
    return out

def cost_table(data):
    def energy(logical):
        return 3*(5.2*32*2*5*1.10+4.8*logical*0.232)
    rng=random.Random(64041)
    keys=[(AP,OM),(PA,PM),(BA,BM)]
    ratio=energy(3)/energy(1)
    ys={k:[a['timely'] for a in rows] for k,rows in data.items()}
    samples={a:[] for a,b in keys}
    for _ in range(100000):
        take=rng.choices(range(24),k=24)
        counts={k:sum(v[i] for i in take)for k,v in ys.items()}
        for a,b in keys:
            samples[a].append(100*(1-ratio*counts[b]/counts[a]))
    out=dict(scheduled_reduction_pct=100*(1-ratio*18/20))
    for a,b in keys:
        zz=sorted(samples[a])
        out[a+'-'+b]=dict(verified_AP=sum(ys[a]),verified_OM=sum(ys[b]),
                          estimated_pct=100*(1-ratio*sum(ys[b])/sum(ys[a])),
                          interval_pct=[zz[2499],zz[97499]])
    return out

def profile(rows,pos,rc,movers):
    # Marker-only positions and triggers are outside the data denominator.
    data=[x for x in pos if x['position']<6]
    assert all(x['observation']!='delivered_trace_mismatch' for x in pos)
    def gaps(sub):
        active=[x for x in sub if x['active']]
        return {'active':len(active),'off_mask':len(sub)-len(active),
                'missed':sum(1-x['hit'] for x in active),
                'status':dict(Counter(x['observation'] for x in active))}
    bymode={k:sorted((v for v in rows if v['mode']==k),key=lambda x:x['block']) for k in MODES}
    table={}
    for k,r in bymode.items():
        t={key:sum(a[key]for a in r) for key in ('old','old_due','next','next_due','complete',
           'common','common_all','credited','old_all','timely','installed','requests','new_private','restored',
           'notices_to_movers','logical_acks','responses','ack_due','rejected','unassembled','mismatch',
           'setup_errors','other_errors')}
        t['count']=len(r)
        t['complete_binom95']=binom_interval(t['complete'],len(r))
        t['moving_radios']=sum(m['mode']==k for m in movers)
        t['data']=gaps([x for x in data if x['mode']==k])
        t['by_radio']={b:gaps([x for x in data if x['mode']==k and x['board']==b])for b in 'CEFG'}
        table[k]=t
    late={}
    for wave in (0,1):
        for mode in MODES:
            if not SCHEDULE[mode]['copies'][wave]:continue
            groups=defaultdict(set)
            for v in data:
                if v['wave']==wave and v['mode']==mode:
                    heard=groups[v['trial'],v['board']]
                    if v['hit']:heard.add(v['position'])
            assert len(groups)==4*len(bymode[mode])
            def needs_second(row):
                # At least one required window has only its second transmission.
                got=groups[row['trial'],row['board']]
                return any(i in got and i-1 not in got for i in (1,3,5))
            verified=[x for x in rc if x['wave']==wave and x['mode']==mode and x['result']=='verified']
            used=[x for x in verified if needs_second(x)]
            late[mode+str(wave)]=dict(verified=len(verified),
                only_second_in_a_required_window=len(used),
                radio_events=len({(x['trial'],x['board'])for x in used}),
                notices_only_second=sum(1 for v in movers if not wave and v['mode']==mode and v['valid'] and
                    2 not in groups[v['trial'],v['board']] and 3 in groups[v['trial'],v['board']]))
    c=Counter(v['observation'] for v in pos if v['position']==6)
    timers={k:[min(a[k] for a in rows),median(a[k]for a in rows),max(a[k] for a in rows)]
            for k in ['solve_ns','pack_ns','validate_ns','ready_to_checked_ns','transfer_ns']}
    limits={str(t):max([a['end_upper_ms'] for a in rc if a['limit_ms']==t and a['end_upper_ms'] is not None] or [None])
            for t in (300,400,800)}
    return dict(profiles=table,second=late,trigger_status=dict(c),timer_min_median_max=timers,latest_ms=limits,
                board_gaps={b:gaps([x for x in data if x['board']==b]) for b in 'CEFG'},
                notices_lost=dict(Counter(a['board']for a in movers if not a['valid'])),
                losses=gaps(data)),bymode

def main():
    import sys
    if not __debug__:raise SystemExit('Run with assertions enabled')
    verify_layouts()
    preview=sys.argv[1:]==['--preview']
    if not preview and sys.argv[1:] not in ([],['--save']):
        raise SystemExit('Usage: python check.py [--save]')
    rows,pos,rc,movers=(records(n) for n in ['by_episode','data_positions','receipts','movers'])
    check_order(rows,preview)
    validate_records(rows,pos,rc,movers)
    split=lambda stage:[[x for x in arr if x['stage']==stage]for arr in [rows,pos,rc,movers]]
    pilot,_=profile(*split('smoke'))
    if preview:
        print('Checked',len(rows),'total records, including six commissioning episodes.')
        return
    trial,bymode=profile(*split('formal'))
    contrasts=paired(bymode)
    out={'commissioning':pilot,'formal':trial,'contrast':contrasts,'exploratory_energy':cost_table(bymode)}
    f=HERE/'results.json'
    dumped=json.dumps(out,indent=2,sort_keys=True)+'\n'
    if sys.argv[1:]==['--save']:
        f.write_text(dumped,encoding='utf8',newline='\n')
    assert json.loads(f.read_bytes())==out
    print('217 bytes: 6 commissioning and 144 formal episodes, all positions and paired outcomes verified.')
if __name__=='__main__':main()
