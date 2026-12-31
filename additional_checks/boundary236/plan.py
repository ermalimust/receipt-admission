"""Regenerate a complete two-wave ID 41 layout from ready inputs and an exact solver.

The controller table is checked only after reconstruction. The planner uses
all 32 owners and does not read the former witness or the selected subset.
"""
from pathlib import Path
from zipfile import ZipFile
from time import perf_counter_ns
from hashlib import sha256
import argparse, json, sys, subprocess, tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'experiments'))
import grouped_id1 as base
FORMATS=('O','OM','AP','PO','PM','PA')
FAMILY=dict(zip(FORMATS,('O','OM','AP')*2))
MODES={'S':1,'O':1,'M':0,'A':2}

def open_input(repo,folder):
    # The original cached-header inputs are in the repository's fixed archive.
    file=Path(repo)/'archives/09/design_alternatives_R27.zip'
    if sha256(file.read_bytes()).hexdigest()!=base.DATA[1]:
        raise ValueError("Archive 9 version")
    for_import='analysis/replay/'
    with ZipFile(file) as z:
        source=json.loads(z.read(for_import+'revision/proof_engine/network_cell41_migrate.json'))
        for n in z.namelist():
            if n.startswith(for_import) and n.endswith('.py'):
                if not (folder/n).resolve().is_relative_to(folder.resolve()):
                    raise ValueError(n)
                z.extract(n,folder)
    sys.path.insert(0,str((folder/for_import).resolve()))
    import model
    assert Path(model.__file__).resolve().is_relative_to(folder.resolve())
    f=source['fixture']
    assert f['initial']==[0,0,1,1]*8
    assert sorted(f['next_positions'])==list(range(32))
    verifier=model.NativeVerifier()
    context=[base.recover_context(verifier.wire,source,i)for i in range(2)]
    # Only the input, never any previous selection or placement.
    data={k:f[k]for k in ('initial','next_positions','owned_queries','publisher_state')}
    data['triggers']=[next(p['adv_data_hex']for p in f['pdus']if p['epoch']==i and p['subevent']==6)for i in (0,1)]
    return model,verifier,data,context

def plan(binary,method,z,p):
    assert method in FORMATS
    family=FAMILY[method]
    inp=family+' '+''.join(map(str,z))+' '+' '.join(map(str,p))+'\n'
    raw=subprocess.check_output([str(binary.resolve())],text=True,input=inp,timeout=15).split()
    assert len(raw)==18
    q,charge,u,l,r=map(int,raw[:5])
    assert not l&r and (l|r).bit_count()==q and u<=8
    y=[0 if l&(1<<j) else 1 if r&(1<<j) else z[i] for i,j in enumerate(p)]
    changed=[i for i in range(len(z)) if z[i]!=y[i]]
    assert len(changed)==u
    groups=[[i for i,v in enumerate(z[:8])if v==k] for k in (0,1)]
    nxt=[[i for i,j in enumerate(p)if mask&(1<<j)]for mask in (l,r)]
    assert all(i in nxt[y[i]]for i in changed)
    packing=[list(map(int,raw[k:k+5]))for k in (7,12)]
    assert charge==packing[0][0]+packing[1][0]+46*u
    return dict(score=[q,charge],generators=raw[5:7],requested=y,changed=changed,
                groups=[groups,nxt],packing=packing),int(raw[-1])

def assign(z,y):
    by=[[i for i in range(32)if 2*z[i]+y[i]==k]for k in range(4)]
    if not by[1]:
        movers=by[2]
        assert len(movers)==2
        by[1],by[2]=movers[1:],movers[:1]
    assert sorted(i for col in by for i in col)==list(range(32))
    assert all(len(set((z[i],y[i])for i in group))==1 for group in by)
    assert sum(int(z[g[0]]!=y[g[0]])for g in by)==2
    return by

