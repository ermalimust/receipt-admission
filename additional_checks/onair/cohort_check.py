"""Recompute the post hoc split at B=235 from published recipient data.
Usage: python -B cohort_check.py PATH_TO_RECEIPT_ADMISSION_REPOSITORY
Or place in additional_checks/onair and run without arguments.
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv, json, sys
sys.dont_write_bytecode=True
if not __debug__: raise SystemExit("Enable assertions.")
here=Path(__file__).resolve().parent
folder=Path(sys.argv[1]).resolve()/'additional_checks'/'onair' if len(sys.argv)>1 else here
sys.path.insert(0,str(folder))
from paired_service import episodes, classify, intervals, MODES
w=json.loads((folder/'witness.json').read_text(encoding='utf8'))
selected={k:set(v['selected'][1])for k,v in w.items()}
common=selected['OM'] & selected['AP']
added=selected['AP']-selected['OM']
assert common==selected['OM'] and len(common)==12 and added=={1,20}
assert selected['AP']==selected['PR'] and not selected['AP']&selected['O']
with (folder/'receipts.csv').open(encoding='utf8')as f:
    verdicts={(int(x['block']),x['mode'],int(x['wave']),int(x['owner'])):x for x in csv.DictReader(f)if x['stage']=='formal'}
assert len(verdicts)==1312
rows={}
for item in episodes('onair/episodes.jsonl'):
    b,k=item['run']['block'],item['run']['mode']
    assert (b,k)not in rows
    (old,new),board,*_=classify(item,w[k],True)
    for wave,owners in ((0,set(range(8))),(1,selected[k])):
        assert (old,new)[wave]=={i for i in owners if verdicts[b,k,wave,i]['result']=='verified'}
    if k in ('AP','PR'):
        assert len({board[i]for i in added})==1
        assert len(new&added) in (0,2)
        assert len({verdicts[b,k,1,i]['board']for i in added})==1
        if k=='AP' and not added&new:
            assert b==12
            assert all(verdicts[b,k,1,i]['result']=='rejected'and verdicts[b,k,1,i]['mask_differs']=='1'for i in added)
    admit=int(len(old)==8)
    rows[b,k]=dict(old_ok=admit,all_new=len(new),credit=len(new)*admit,
        common=len(new&common),extra=len(new&added),common_credit=admit*len(new&common),
        extra_credit=admit*len(new&added))
assert len(rows)==64
totals={k:dict(sum((Counter(rows[b,k])for b in range(1,17)),Counter()))for k in MODES}
assert [totals[k]['credit']for k in MODES]==[132,121,124,192]
assert [totals[k]['common_credit']for k in ('OM','AP','PR')]==[121,104,164]
assert [totals[k]['extra_credit']for k in ('AP','PR')]==[20,28]
diffs={f'{a}_minus_{b}_credit':[rows[j,a]['credit']-rows[j,b]['credit']for j in range(1,17)]
       for a,b in [('AP','OM'),('AP','O'),('PR','AP')]}
out=dict(totals=totals,paired_mean_and_95_percent_interval=intervals(diffs))
print(json.dumps(out,indent=2))
