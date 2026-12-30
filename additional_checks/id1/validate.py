"""Cross-check ID 1 diagnostics without pooling them with the original trial."""
import argparse
from pathlib import Path
from collections import Counter
import itertools
import sys
from positions import read_cases, reconstruct, summary
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'radio'))
sys.path.insert(1,str(HERE.parent/'experiments'))
import replay

def paired(records):
    """Exact empirical bootstrap for differences over the eight complete blocks."""
    blocks={}
    for r,times in records:
        if r['stage']=='formal':
            k=blocks.setdefault(r['block'],{})
            assert r['mode'] not in k
            k[r['mode']]=r['next']
    assert sorted(blocks)==list(range(1,9))
    for other in ('O','OM'):
        diffs=[b['AP']-b[other] for b in blocks.values()]
        counts=Counter({0:1})
        for j in range(8):
            prev=counts
            counts=Counter()
            for x,n in prev.items():
                for d in diffs:counts[x+d]+=n
        assert sum(counts.values())==8**8
        ci=[];running=0
        for x,n in sorted(counts.items()):
            for q in (1,39):
                if 40*running < q*8**8 <=40*(running+n):ci.append(x/8)
            running+=n
        print('Next per block AP minus',other,'mean',sum(diffs)/8,'95% percentile interval',ci)
        assert (sum(diffs)/8,ci)==dict(O=(2.5,[1.25,3.5]),OM=(1.0,[-0.5,2.25]))[other]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,help='Public evidence root for native decoding')
    args=ap.parse_args()
    if not __debug__:ap.error('Enable assertions.')
    cases=read_cases(HERE/'diagnostic.jsonl')
    assert len(cases)==27
    results=replay.replay(cases,args.repo.resolve() if args.repo else None)
    orders=list(itertools.permutations(['O','OM','AP']))
    blocks=[(0,0),(2,3),(1,1),(3,5),(0,0),(3,2),(1,5),(0,4),(2,0)]
    for j,(case,(outcome,times)) in enumerate(zip(cases,results,strict=True)):
        run=case['run']
        rot,k=blocks[j//3]
        idx=j+1 if j<3 else j-2
        assert run['stage']==('smoke' if j<3 else 'formal') and run['index']==idx
        assert run['block']==(1 if j<3 else j//3)
        assert run['rotation']==rot and run['mode']==orders[k][j%3]
        assert int(run['id'],16)==(0x58000000 | rot<<16 | ['O','OM','AP'].index(run['mode'])<<12 |
                                   ((64 if j<3 else 200)+idx))
        assert run['retry']==0
        # Retain the two gateway retries before the readiness barrier.
        gw=case['events']['gateway']
        errors=replay.events(gw,'ERROR')
        barrier=replay.one(gw,'REGISTRY_BARRIER')
        expected_retry=int(j>=3 and idx in {8,15})
        assert len(errors)==outcome['errors']==expected_retry
        assert all(q[1]<barrier[1] and q[2:5]==[-10,2,0] for q in errors)
        pos,rr,ch=reconstruct(case)
        for e,tag in enumerate(('old','next')):
            r=[x for x in rr if x['wave']==e]
            assert len(r)==outcome[tag+'_due']
            assert sum(x['result']=='verified' for x in r)==outcome[tag]
        assert sum(x['private_seen'] for x in ch)==outcome['new_private']
        # The reference replay returns elapsed times for accepted verdicts only.
        assert len(times)==sum(x['result']=='verified' for x in rr)
        ends=[r for unit in case['events'].values() for r in replay.events(unit,'VERIFY_END')]
        assert len(ends)==sum(x['result']!='unassembled' for x in rr)
        assert sum(r[4]!=0 for r in ends)==sum(x['result']=='rejected' for x in rr)
        assert all(q['observation'] in ('outside_mask','neither','failed_null','delivered')for q in pos)
        if j==24:
            assert outcome['index']==22 and outcome['mode']=='O'
            assert outcome['complete']==1 and outcome['new_private']==2 and outcome['responses']==0
    paired(results)
    for stage in ('smoke','formal'):
        logs=[c for c in cases if c['run']['stage']==stage]
        sub=summary(logs)
        print('Diagnostic',stage,len(logs),'runs')
        for m in replay.MODES:
            items=[rec for rec,_ in results if rec['stage']==stage and rec['mode']==m]
            print(m,'old',sum(x['old'] for x in items),'next',sum(x['next'] for x in items),
                  'complete',sum(x['complete'] for x in items),'of',len(items))
        print('Planned changes',sub['changes'])
        print('Trigger positions',dict(sub['triggers']))
        print('Data positions',dict(sub['all']))
if __name__=='__main__':main()
