"""ID 1 software integration. There is no radio controller or measured timing in this check."""
import argparse
from collections import defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import struct
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DATA = ('e009f061712371a0f47ef14ae7e184b2bf24271fc34dec1d72bd293601319a1f',
        'b86a8c87030c83353cadc68ab5e3233dc2c40cc2e10471e3c53a2e236c700eea')
MODES = {'O':'ordinary', 'OM':'legacy_full', 'AP':'all_parity'}


def read_sources(repo, dest):
    first = repo / 'archives/01/evidence-01-01.zip'
    ninth = repo / 'archives/09/design_alternatives_R27.zip'
    for archive, expected in zip([first, ninth], DATA):
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
            raise ValueError(archive)
    with ZipFile(first) as z:
        target, = [n for n in z.namelist() if n.endswith('/proof_engine/cell_01.json')]
        cell = json.loads(z.read(target))
        comparison, = [n for n in z.namelist() if n.endswith('/00_cell01_family_migrate_q12.json')]
        om = json.loads(z.read(comparison))
    with ZipFile(ninth) as z:
        for n in z.namelist():
            if not n.startswith('analysis/replay/'):
                continue
            if n.endswith(('.py','/network_cell01_migrate.json')):
                if not (dest/n).resolve().is_relative_to(dest):
                    raise ValueError(n)
                z.extract(n, dest)
    sys.path.insert(0, str(dest / 'analysis/replay'))
    import model
    assert Path(model.__file__).resolve().is_relative_to(dest)
    return model, cell, om


def recover_context(wire, item, epoch):
    data = bytearray(135)
    covered = set()
    for k in (1, 0):
        e, pieces = wire.parse(bytes.fromhex(item['inner_frames'][f'{epoch}/{k}']))
        assert e == epoch
        for code, offset, value in pieces:
            if code==0:
                data[offset:offset+len(value)] = value
                covered.update(range(offset,offset+len(value)))
    assert covered==set(range(135))
    return bytes(data)


