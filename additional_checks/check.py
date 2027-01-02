"""Check attached tables offline. Optionally rerun the solvers and packet replays."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
EX=ROOT/'experiments'


def rows(file):
    with (ROOT/file).open(encoding='utf-8',newline='') as f:
        yield from csv.DictReader(f)


def data(file):
    return json.loads((ROOT/file).read_text(encoding='utf8'))


def manifest():
    entries=(ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    for row in entries:
        h, filename=row.split('  ',1)
        file=(ROOT/filename).resolve()
        assert file.is_relative_to(ROOT) and file.is_file(),filename
        assert hashlib.sha256(file.read_bytes()).hexdigest()==h,filename
    print('Verified',len(entries),'SHA-256 entries.')


def orders():
    layouts=list(rows('experiments/orders.csv'))
    assert len(layouts)==2048
    perm=[tuple(int(r[str(i)])for i in range(32)) for r in layouts]
    assert len(set(perm))==len(layouts) and all(sorted(p)==list(range(32)) for p in perm)
    sets=defaultdict(list)
    for x in rows('experiments/service.csv'):
        q=list(map(int,(x['O'],x['OM'],x['AP'])))
        key=tuple(x[k]for k in ('M','layout','A','B','policy'))
        assert -1<=q[0]<=q[1]<=q[2]<=int(key[0])
        assert int(x['draw'])==len(sets[key])+1
        sets[key].append(q)
    assert len(sets)==64 and all(len(r)==2048 for r in sets.values())
    verified=set()
    for r in rows('experiments/distribution.csv'):
        k=tuple(r[a]for a in ('M','layout','A','B','policy'))
        j=['O','OM'].index(r['reference'])
        assert (k,j) not in verified
        verified.add((k,j))
        result=sets[k]
        assert len(result)==int(r['draws']) and all(q[j]>=0 for q in result)
        assert sum(q[j] for q in result)==int(r['sum_reference'])
        assert sum(q[2] for q in result)==int(r['sum_AP'])
        gaps=sorted(q[2]-q[j] for q in result)
        hist=dict(tuple(map(int,pair.split('=')))for pair in r['gap_counts'].split())
        assert hist==Counter(gaps)
        assert hist.get(0,0)==int(r['ties'])==2048-int(r['wins'])
        assert abs(sum(gaps)/len(gaps)-float(r['mean_gap']))<=0.000000501
        for name,pct in [('min',0),('p05',5),('median',50),('p95',95),('max',100)]:
            assert int(r[name])==gaps[max(0,(len(gaps)*pct-1)//100)]
    assert len(verified)==100
    for k,result in sets.items():
        for j in range(2):
            if (k,j) not in verified:
                assert all(q[j]==-1 for q in result)
    focus=sets['16','P','135','235','allow']
    assert Counter(a-b for _,b,a in focus)=={0:887,1:1159,2:2}
    assert all((b,a)==(12,14) for _,b,a in sets['32','P','135','235','allow'])
    print('S9-A. Verified 2,048 orders, 131,072 settings and 100 AP gap distributions.')


def plans():
    frames=data('experiments/grouped_id1.json')
    caps=list(rows('experiments/feedback.csv'))
    assert [int(r['max_changes'])for r in caps]==list(range(17))
    for fmt,admitted,minimum in [('O',10,4),('OM',12,4),('AP',14,6)]:
        f=frames[fmt]
        assert min(j for j,r in enumerate(caps) if int(r[fmt])==admitted)==minimum
        assert all(int(r[fmt])==admitted for r in caps[minimum:])
        assert sorted(i for g in f['classes'].values() for i in g)==list(range(16))
        assert len(f['logical_ack_slots'])==f['active_movers']==minimum
        a,b=(f['outcomes'][k]for k in ('all','none'))
        assert [a['ack_count'],b['ack_count']]==[minimum,0]
        assert a['completed']==b['completed'] and list(map(len,a['completed']))==[8,admitted]
        assert sum(map(sum,f['frame_bytes']))+46*minimum==f['application_bytes_excluding_uploads']
    print('S8-C. Feedback limits and logical owner counts agree.')
    scores={}
    for r,c in zip(rows('experiments/star.csv'),data('experiments/star_certificates.json'),strict=True):
        k=(r['order'],r['layout'],int(r['body']),int(r['require_all']),r['policy'])
        assert tuple(c['key'])==k and k not in scores
        scores[k]=(int(r['q']),int(r['total_bytes']),int(r['changes']))
        assert scores[k]==(c['q'],c['total'],c['moves'])
        assert r['assignment']==c['selected']
        assert c['q']==12-c['selected'].count('-') and c['moves']<=8
        assert not k[3] or set('012')<=set(c['selected'])
        total=20*85+46*c['moves']
        for w in ('old','new'):
            b=c[w]['bodies']
            assert max(b)<=k[2] and sum(v+16 for v in b if v)==c[w]['bytes']
            total+=c[w]['bytes']
        assert total==c['total']
    assert len(scores)==108
    for cap,expected in [(201,(47,57,3,10)),(217,(68,90,8,36)),(235,(71,96,8,42))]:
        for req in (0,1):
            pairs=[(a,scores[g,l,b,t,'allow'])for (g,l,b,t,p),a in scores.items()
                   if b==cap and req==t and p=='keep']
            assert (sum(a[0]for a,b in pairs),sum(b[0]for a,b in pairs),
                    sum(a[0]<b[0]for a,b in pairs),sum(b[2]for a,b in pairs))==expected
    print('S20-I. Verified 108 star certificates and aggregate counts.')


def network():
    board=data('logs/check_notices.json')['board_observations']
    c=board['counts']
    assert c['notices']==c['requests']==757 and c['observations']-c['new']==78
    assert board['paths']['missing_notice']['receivers']==39
    assert [board['missing_inputs'][f]for f in ('position_2','position_3','rx_failed','gap')]==[19,20,17,22]
    trials=data('logs/notice_replay.json')['results']
    for name,values in [('original',(3660,5704,8139,4474,580)),('private',(3660,6604,8139,4799,648)),
                        ('shift',(4325,6776,8462,4514,588)),('shared',(4972,7900,8774,4768,596)),
                        ('both',(4972,9132,8774,5129,668))]:
        s=trials['iid']['totals'][name]
        v=(s['notice_received'],s['old_completed'],s['new_completed'],
           round(s['total_application_bytes']/1200),trials['shared']['totals'][name]['all_promises_success'])
        assert values==v and s['all_promises_success']==0
    grid=list(rows('timing/timing_sweep.csv'))
    assert len(grid)==77
    for r in grid:
        assert sum(int(r[k]) for k in ('old_ontime','next_ontime','valid_late','invalid_incomplete'))==int(r['old_due'])+int(r['next_due'])
        assert int(r['joint'])==sum(int(r['joint_'+i]) for i in ('1','37','39','41'))
    def point(case,delay=40,loss=0):
        the_row,=[r for r in grid if r['case']==case and r['policy']=='change'
                  and float(r['spacing_ms'])==delay and float(r['iid'])==loss]
        return the_row
    assert [int(point(k,t)['joint']) for k,t in [('spacing',50),('spacing',40),('guard',40),('release',40)]]==[1,107,148,1200]
    assert int(point('loss_control',loss=0.15)['joint'])==0
    assert int(point('loss_control',loss=0.15)['next_ontime'])==8139
    print('S17-I, S17-J and S23-E. Checked the two outcome sources and 77 timing summaries.')


def rerun(args):
    repo=args.repo.resolve()
    assert (repo/'archives').is_dir()
    def run(file,*extra):
        print('Running',file,flush=True)
        subprocess.run([sys.executable,'-B',str(ROOT/file),*extra],check=True)
    run('boundary236/matched.py',repo)
    run('loss_audit/check.py','--repo',repo)
    run('numerics/check.py','--repo',repo)
    run('protection/replay.py','--repo',repo)
    run('protection_audit/audit.py','--repo',repo)
    run('logs/check_notices.py','--repo',repo)
    run('logs/notice_replay.py','--repo',repo)
    run('timing/timing_sweep.py','--repo',repo)
    if args.bin_dir:
        exe=lambda name: args.bin_dir.resolve()/(name+('.exe' if os.name=='nt' else ''))
        text=subprocess.check_output([str(exe('feedback'))],text=True)
        assert text==(EX/'feedback.csv').read_text(encoding='utf8')
        run('experiments/permutations.py','--repo',repo,'--binary',exe('capacity'),'--check')
        run('experiments/crosscheck.py','--repo',repo)
        run('experiments/star.py','--binary',exe('star'))
        run('experiments/verify_star.py')
        run('typed_star/solve.py','--binary',exe('enumerate'))
        if args.native:
            run('onair/plan.py','--repo',repo,'--binary',exe('planner'))
    if args.native:
        run('experiments/grouped_id1.py','--repo',repo,'--check')
        run('radio/replay.py','--repo',repo)
        run('id1/validate.py','--repo',repo)
        run('onair/replay41.py','--repo',repo)
        run('protection/replay.py','--repo',repo,'--native','--jobs','2')
        run('logs/notice_replay.py','--repo',repo,'--native')
        run('timing/verify_native.py','--repo',repo)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path)
    p.add_argument('--bin-dir',type=Path)
    p.add_argument('--native',action='store_true')
    args=p.parse_args()
    if not __debug__:
        p.error('Run with assertions enabled.')
    if (args.bin_dir or args.native) and not args.repo:
        p.error('Supply --repo when rebuilding.')
    manifest()
    orders()
    plans()
    network()
    subprocess.run([sys.executable,'-B',str(ROOT/'radio/summary.py')],check=True)
    for name in ('loss_audit/check.py','numerics/check.py','id1/positions.py','id1/validate.py',
                 'typed_star/solve.py','typed_star/verify_dp.py','onair/results41.py','onair/paired_service.py',
                 'onair/cohort_check.py', 'boundary236/layouts.py', 'boundary236/check.py',
                 'paired236/check.py','paired236/orders.py','boundary217/check.py','delivery_costs.py','id41_plans_and_gaps/shared_misses.py'):
        subprocess.run([sys.executable,'-B',str(ROOT/name)],check=True)
    pooled=json.loads(subprocess.check_output([sys.executable,'-B',str(ROOT/'pooled/check.py')]))
    assert pooled==data('pooled/results.json')
    print('Verified ID 1 results and paired 32-block intervals.')
    if args.repo:
        subprocess.run([sys.executable, '-B', str(ROOT/'id41_plans_and_gaps/capacity450.py'), str(args.repo)], check=True)
        subprocess.run([sys.executable, '-B', str(ROOT/'id41_plans_and_gaps/subsets217.py'), '--repo', str(args.repo)], check=True)
        rerun(args)
    print('All requested checks passed.')
