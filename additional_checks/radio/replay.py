"""Rebuild radio outcomes from the de-identified application and controller events."""
import argparse, csv, hashlib, hmac, itertools, json, struct, sys, tempfile
from collections import defaultdict
from pathlib import Path
from statistics import median
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'experiments'))
MODES=('O','OM','AP')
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
    assert len(notice)==64 and int.from_bytes(notice[4:8],'big')==pid
    assert int.from_bytes(notice[44:46],'big')==mask(a['changed'])
    assert int.from_bytes(notice[46:48],'big')==mask([i for i,y in enumerate(a['requested']) if y])
    frames=[]
    for e in range(2):
        fr=[]
        for k in range(3):
            x=bytes.fromhex(a['frames'][e][k])
            if e==0 and k==1:
                assert x[-56:-16]==notice[8:-16]
                x=x[:-64]+notice
            fr.append(x)
            for j in range(2):
                s=2*k+j
                raw=x[233*j:233*(j+1)]
                head=struct.pack('!4sBBHHH',b'PRF1',e,k,j,(len(x)+232)//233,len(x))
                expected=bytes([15+len(raw),255,255,255])+head+raw if raw else bytes([4,255,255,255,s])
                assert packets[e,s]==expected
        frames.append(fr)
        assert packets[e,6].hex()==a['triggers'][e]
    if native:
        verifier,wire,queries,contexts,roots=native
        offer=wire.parse_proposal(notice,16)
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
        assert fields(one(u,'INITIAL_MASK_API_RETURN'))==[z,0,mask(group)]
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
            assert all(heard[0].get(s)==packets[0,s] for s in (2,3) if len(packets[0,s])!=5)
            validated+=1
        req=events(u,'INSTALL_REQUEST')
        api=events(u,'API_RETURN')
        if req:
            assert z!=y and ctrl and ctrl[0][1]<=req[0][1]
            assert fields(req[0])==[y,[79,124][y],mask(group)]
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
    import grouped_id1 as g
    with tempfile.TemporaryDirectory() as d:
        model,cell,_=g.read_sources(repo,Path(d).resolve())
        verifier=model.NativeVerifier()
        item=model.load_witness(1,'migrate')
        f=item['fixture']
        contexts=[g.recover_context(verifier.wire,item,e) for e in (0,1)]
        waves=f['publisher_state']['waves']
        for name,field in g.MODES.items():
            p=cell['formats']['base'][field]['maximum_witnesses']['migrate']
            assert p['requested']==fixture[name]['requested']
            for e in (0,1):
                made=g.data_frames(verifier.wire,waves[e],p,e,contexts[e],bytes.fromhex(p['control_hex']))
                assert [x.hex() for x in made]==fixture[name]['frames'][e]
        queries={(q['epoch'],q['device']):q for q in f['owned_queries']}
        roots=[bytes.fromhex(w['checkpoint_root_hex']) for w in waves]
        nat=verifier,verifier.wire,queries,contexts,roots
        result=[episode(c,nat) for c in allcases]
        attempted=sum(len(events(dev,'VERIFY_END')) for c in allcases for dev in c['events'].values())
        accepted=sum(x['old']+x['next'] for x,_ in result)
        assert verifier.calls+verifier.hits==attempted
        print('Native rechecks',attempted,'accepted',accepted,'rejected',attempted-accepted,'cache hits',verifier.hits)
        return result

def summarize(records):
    for st in ('smoke','formal'):
        rows=[x for x,t in records if x['stage']==st]
        if not rows:continue
        for m in MODES:
            group=[x for x in rows if x['mode']==m]
            if not group:continue
            total=lambda k:sum(x[k] for x in group)
            print(st,m,len(group),'episodes, old',total('old'),'/',total('old_due'),'next',total('next'),'/',total('next_due'),
                  'complete',total('complete'),'physical responses',total('responses'),'logical ACKs',total('logical_acks'),
                  'installed',total('installed'),'observed',total('new_private'),'returned',total('restored'))
        if st!='formal':continue
        blocks=defaultdict(dict)
        for r in rows:
            assert r['mode'] not in blocks[r['block']]
            blocks[r['block']][r['mode']]=r['next']
        if len(blocks)!=24 or any(len(x)!=3 for x in blocks.values()):
            print('Formal comparison incomplete. No paired intervals.')
            continue
        import random
        rng=random.Random(5801)
        n=len(blocks)
        for a,b in [('AP','O'),('AP','OM'),('OM','O')]:
            delta=[v[a]-v[b] for _,v in sorted(blocks.items())]
            means=sorted(sum(rng.choices(delta,k=n))/n for _ in range(100000))
            print(a,'minus',b,'wins/ties/losses',sum(d>0 for d in delta),delta.count(0),sum(d<0 for d in delta),
                  'mean',round(sum(delta)/n,4),'95% block bootstrap',round(means[2499],4),round(means[97499],4))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,help='Path to the public archive repository for native replay')
    ap.add_argument('--tables',type=Path,help='Optional new CSV file for episode-level statistics')
    args=ap.parse_args()
    assert __debug__, 'use Python with assertions enabled'
    allcases=cases()
    assert len(set(c['run']['id'] for c in allcases))==len(allcases)
    result=replay(allcases,args.repo)
    summarize(result)
    if args.tables:
        with args.tables.open('x',encoding='utf8',newline='') as fp:
            w=csv.DictWriter(fp,fieldnames=list(result[0][0]),lineterminator='\n')
            w.writeheader()
            w.writerows(x for x,t in result)

if __name__=='__main__':main()