def make_helpers(tree, chosen, mode):
    n=tree['n']
    values=[None]+[bytes.fromhex(x) for x in tree['tree_nodes_hex']]
    active={n+i for i in chosen}
    assert len(active)>1 and len(values)==2*n
    ans={i:values[i] for i in active} if mode==1 else {}
    while active!={1}:
        parents={i//2 for i in active}
        for i in parents:
            children={2*i,2*i+1}
            if mode==2 or (mode==0 and children<=active):
                ans[0x8000+i]=bytes(a^b for a,b in zip(values[2*i],values[2*i+1]))
            else:
                for k in children-active:
                    ans[k]=values[k]
        active=parents
    return ans


def data_frames(wire, source, plan, epoch, context, notice, frame_limit=251):
    meta=plan['old_plan' if epoch==0 else 'next_plan']
    groups=meta['selected_groups']
    a,b=[make_helpers(source,owners,mode) for owners,mode in zip(groups,meta['ordinary'])]
    common=set(a)&set(b)
    assert all(a[i]==b[i] for i in common)
    # Choose the archived next-wave count and a minimum-byte old-wave split.
    if epoch:
        w=plan['frontier_witness']['analytic_packing_witness']
        c,left,right,x=[w[k] for k in ('c','a','b','x')]
        assert [len(a),len(b),len(common)]==plan['frontier_witness']['root_footprint']
    else:
        c,left,right,x=(1,0,0,131) if common else (0,0,0,135)
    shared=set(sorted(common)[:c]+sorted(set(a)-common)[:left]+sorted(set(b)-common)[:right])
    assert len(shared)==c+left+right
    result=[]
    for k,indices,values in ((0,set(a)-shared,a),(1,shared,{**a,**b}),(2,set(b)-shared,b)):
        offset,part=(0,context[:x]) if k==1 else (x,context[x:])
        chunks=[struct.pack('!HHH',0,offset,len(part))+part] if part else []
        chunks.extend(struct.pack('!H',i)+values[i] for i in sorted(indices))
        if k==1 and epoch==0:
            chunks.append(notice)
        raw=wire.frame(chunks,epoch,k)
        assert len(raw)<=frame_limit
        result.append(raw)
    assert sum(map(len,result))==meta['tx']
    return result


def segments(model, frames, epoch):
    slots={}
    for k,raw in enumerate(frames):
        count=(len(raw)+232)//233
        assert count in (1,2)
        for j in range(count):
            p=model.FRAGMENT.pack(b'PRF1',epoch,k,j,count,len(raw))+raw[233*j:233*(j+1)]
            slots[2*k+j]=bytes([len(p)+3,255,255,255])+p
            assert len(slots[2*k+j])<=249
    return slots


def listen(model, slots, label, epoch):
    a=model.Assembly()
    received=[]
    for pos in sorted(set(slots)&model.MASKS[label]):
        p,raw=a.add(slots[pos])
        if raw is not None:
            assert p['kind']==epoch
            received.append(raw)
    assert len(received)==2
    return received


def run_format(model, item, family, plan, om):
    v=model.NativeVerifier()
    wire=v.wire
    f=item['fixture']
    z,y=f['initial'],plan['requested']
    assert z==[0,0,1,1]*4 and f['next_positions']==list(range(16))
    assignments=defaultdict(list)
    for i,pair in enumerate(zip(z,y)):
        assignments[pair].append(i)
    waves=f['publisher_state']['waves']
    assert [w['n'] for w in waves]==[8,32]
    notice=wire.proposal(z,y,bytes.fromhex(waves[1]['checkpoint_root_hex']))
    assert notice.hex()==plan['control_hex'] and len(notice)==64
    frames=[data_frames(wire,waves[e],plan,e,recover_context(wire,item,e),notice)
            for e in (0,1)]
    slots=[segments(model,frames[e],e) for e in (0,1)]
    if family!='O':
        template=om if family=='OM' else f
        assert template['selected']==plan['next_plan']['guaranteed_selected']
        for rec in template['pdus']:
            e,k=rec['epoch'],rec['subevent']
            if k<6:
                assert slots[e].get(k,b'').hex()==rec['adv_data_hex'],(family,e,k)
    query={(q['epoch'],q['device']):q for q in f['owned_queries']}
    selected=[set(plan[t]['guaranteed_selected']) for t in ('old_plan','next_plan')]
    assert selected[0]==set(range(8))
    assert all(a['cache']=='cached_header' for a in query.values())
    moves=plan['changed']
    assert moves==[k for k in range(16) if z[k]!=y[k]] and len(moves)<=8
    # Distinct logical devices can reply in separate slots. A single physical
    # controller cannot transmit several such replies in one PAwR subevent.
    acks={}
    received={}
    for pair,owners in sorted(assignments.items()):
        old=listen(model,slots[0],pair[0],0)
        parts=[p for raw in old for p in wire.parse(raw)[1] if p[0]==wire.CONTROL]
        assert len(parts)==1
        part=wire.control_part(wire.CONTROL,parts[0][2])
        offer=wire.parse_proposal(part,16)
        assert offer['activation']==1 and offer['changed_ids']==moves
        assert offer['root'].hex()==waves[1]['checkpoint_root_hex']
        label=pair[0]
        if pair[0]!=pair[1]:
            for d in owners:
                assert d in moves
                label=(offer['labels']>>d)&1
                slot=moves.index(d)
                ack=wire.ack_frame(d,offer)
                accepted=wire.source_ack(ack,offer,0,d)
                assert len(ack)==46 and slot not in acks and accepted['status']==1
                acks[slot]=d
        assert label==pair[1]
        new=listen(model,slots[1],label,1)
        for d in owners:
            received[d]=(old,new,offer['root'] if d in moves else None)
    assert sorted(acks.values())==moves
    assert sum(len(frame) for wave in frames for frame in wave)+46*len(acks)==plan['forecast_application_tx']
    # The gateway follows a fixed published plan. Supply no confirmation flag
    # or other owners' data to the verifier. Repeat without the ACK reports.
    endpoints={}
    for delivery in ('all','none'):
        gateway=acks if delivery=='all' else {}
        successes=[]
        for e,devices in enumerate(selected):
            done=[]
            for d in sorted(devices):
                old,new,bound=received[d]
                packets=old if e==0 else new
                root=None if e==0 else bound
                assert v.verify(query[e,d],packets,root)['valid']
                assert not v.verify(query[e,d],packets,root,wrong=True)['valid']
                # Removing either required frame leaves incomplete inputs for ID 1.
                for raw in packets:
                    assert not v.verify(query[e,d],[raw],root)['valid']
                done.append(d)
            successes.append(done)
        endpoints[delivery]=dict(ack_count=len(gateway),completed=successes)
    assert endpoints['all']['completed']==endpoints['none']['completed']
    return dict(classes={str(a)+str(b):ids for (a,b),ids in sorted(assignments.items())},
                logical_ack_slots=acks, frame_bytes=[list(map(len,fs)) for fs in frames],
                data_fragments=list(map(len,slots)), active_movers=len(moves),
                application_bytes_excluding_uploads=plan['forecast_application_tx'],
                outcomes=endpoints)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--check',action='store_true')
    p.add_argument('--output',type=Path,default=HERE/'grouped_id1.json')
    args=p.parse_args()
    if not __debug__:
        raise SystemExit('Use Python without -O.')
    with tempfile.TemporaryDirectory(prefix='check-id1-') as temp:
        model,cell,om=read_sources(args.repo,Path(temp).resolve())
        assert (cell['index'],cell['population'],cell['body_capacity'])==(1,16,235)
        item=model.load_witness(1,'migrate')
        results={}
        for family,name in MODES.items():
            plan=cell['formats']['base'][name]['maximum_witnesses']['migrate']
            r=run_format(model,item,family,plan,om)
            count=list(map(len,r['outcomes']['all']['completed']))
            assert count==[8,{'O':10,'OM':12,'AP':14}[family]]
            print(family,'old/next:',count,'logical replies:',r['active_movers'],
                  'fragments:',r['data_fragments'])
            results[family]=r
        output=json.dumps(results,indent=2)+'\n'
        if args.check:
            assert args.output.read_text(encoding='utf-8')==output
        else:
            args.output.write_text(output,encoding='utf-8',newline='\n')


if __name__=='__main__':
    main()
