"""S24. Recompute selected costs and resample whole episodes or adjacent pairs.

Python 3.10+ (standard library only). No raw streams or hardware required.
Use python -B repeat_cost.py [../BENCH1_evidence.zip] to check the model.
"""
from pathlib import Path
from collections import defaultdict
import csv
import io
import json
from random import Random
from statistics import quantiles
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
HZ = 32768
DRAWS = 20000
SEED = 32199
ROLES = "CEFG"
MODES = ("O", "AP")


def check(ok, cause):
    if not ok:
        raise ValueError(cause)


def read_input():
    with (HERE / 'receiver_activity.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = [{k: v if k in ('mode','receiver') else int(v) for k, v in r.items()}
                for r in csv.DictReader(f)]
    roster = {(t, r) for t in range(2,201) for r in ROLES}
    check(len(rows)==796 and {(r['episode'],r['receiver']) for r in rows}==roster, 'incomplete cohort')
    for r in rows:
        old, new = r['verify_old_ticks'], r['verify_next_ticks']
        check(old+new == r['verify_ticks'] and r['verified']==(old>0)+(new>0), 'verification times')
        check(r['positions']==10 and r['subscribed_B']=={'O':720,'AP':652}[r['mode']], 'schedule')
        check(r['pair']==(1+r['episode'])//2, 'allocation')
        check(r['ack_queued']==(r['ack_prep_ticks']>0) and r['ack_queued']>=r['ack_received'], 'ACK')
        check(r['install_ok']==(r['install_ticks']>0) and r['restore_ok']==(r['restore_ticks']>0), 'API')
        check(all(v>=0 for v in r.values() if isinstance(v,int)), 'negative duration')
    return rows


def archive_check(rows, archive):
    """Check independent public exports. Prep, wait and config durations come from local ticks."""
    with ZipFile(archive) as z:
        def get(name):
            return list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
        waves = {(int(v['episode']),v['receiver'],v['wave']):v for v in get('receiver_waves.csv')}
        windows = {(int(v['episode']),v['receiver']):v for v in get('windows/receiver_windows.csv')}
        ep = {int(v['episode']):v for v in get('episodes.csv') if v['status']=='validated'}
    check((len(ep),len(windows),len(waves))==(199,796,1592), 'export totals')
    for r in rows:
        n,b = r['episode'],r['receiver']
        check(ep[n]['mode']==r['mode'] and int(ep[n]['pair'])==r['pair'], 'allocation mismatch')
        for wave in ('old','next'):
            v = waves[n,b,wave]
            ticks = r['verify_'+wave+'_ticks']
            check(ticks==int(v['ticks'] or 0) and (ticks>0)==(v['outcome']=='verified'), 'wave mismatch')
        w = windows[n,'R'+str(ROLES.index(b))]
        for a,c in [('ack_queued','ack_queued_ok'),('install_ok','install_api_ok'),('ack_received','gateway_ack_valid')]:
            check(r[a]==int(w[c]), 'window mismatch '+str((n,b,a)))
    return {n for n,v in ep.items() if int(v['recovered_setup'])}


def episodes(rows):
    # Sum across receivers first. Never discard charge on an incomplete wave.
    batches = defaultdict(list)
    for r in rows:
        batches[r['episode']].append(r)
    results = []
    for n, group in sorted(batches.items()):
        m = group[0]['mode']
        check(all(r['mode']==m for r in group), 'mixed episode')
        def total(k):
            return sum(r[k] for r in group)
        def cpu(k):
            return 3 * 3.3 * 1000/HZ * total(k)
        rx = 3 * 5.2 * .004 * (total('subscribed_B') + 12*total('positions'))
        fixed = 3 * 5.2 * 1.10 * total('positions')
        tx = 3 * 4.8 * .004 * (46+12) * total('ack_queued')
        verify, prep = cpu('verify_ticks'), cpu('ack_prep_ticks')
        change = cpu('install_ticks') + cpu('restore_ticks')
        other = tx + verify + prep + change
        results.append(dict(episode=n, pair=group[0]['pair'], mode=m, verified=total('verified'),
                            verify_ticks=total('verify_ticks'), queued=total('ack_queued'),
                            installed=total('install_ok'), rx_packet=rx, rx_fixed=fixed,
                            ack_tx=tx, verify=verify, ack_prep=prep, install_restore=change,
                            packet=rx+other, fixed=fixed+other))
    return results


def summary(data):
    def total(k):
        return sum(r[k] for r in data)
    s = total('verified')
    check(s>0,'undefined pooled ratio')
    return dict(episodes=len(data), verified=s, queued=total('queued'), installed=total('installed'),
                mean_check_ms=1000*total('verify_ticks')/HZ/s, scheduled_positions_per_verified=40*len(data)/s,
                **{k:total(k)/s for k in ('rx_packet','rx_fixed','ack_tx','verify','ack_prep',
                                          'install_restore','packet','fixed')})


def vec(e):
    return (e['verified'], e['packet'], e['fixed'], e['verify_ticks']*1000/HZ)


def pooled(v):
    denom = sum(row[0] for row in v)
    check(denom>0,'undefined resampled ratio')
    return tuple(sum(col)/denom for col in list(zip(*v))[1:])


def diff(a,b):
    return tuple(x-y for x,y in zip(a,b))


def ci(point, samples):
    out={}
    for key,value,x in zip(('packet','fixed','mean_check_ms'),point,zip(*samples)):
        pct = quantiles(x,n=40,method='inclusive')
        out[key] = [value, pct[0], pct[-1]]
    return out


def summarize(data, flagged=None):
    arms = {m:[e for e in data if e['mode']==m] for m in MODES}
    check([len(a) for a in arms.values()]==[100,99], 'arm counts')
    check([summary(a)['verified'] for a in arms.values()]==[727,724], 'verified counts')
    res = dict(seed=SEED, draws=DRAWS, all_evaluable={}, matched={})
    rng = Random(SEED)
    for m,arm in arms.items():
        counts = list(map(vec,arm))
        samples = [pooled(rng.choices(counts,k=len(counts))) for _ in range(DRAWS)]
        res['all_evaluable'][m] = dict(components=summary(arm), interval=ci(pooled(counts),samples))
    lookup = {(e['pair'],e['mode']):e for e in data}
    pairs = [(lookup[j,'O'],lookup[j,'AP']) for j in range(2,101)]
    check(len(lookup)==199 and lookup[1,'O']['verified']==8,'unmatched case')
    def contrast(p):
        a,b = zip(*p)
        return diff(pooled(a),pooled(b))
    for m,arm in zip(MODES,zip(*pairs)):
        res['matched'][m]=summary(arm)
    values = [(vec(o),vec(a)) for o,a in pairs]
    point = contrast(values)
    samples = [contrast(rng.choices(values,k=len(values))) for _ in range(DRAWS)]
    res['matched']['O_minus_AP']=ci(point,samples)
    loo = [contrast(values[:i]+values[i+1:]) for i in range(len(values))]
    res['matched']['omit_one_pair_min_max'] = {k:[min(x),max(x)] for k,x in
                                              zip(('packet','fixed','mean_check_ms'),zip(*loo))}
    if flagged is not None:
        retained = [v for v,p in zip(values,pairs) if all(e['episode'] not in flagged for e in p)]
        check(len(retained)==60,'flagged setup exclusion')
        res['without_flagged_starts'] = dict(pairs=len(retained),
                                             O_minus_AP=contrast(retained))
    return res


if __name__=='__main__':
    source=read_input()
    flagged=archive_check(source,Path(sys.argv[1])) if len(sys.argv)>1 else None
    data=episodes(source)
    result=summarize(data,flagged)
    with (HERE/'episode_costs.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    print(json.dumps(result,indent=2))
    (HERE/'repeat_summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