def materialize(model,verifier,f,contexts,binary,method):
    t0=perf_counter_ns()
    z=f['initial']
    positions=f['next_positions']
    solved,cpu=plan(binary,method,z,positions)
    t1=perf_counter_ns()
    wire=verifier.wire
    y=solved['requested']
    assigned=assign(z,y)
    waves=f['publisher_state']['waves']
    roots=[bytes.fromhex(w['checkpoint_root_hex'])for w in waves]
    notice=wire.proposal(z,y,roots[1])
    assert len(notice)==min(68,61+len(solved['changed']))
    frames=[]
    for e in (0,1):
        ty=solved['generators'][e]
        groups=solved['groups'][e]
        selected=[[positions[i] if e else i for i in col]for col in groups]
        a,b=[base.make_helpers(waves[e],col,MODES[mode])for col,mode in zip(selected,ty)]
        assert len(selected[0])>1 and len(selected[1])>1
        shared=set(a)&set(b)
        tx,c,left,right,x=solved['packing'][e]
        assert c<=len(shared) and left<=len(set(a)-shared) and right<=len(set(b)-shared)
        if not e:
            # Cap the old shared frame at 233 bytes in both arms. A
            # duplicated context suffix adds one net byte per byte moved.
            shift=max(0,16+6+x+len(notice)+34*(c+left+right)-233)
            assert (not shift or x<135) and shift<x
            x-=shift
            tx+=shift
        name='next_plan' if e else 'old_plan'
        w=dict(c=c,a=left,b=right,x=x)
        meta={name:dict(selected_groups=selected,ordinary=[MODES[j]for j in ty],tx=tx),
              'frontier_witness':dict(analytic_packing_witness=w,root_footprint=[len(a),len(b),len(shared)])}
        # Use the same deterministic helper order on both waves.
        data=place(wire,contexts[e],notice if not e else b'',e,a,b,shared,c,left,right,x)
        assert sum(map(len,data))==tx and max(map(len,data))<=252
        if e:
            assert data==base.data_frames(wire,waves[e],meta,e,contexts[e],notice,frame_limit=252)
        if not e:
            assert max(map(len,data))<=233
        frames.append(data)
    entry={**solved,'old_body_shift':shift,'copies':method in FORMATS[3:],'triggers':f['triggers'],'initial':z,'assigned':assigned,
           'selected':[sorted(g+h)for g,h in solved['groups']],
           'frames':[[v.hex()for v in wave]for wave in frames]}
    t2=perf_counter_ns()
    qs={(q['epoch'],q['device']):q for q in f['owned_queries']}
    for e in (0,1):
        packets=base.segments(model,frames[e],e)
        for i in entry['selected'][e]:
            heard=base.listen(model,packets,(y if e else z)[i],e)
            assert verifier.verify(qs[e,i],heard,roots[1]if e and i in solved['changed']else None)['valid']
    bundle=pack(entry)
    t3=perf_counter_ns()
    return entry,bundle,dict(cpp_us=cpu,solve_ns=t1-t0,pack_ns=t2-t1,validate_ns=t3-t2,
                             ready_to_checked_ns=t3-t0,bundle_sha256=sha256(bundle).hexdigest())

def place(wire,context,notice,e,a,b,shared,c,left,right,x):
    import struct
    selected=set(sorted(shared)[:c]+sorted(set(a)-shared)[:left]+sorted(set(b)-shared)[:right])
    assert len(selected)==c+left+right and 0<x<=len(context)
    result=[]
    for k,indices,values in ((0,set(a)-selected,a),(1,selected,{**a,**b}),(2,set(b)-selected,b)):
        offset,part=(0,context[:x])if k==1 else(x,context[x:])
        chunks=[struct.pack('!HHH',0,offset,len(part))+part]if part else []
        chunks.extend(struct.pack('!H',i)+values[i]for i in sorted(indices))
        if k==1 and notice:chunks.append(notice)
        result.append(wire.frame(chunks,e,k))
    return result

def pack(entry):
    size=min(68,61+len(entry['changed']))
    frames=[[bytes.fromhex(z)for z in fs] for fs in entry['frames']]
    # The gateway inserts a fresh episode-bound notice in this space.
    frames[0][1]=frames[0][1][:-size]+bytes(size)
    assert all(len(v)<=252 for fs in frames for v in fs)
    return b''.join(v.ljust(252,b'\0')for fs in frames for v in fs)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,required=True)
    parser.add_argument('--repo',type=Path,required=True)
    opts=parser.parse_args()
    if not __debug__:parser.error('Run with assertions enabled')
    with tempfile.TemporaryDirectory()as tmp:
        inputs=open_input(opts.repo,Path(tmp))
        ref=json.loads((HERE/'schedule.json').read_bytes())
        for method in FORMATS:
            row,bundle,result=materialize(*inputs,opts.binary,method)
            row['frame_lengths']=[[len(bytes.fromhex(h)) for h in fs] for fs in row.pop('frames')]
            assert [len(bytes.fromhex(h)) for h in row.pop('triggers')]==[26]*2
            assert row==ref[method] and len(bundle)==1512
            print(method,row['score'],result['bundle_sha256'])
if __name__=='__main__':main()
