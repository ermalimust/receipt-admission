"""Rebuild radio outcomes from the de-identified application and controller events."""
import argparse, csv, hashlib, hmac, itertools, json, struct, sys, tempfile
from collections import defaultdict
from pathlib import Path
from statistics import median
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'experiments'))
MODES=('O','OM','AP','PR')
def signed(group):
    val=mask(group)
    return val-(1<<32)if val>=(1<<31)else val
fixture=json.loads((HERE/'witness.json').read_bytes())
def mask(group):return sum(1<<i for i in group)
def fields(r):return r[2:5]
def buf(r):return bytes.fromhex(r[5])
def events(d,key):return [x for x in d['rows'] if x[0]==key]
def one(d,key):
    r,=events(d,key)
    return r
def cases():return [json.loads(x) for x in (HERE/'episodes.jsonl').read_text(encoding='utf8').splitlines() if x.strip()]
def episode(case,native=None):
    run=case['run']
    name=run['mode']
    a=fixture[name]
    pid=int(run['id'],16)
    assert (pid>>12)&15==MODES.index(name) and (pid>>16)&3==run['rotation']
    devices=case['events']
    gateway=devices['gateway']
    assert fields(one(gateway,'EPISODE_CLOSED'))[0]==0
    tx=events(gateway,'TX_QUEUED')
    assert [tuple(fields(x)[:2]) for x in tx]==list(itertools.product([0,1],range(7)))
    packets={(e,s):buf(r) for r in tx for e,s,_ in [fields(r)]}
    notice=buf(one(gateway,'REGISTRY_BARRIER'))
    assert len(notice)==61+len(a['changed']) and int.from_bytes(notice[4:8],'big')==(pid|0x80000000)
    assert int.from_bytes(notice[2:4],'big')==len(notice)-4
    assert list(notice[44:-16])==[len(a['changed'])]+[i*2+a['requested'][i] for i in a['changed']]
    assert fields(one(gateway,'REGISTRY_BARRIER'))==[4,MODES.index(name),mask(a['changed'])]
    timing=case['timing']
    assert all(isinstance(timing[k],int) and timing[k]>0 for k in ('cpp_us','solve_ns','pack_ns','validate_ns','transfer_ns','gap_to_write_ns'))
    assert timing['ready_to_checked_ns']==sum(timing[k] for k in ('solve_ns','pack_ns','validate_ns'))
    import plan
    assert timing['bundle_sha256']==hashlib.sha256(plan.pack(a)).hexdigest()
    frames=[]
    for e in range(2):
        fr=[]
        for k in range(3):
            x=bytes.fromhex(a['frames'][e][k])
            if e==0 and k==1:
                assert x[8-len(notice):-16]==notice[8:-16]
                x=x[:-len(notice)]+notice
            fr.append(x)
            for j in range(2):
                s=2*k+j
                if name=='PR' and not e:
                    assert len(x)<=233
                    j=0
                raw=x[233*j:233*(j+1)]
                head=struct.pack('!4sBBHHH',b'PRF1',e,k,j,(len(x)+232)//233,len(x))
                expected=bytes([15+len(raw),255,255,255])+head+raw if raw else bytes([4,255,255,255,s])
                assert packets[e,s]==expected
        frames.append(fr)
        assert packets[e,6].hex()==a['triggers'][e]
    if native:
        verifier,wire,queries,contexts,roots=native
        offer=wire.parse_proposal(notice,32)
        assert offer['pid']==pid and offer['activation']==1 and offer['expiry']==2
        assert offer['root']==roots[1] and offer['changed_ids']==a['changed']
    actual=[set(),set()]
    updated,installed,restored,validated=0,0,0,0
    reports={}
    times=[]
    for b in range(4):
        group=a['assigned'][(b+run['rotation'])%4]
        z,y=[a[k][group[0]] for k in ('initial','requested')]
        assert all((a['initial'][i],a['requested'][i])==(z,y) for i in group)
        u=devices[str(b)]
        assert fields(one(u,'INITIAL_MASK_API_RETURN'))==[z,0,signed(group)]
        heard=[{},{}]
        ctr=set()
        for r in events(u,'RX_WIRE'):
            c,s,_=fields(r)
            e=buf(r)[-1] if s==6 else buf(r)[8]
            assert buf(r)==packets[e,s]
            heard[e][s]=buf(r)
            ctr.add((c-e)&65535)
        assert len(ctr)<=1
        ctrl=events(u,'NOTICE_RX_VALID')
        if ctrl:
            assert len(ctrl)==1 and buf(ctrl[0])==notice
            condition=any if name=='PR' else all
            assert condition(heard[0].get(s)==packets[0,s]for s in (2,3) if len(packets[0,s])!=5)
            validated+=1
        req=events(u,'INSTALL_REQUEST')
        api=events(u,'API_RETURN')
        if req:
            assert z!=y and ctrl and ctrl[0][1]<=req[0][1]
            assert fields(req[0])==[y,[79,124][y],signed(group)]
        assert len(api)==len(req)<=1
        moved=bool(api and api[0][2]==0)
        if moved:
            installed+=1
            assert fields(api[0])==[0,y,[79,124][y]]
            evidence=any(s//2==2*y for s in heard[1] if s<6)
            assert bool(events(u,'MASK_NEW_WINDOW_OBSERVED'))==evidence
            updated+=int(evidence)
        restored+=sum(r[2]==0 and r[3]==z for r in events(u,'RESTORE_API_RETURN'))
        if z!=y:
            reports[mask(group)]=(group,a['changed'].index(group[0]))
        start=events(u,'VERIFY_BEGIN')
        end=events(u,'VERIFY_END')
        assert len(start)==len(end)
        for x,t in zip(start,end):
            e,i,rc=fields(t)
            assert fields(x)[:2]==[e,i] and i in a['selected'][e] and i in group
            assert x[1]<=t[1] and i not in actual[e]
            if rc==0:
                actual[e].add(i)
                assert len(buf(t))==32
                if native:assert buf(t)==roots[e]
                times.append((t[1]-x[1])*1000000/u['hz'])
        for e in (0,1):
            label=y if e and moved else z
            rebuilt=[]
            for k in [1,2*label]:
                if name=='PR' and e==0:
                    complete=next((heard[0][s][16:] for s in (2*k,2*k+1) if s in heard[0]),b'')
                else:
                    complete=b''.join(heard[e].get(s,b'')[16:] for s in (2*k,2*k+1))
                if complete==frames[e][k]:rebuilt.append(complete)
            query=set(group)&set(a['selected'][e])
            expected=set()
            if len(rebuilt)==2 and query:
                assembly=[r for r in events(u,'ASSEMBLE_END') if r[2]==e]
                assert len(assembly)==1 and fields(assembly[0])==[e,label,0]
                if native:
                    assert buf(assembly[0])==contexts[e]
                    binding=offer['root'] if e and moved else None
                    for i in query:
                        decision=verifier.verify(queries[e,i],rebuilt,binding)['valid']
                        recorded,=[r for r in end if r[2:4]==[e,i]]
                        assert bool(decision)==(recorded[4]==0)
                        if decision:expected.add(i)
                else:expected=query if label==(y if e else z) else set()
            assert expected==set(group)&actual[e],(run,b,e,expected,actual[e])
    ack=set()
    for r in events(gateway,'ACK_RX_VALID'):
        rc,m,slot=fields(r)
        group,want=reports[m]
        assert rc==0 and want==slot and len(buf(r))==46*len(group)
        for j,i in enumerate(group):
            pkt=buf(r)[j*46:j*46+46]
            assert int.from_bytes(pkt[20:24],'big')==pid and int.from_bytes(pkt[24:26],'big')==i
            assert i not in ack
            if native:assert wire.source_ack(pkt,offer,0,i)['status']==1
            ack.add(i)
    assert one(gateway,'EPISODE_CLOSED')[3]==mask(ack)
    return dict(stage=run['stage'],block=run['block'],index=run['index'],mode=name,rotation=run['rotation'],
                old=len(actual[0]),next=len(actual[1]),old_due=8,next_due=len(a['selected'][1]),
                complete=int([sorted(x) for x in actual]==a['selected']),
                valid_notices=validated,installed=installed,new_private=updated,restored=restored,
                responses=len(events(gateway,'ACK_RX_VALID')),logical_acks=len(ack),ack_due=len(a['changed']),
                errors=sum(len(events(d,'ERROR')) for d in devices.values())),times


def replay(allcases,repo):
    if repo is None:return [episode(c) for c in allcases]
    import plan
    with tempfile.TemporaryDirectory()as d:
        _,verifier,f,contexts=plan.open_input(repo,Path(d))
        queries={(q['epoch'],q['device']):q for q in f['owned_queries']}
        roots=[bytes.fromhex(w['checkpoint_root_hex'])for w in f['publisher_state']['waves']]
        nat=verifier,verifier.wire,queries,contexts,roots
        result=[episode(c,nat) for c in allcases]
        attempted=sum(len(events(dev,'VERIFY_END')) for c in allcases for dev in c['events'].values())
        accepted=sum(x['old']+x['next']for x,_ in result)
        assert verifier.calls+verifier.hits==attempted
        print('Native decisions',attempted,'accepted',accepted,'rejected',attempted-accepted)
        return result

def verify(cases,repo=None):
    records=replay(cases,repo)
    for st in ('smoke','formal'):
        for f in MODES:
            subset=[r for r,t in records if r['mode']==f and r['stage']==st]
            if not subset:continue
            print(st, f, len(subset),{k:sum(v[k]for v in subset) for k in ('old','next','complete','installed','new_private','restored','responses','logical_acks','errors')})
    return records

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path)
    parser.add_argument('--data',type=Path,default=HERE/'episodes.jsonl')
    args=parser.parse_args()
    if not __debug__:parser.error('Enable assertions.')
    verify([json.loads(line) for line in args.data.read_bytes().splitlines()],args.repo)
