"""Check the three next-wave layouts and all old-frame charges from schedule fields only."""
import itertools, json
from pathlib import Path
HERE=Path(__file__).resolve().parent

def demand(n,leaves,mode):
    active={n+i for i in leaves}
    assert len(active)==len(leaves)>1
    symbols={('H',k) for k in active} if mode=='O' else set()
    while active!={1}:
        parents={k//2 for k in active}
        for u in parents:
            left,right=2*u in active, 2*u+1 in active
            if mode=='A' or mode=='M' and left and right:
                symbols.add(('P',u))
            elif left!=right:
                symbols.add(('H',2*u+int(left)))
        active=parents
    return symbols

def check():
    data=json.loads((HERE/'layouts.json').read_text(encoding='utf8'))
    order=data['order']
    assert sorted(order)==list(range(32))
    a=json.loads((HERE/'schedule.json').read_text(encoding='utf8'))
    b=json.loads((HERE.parent/'onair'/'witness.json').read_text(encoding='utf8'))
    rows=data['plans']
    assert len(rows)==9 and {(d['family'],d['B'])for d in rows}==set(itertools.product(['O','OM','AP'],[217,235,236]))
    for k in ('O','OM','AP'):
        assert all(a[k][j]==b[k][j]for j in ('assigned','initial','requested','selected','changed'))
    for d in rows:
        method=d['family']
        assert set(d['changed'])<=set(d['owners'])
        assert d['q']==len(d['owners'])==len(set(d['owners']))
        assert d['u']==len(d['changed'])<=8
        if d['B'] in (235,236):
            assert a[method]['selected'][1]==d['owners']
            assert a[method]['changed']==d['changed']
        z=[0,0,1,1]*8
        y=[z[i]^int(i in d['changed']) for i in range(32)]
        for wave in (0,1):
            label=y if wave else z
            owners=d['owners'] if wave else range(8)
            gen=d['generators'][wave]
            assert gen in {'O':('OO',),'OM':('OO','OM','MO','MM'),'AP':('AA',)}[method]
            sets=[demand(32 if wave else 8,[order[i] if wave else i for i in owners if label[i]==v],gen[v]) for v in (0,1)]
            n0,n1=map(len,sets)
            both=len(sets[0]&sets[1])
            tx,c,l,r,x=d['packing'][wave]
            assert 0<=c<=both and 0<=l<=n0-both and 0<=r<=n1-both and 1<=x<=135
            suffix=6+135-x if x<135 else 0
            notice=min(68,61+d['u']) if d['u'] and not wave else 0
            sizes=[16+34*(n0-c-l)+suffix,16+6+x+34*(c+l+r)+notice,16+34*(n1-c-r)+suffix]
            assert sizes==d['next_lengths' if wave else 'old_lengths']
            assert sum(sizes)==tx and max(sizes)<=16+d['B']
            if wave:
                assert sizes=={217:[220,225,220],235:[234,251,234],236:[233,252,233]}[d['B']]
                assert sum((n+232)//233 for n in sizes)=={217:3,235:6,236:4}[d['B']]
            if d['B']==236:
                h=a[method]['old_body_shift'] if not wave else 0
                assert [sizes[0]+h,sizes[1]-h,sizes[2]+h]==a[method]['frame_lengths'][wave]
        assert d['charged']==sum(d['old_lengths']+d['next_lengths'])+46*d['u']
    print('Table VI checked for nine schedules. Radio results for OM and AP at 217 bytes are checked separately in boundary217.')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions.')
    check()
