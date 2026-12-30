"""Summary of board-level events. This script reads only de-identified records."""
from collections import Counter,defaultdict
import statistics as stats
import itertools,csv,json
from pathlib import Path
import replay
HERE=Path(__file__).resolve().parent
def timing_and_loss(cases):
    totals=defaultdict(Counter)
    costs=defaultdict(list)
    worst=defaultdict(list)
    quality=defaultdict(list)
    table=[]
    for c in cases:
        row=c['run']
        if row['stage']!='formal':continue
        m=row['mode']
        t=totals[m]
        w=replay.fixture[m]
        gateway=c['events']['gateway']
        tx={(r[2],r[3]):replay.buf(r)for r in replay.events(gateway,'TX_QUEUED')}
        ack=replay.one(gateway,'EPISODE_CLOSED')[3]
        t['runs']+=1
        t['complete_ack_set']+=int(ack==replay.mask(w['changed']))
        old=new=0
        for b in range(4):
            group=w['assigned'][(b+row['rotation'])%4]
            z,y=[w[key][group[0]]for key in ('initial','requested')]
            u=c['events'][str(b)]
            moved=bool(replay.events(u,'INSTALL_REQUEST'))
            installed=any(r[2]==0 for r in replay.events(u,'API_RETURN'))
            restore=any(r[2]==0 for r in replay.events(u,'RESTORE_API_RETURN'))
            valid=bool(replay.events(u,'NOTICE_RX_VALID'))
            t['notice_ok']+=valid
            t['install_requested']+=moved
            t['installed']+=installed
            t['new_private']+=bool(replay.events(u,'MASK_NEW_WINDOW_OBSERVED'))
            t['restore']+=restore
            t['ack_queued']+=any(r[2]==0 for r in replay.events(u,'ACK_TX_QUEUED'))
            t['ack_received']+=bool(ack&replay.mask(group))
            if z!=y:
                t['change_due']+=1
                t['mover_missed_notice']+=not valid
                if not moved:assert not valid
            heard=[set(),set()]
            for r in replay.events(u,'RX_WIRE'):
                s=r[3]
                e=replay.buf(r)[-1] if s==6 else replay.buf(r)[8]
                heard[e].add(s)
                if s<6 and -127<=r[4]<=20:quality[m].append(r[4])
            if z!=y:
                required={s for s in (2,3) if len(tx[0,s])>5}
                assert required
                assert valid == required.issubset(heard[0])
                assert valid == moved == installed == restore
                assert installed == bool(replay.events(u,'MASK_NEW_WINDOW_OBSERVED'))
            for e in range(2):
                q=sorted(set(w['selected'][e])&set(group))
                label=z if e==0 else y
                need={s for s in range(6) if s//2 in (1,2*label) and len(tx[e,s])>5}
                miss=sorted(need-heard[e])
                starts=[r for r in replay.events(u,'VERIFY_BEGIN') if r[2]==e]
                ends=[r for r in replay.events(u,'VERIFY_END') if r[2]==e]
                verified=sorted(r[3] for r in ends if not r[4])
                fail=len(q)-len(verified)
                if e:new+=len(verified)
                else:old+=len(verified)
                t['attempts']+=len(ends);t['rejected']+=len(ends)-len(verified)
                t['missing_old' if e==0 else 'missing_new']+=fail
                if len(q)>0:
                    t['occupied_groups']+=1
                    t['groups_with_misses']+=int(fail>0)
                    t['partially_successful_groups']+=int(0<fail<len(q))
                if fail:
                    if e and z!=y and not valid:t['new_misses_after_missing_notice']+=fail
                    if e and z!=y and not moved:t['new_misses_without_request']+=fail
                    if any(s in (2,3) for s in miss):t['missing_shared_'+str(e)]+=fail
                    if not miss:t['other_'+str(e)]+=fail
                if len(q) and starts:
                    assert len(starts)==len(ends)
                    for a,b2 in zip(starts,ends):
                        dt=round((b2[1]-a[1])*1e6/u['hz'],4)
                        costs[m,e].append(dt)
                    assembly,=[r for r in replay.events(u,'ASSEMBLE_BEGIN') if r[2]==e]
                    elapsed=(ends[-1][1]-assembly[1])*1e6/u['hz']
                    worst[m,e].append(elapsed)
                table.append(dict(block=row['block'],mode=m,board=b,wave=e,owners=q,missing_positions=miss,verified=verified,notice=int(valid),mover=int(z!=y),
                                  installed=int(installed),ack=int(bool(ack&replay.mask(group))),original_restored=int(restore)))
        t['old']+=old;t['new']+=new
        t['all_old']+=old==8
        t['all_next']+=new==len(w['selected'][1])
        done=old==8 and new==len(w['selected'][1])
        t['both']+=done
        if ack==replay.mask(w['changed']):t['ack_all_incomplete']+=not done
        else:t['ack_missing_complete']+=done
    return totals,costs,worst,quality,table

def run(cases):
    totals,costs,worst,quality,table=timing_and_loss(cases)
    for m in replay.MODES:
        if m not in totals:continue
        print(m,dict(totals[m]))
        for e in (0,1):
            if not costs[m,e]:continue
            print('Wave',e,'local verifies',len(costs[m,e]),'median us',round(stats.median(costs[m,e]),2),'max assembly to last local verdict us',round(max(worst[m,e]),2))
        print('Recorded RX RSSI (successful data callbacks, dBm), count, min, median, max:',len(quality[m]),min(quality[m]),stats.median(quality[m]),max(quality[m]))
    return totals
if __name__=='__main__':
    run(replay.cases())
