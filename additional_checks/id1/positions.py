"""Receiver-level reconstruction from the ID 1 event release (standard library)."""
import csv, json, math
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median
HERE=Path(__file__).resolve().parent
RADIO=HERE.parent/'radio'
FIX=json.loads((RADIO/'witness.json').read_text(encoding='utf8'))
def read_cases(p):
    return [json.loads(x) for x in p.read_text(encoding='utf8').splitlines() if x.strip()]
def rows(device,key):
    return [r for r in device['rows'] if r[0]==key]
def inputs(run):
    return dict(trial=run['id'],stage=run['stage'],block=run['block'],mode=run['mode'],rotation=run['rotation'])
def reconstruct(case):
    run=case['run']
    a=FIX[run['mode']]
    devices=case['events']
    frames={(r[2],r[3]):bytes.fromhex(r[5]) for r in rows(devices['gateway'],'TX_QUEUED')}
    assert len(frames)==14 and all(v for v in frames.values())
    positions=[]; receipts=[]; changes=[]
    for no,board in enumerate('CEFG'):
        unit=devices[str(no)]
        members=a['assigned'][(no+run['rotation'])%4]
        z,y=[a[key][members[0]] for key in ('initial','requested')]
        assert all(a['initial'][j]==z and a['requested'][j]==y for j in members)
        w=inputs(run)|dict(board=board,usb=1,owners=len(members))
        received={};ctrs=set()
        for _,tick,counter,p,rssi,h in rows(unit,'RX_WIRE'):
            b=bytes.fromhex(h)
            wave=b[-1] if p==6 else b[8]
            assert b==frames[wave,p] and (wave,p) not in received
            received[wave,p]=(tick,rssi)
            ctrs.add((counter-wave)&65535)
        assert len(ctrs)<=1
        cnt=next(iter(ctrs),None)
        ctrl=bool(rows(unit,'NOTICE_RX_VALID'))
        issued=bool(rows(unit,'INSTALL_REQUEST'))
        switched=any(r[2]==0 for r in rows(unit,'API_RETURN'))
        observed=bool(rows(unit,'MASK_NEW_WINDOW_OBSERVED'))
        assert not issued or ctrl and z!=y
        assert not switched or issued
        assert not observed or switched
        if z!=y:
            changes.append(w|dict(valid=int(ctrl),requested=int(issued),installed=int(switched),
                                  private_seen=int(observed),trigger=int((0,6) in received)))
        sync=rows(unit,'TIMER_REFERENCE')
        if sync:
            (_,ts,c,p,period,_),=sync
            assert cnt==c and period==400
            # The reference is set from the callback of the first completed
            # part (or trigger). The app samples m.received_ms AFTER RX_WIRE.
            ref=[r for r in rows(unit,'RX_WIRE') if r[1]<=ts][-1]
            wave=(ref[2]-c)&65535
            assert wave in (0,1) and ref[3]==p and ref[1]==received[wave,p][0]
            offset=wave*period+p*50
        else:
            assert not rows(unit,'VERIFY_END') and not rows(unit,'VERIFY_BEGIN')
        detailed=bool(rows(unit,'HCI_END'))
        hdr=defaultdict(list);cb=defaultdict(list)
        if detailed:
            guard,=rows(unit,'HCI_END')
            closed,=rows(unit,'EPISODE_CLOSED')
            assert guard[2]==1200 and (guard[1]-closed[1])/unit['hz']>=1.199
            for _,t,ctr,p,n,h in rows(unit,'HCI_BATCH'):
                q=bytes.fromhex(h)
                assert len(q)==10 and (ctr,p,n)==(int.from_bytes(q[5:7],'little'),q[7],q[9])
                hdr[ctr,p].append((t,q[8],n))
            for _,t,ctr,p,n,h in rows(unit,'RX_REPORT'):
                cb[ctr,p].append((t,n))
        for e in range(2):
            want=y if e else z
            active=y if e and switched else z
            planned=set(members)&set(a['selected'][e])
            required=[p for p in range(6) if len(frames[e,p])>5 and p//2 in (1,2*want)]
            assert required
            missing=[];off=[]
            for p in required+[6]:
                selected=int(p==6 or p//2 in (1,2*active))
                hit=(e,p) in received
                assert not hit or selected
                if not hit and p!=6:
                    (missing if selected else off).append(p)
                state='no_trace'
                if detailed and cnt is not None:
                    k=((cnt+e)&65535,p)
                    seq=hdr[k];calls=cb[k]
                    sts=[v[1] for v in seq]; lengths=[v[1] for v in calls]
                    if not selected:
                        state='outside_mask'
                    elif hit:
                        state='delivered' if (sts and sts[-1]==0 and all(x==1 for x in sts[:-1])
                            and sum(x[2] for x in seq)==len(frames[e,p]) and lengths==[len(frames[e,p])] and
                            seq[-1][0]<=calls[0][0]<=received[e,p][0]) else 'delivered_trace_mismatch'
                    elif sts==[255] and lengths==[-1]:
                        state='failed_null'
                    elif not sts and not calls:
                        state='neither'
                    elif 0 in sts:
                        state='complete_without_payload'
                    else:
                        state='other_'+'_'.join(map(str,sts))+'__'+'_'.join(map(str,lengths))
                positions.append(w|dict(wave=e,position=p,length=len(frames[e,p]),active=selected,hit=int(hit),
                                         observation=state,rssi=received[e,p][1] if hit else None))
            attempted={j:(tick,rc)for _,tick,wave,j,rc,h in rows(unit,'VERIFY_END') if wave==e}
            assert set(attempted)<=planned
            for j in sorted(planned):
                deadline=800 if e else 300+z*100
                reason='unassembled'
                bound=''
                if j in attempted:
                    tick,rc=attempted[j]
                    reason='rejected' if rc else 'verified'
                    if rc==0:
                        assert not missing and not off and sync
                        # De-identification subtracts a different constant integer
                        # tick from each board's timestamps. Add one tick plus
                        # 1 ms to bound both quantization and the firmware floor.
                        bound=math.ceil((offset+1+(tick-ref[1]+1)*1000/unit['hz'])*1000)/1000
                receipts.append(w|dict(wave=e,owner=j,scheduled=len(planned),result=reason,
                    mask_differs=int(want!=active),active_gaps=len(missing),off_mask=len(off),
                    limit_ms=deadline,end_upper_ms=bound))
    return positions,receipts,changes

def summary(cases):
    metrics=defaultdict(Counter)
    pos=[];rr=[];mov=[]
    for c in cases:
        p,r,m=reconstruct(c)
        pos.extend(p);rr.extend(r);mov.extend(m)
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

def compute():
    runs=read_cases(RADIO/'episodes.jsonl')
    study=[c for c in runs if c['run']['stage']=='formal']
    assert len(study)==72
    results={'original':summary(study)}
    if (HERE/'diagnostic.jsonl').exists():
        diag=read_cases(HERE/'diagnostic.jsonl')
        ids=[c['run']['id'] for c in runs+diag]
        assert len(set(ids))==len(ids)
        for stage in ('smoke','formal'):
            sub=[c for c in diag if c['run']['stage']==stage]
            if not sub:continue
            assert len(sub)%3==0
            assert Counter(c['run']['mode']for c in sub)=={k:len(sub)//3 for k in FIX}
            for i in range(0,len(sub),3):
                block=[c['run'] for c in sub[i:i+3]]
                assert all(r['block']==i//3+1 and r['rotation']==block[0]['rotation'] for r in block)
                assert set(x['mode'] for x in block)==set(FIX)
            results['diagnostic_'+stage]=summary(sub)
    return results

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true',help='Regenerate the table instead of comparing.')
    args=p.parse_args()
    if not __debug__:p.error('Enable assertions.')
    dataset=compute()
    ref=HERE/'results.json'
    if args.write:ref.write_text(json.dumps(dataset,sort_keys=True,indent=2)+'\n',encoding='utf8',newline='\n')
    assert dataset==json.loads(ref.read_text(encoding='utf8'))
    for name,t in dataset.items():
        print(name,dict(t['all']),t['changes'])
