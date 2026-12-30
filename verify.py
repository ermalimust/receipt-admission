"""Read the numbered archives in place and reconstruct the reported rows with Python 3.10+."""
from pathlib import Path
from collections import defaultdict,Counter
from statistics import median
import json, zipfile, io, csv, hashlib, sys, struct, zlib, argparse
ROOT=Path(__file__).resolve().parent
def check(ok,why):
    if not ok:raise ValueError(why)
def digest(f):
    h=hashlib.sha256()
    with f.open('rb') as stream:
        for b in iter(lambda:stream.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def verify_release():
    count=0
    for row in (ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        pin,n=row.split('  ',1)
        f=ROOT/n
        check(f.resolve().is_relative_to(ROOT) and digest(f)==pin,n)
        count+=1
    print('Verified release files:',count)
class Archive:
    def __init__(self,i):
        self.folder=ROOT/'archives'/('%02d'%i)
        self.mapping={}
        for file in sorted(self.folder.glob('*.zip')):
            with zipfile.ZipFile(file) as z:
                for k in z.namelist():
                    check(k not in self.mapping and not k.startswith('/') and '..' not in Path(k).parts,k)
                    self.mapping[k]=file
        check(self.mapping,'Missing archive '+str(i))
    def data(self,s):
        names=[n for n in self.mapping if n==s or n.endswith('/'+s.lstrip('/'))]
        if s in self.mapping:names=[s]
        check(len(names)==1,(s,names))
        n=names[0]
        with zipfile.ZipFile(self.mapping[n]) as z:
            return z.read(n)
    def json(self,s):return json.loads(self.data(s))
    def rows(self,s):
        return list(csv.DictReader(io.StringIO(self.data(s).decode('utf-8-sig'))))
    def inventory(self):
        if not (self.folder/'inventory.csv').exists():return
        with (self.folder/'inventory.csv').open('r',encoding='utf8') as f:
            entries={r['entry']:r for r in csv.DictReader(f)}
        check(entries.keys()==self.mapping.keys(),'Entry inventory mismatch')
        for p in set(self.mapping.values()):
            with zipfile.ZipFile(p) as z:
                for k in z.namelist():
                    v=entries[k]
                    check(v['volume']==p.name and int(v['bytes'])==z.getinfo(k).file_size and hashlib.sha256(z.read(k)).hexdigest()==v['sha256'],k)
def trials(a):
    case={x['case']:x for x in a.json('two_board/cases.json')['cases']}
    wire={x['case']:x for x in a.json('two_board/wire_fixtures.json')['cases']}
    check(len(case)==len(wire)==96,'fixture count')
    rx=a.rows('two_board/receiver.csv')
    acknowledgments=a.rows('two_board/gateway.csv')
    final=[x for x in acknowledgments if x['phase'] in ('2','3')]
    def key(x):return int(x['trial']),int(x['case'])
    ack={key(x):x for x in final}
    check(len(rx)==len(ack)==len(final)==len(set(map(key,rx)))==288 and set(ack)==set(map(key,rx)),'matching')
    check(Counter(int(x['case']) for x in rx)==Counter({k:3 for k in case}),'repeats')
    fragments=defaultdict(set)
    packets=a.rows('two_board/inputs.csv')
    for x in packets:
        t,c=key(x); j=int(x['fragment'])
        check((t,c) in ack,'unexpected trial')
        b=bytearray.fromhex(wire[c]['fragments'][j])
        # The four-byte wrapper is followed by the header. CRC skips its own field.
        struct.pack_into('<I',b,12,t)
        struct.pack_into('<I',b,30,zlib.crc32(b[4:30]+b[34:]))
        check(bytes.fromhex(x['hex'])==bytes(b),('fragment',t,c,j))
        fragments[t,c].add(j)
    timings=defaultdict(list)
    for v in rx:
        t,c=key(v)
        k=case[c];r=ack[t,c]
        check(fragments[t,c]==set(range(len(wire[c]['fragments']))),('incomplete',t))
        for field in ('verify_us','reason','internal_hash_calls','leaf_hash_calls','assembly_us'):
            check(v[field]==r[field],(t,field))
        check(int(v['accepted'])==int(k['expected_accept'])==int(r['expected_accept'])==(int(r['phase'])==2),(t,'decision'))
        for u,w in [('n','n'),('index','index'),('mode','mode'),('variant','variant'),('reason','expected_reason'),('internal_hash_calls','expected_internal_hashes'),('leaf_hash_calls','expected_leaf_hashes'),('helpers_len','helpers_size'),('helpers_crc','helpers_crc32')]:
            check(int(v[u])==k[w],(t,u))
        check((v['reconstructed_root'] or None)==k['expected_root_hex'],(t,'reconstructed value'))
        check(0<=int(v['verify_us'])<=int(v['assembly_us']) and int(v['timer_hz'])==32768,(t,'timer'))
        check(r['slot']==r['subevent']==r['tx_status']=='0',(t,'radio'))
        if k['expected_accept']:timings[c].append((t,int(v['verify_us'])))
    s10=[]; pooled=defaultdict(list)
    normal=a.rows('two_board/normal_timing.csv')
    check(len(timings)==len(normal)==12,'normal cases')
    for r in normal:
        c=int(r['case']); k=case[c]; m=timings[c]
        check(len(m)==3 and m==list(zip(json.loads(r['trial_ids']),json.loads(r['verify_logged_floor_us_samples']))),('saved timing',c))
        values=[v for t,v in m]
        pooled[k['n'],k['mode']]+=values
        s10.append([k['n'],k['index'],'Ordinary' if k['mode']==1 else 'Parity',k['expected_internal_hashes'],median(values),min(values),max(values)])
    check([median(pooled[32,j]) for j in (1,2)]==[1251,610],'medians')
    check(len(packets)==684 and sum(int(x['accepted']) for x in rx)==36,'observations')
    print('S10: 96 cases x 3, 684 fragments, 288 matched verdicts, 36 positive and 252 negative trials. N=32 medians O/AP 1251/610 us.')
    return s10
def times(a):
    rows=a.rows('performance/metrics/all_runs.csv')
    paired=defaultdict(dict)
    for r in rows:paired[r['case_id'],r['repeat']][r['engine']]=r
    check(len(rows)==252 and len(paired)==126,'run count')
    for k,v in paired.items():
        for col in ('keep_q','migrate_q','peak_states'):check(v['fast'][col]==v['reference'][col],(k,col))
    vi=[];s21=[];s22=[];s23=[]
    for i in range(36,42):
        pair=[paired['native'+str(i),str(r)] for r in range(3)]
        def med(engine,k):return median(float(x[engine][k]) for x in pair)
        vi.append([i,'%.3f'%med('reference','elapsed_seconds'),'%.3f'%med('fast','elapsed_seconds'),'%.1f'%median(float(x['reference']['elapsed_seconds'])/float(x['fast']['elapsed_seconds']) for x in pair)])
        s21.append([i,'%.2f'%(1000*med('reference','dp_seconds'))]+['%.2f'%(1000*med('fast',k+'_seconds')) for k in ('dp','kernel_core','reconstruction','validation','publication')])
    def service(v,k):
        x=[int(r[k]) for r in v if r[k] not in ('','None','-')]
        if not x:return '--'
        if min(x)==max(x):return str(min(x))
        return '%s--%s'%(min(x),max(x))
    for i in range(18):
        pr='P%02d'%i
        job=a.json('performance/results/formal_v1/'+pr+'_prefix_r0_fast.json')['condition']['definition']
        part=[r for r in rows if r['case_id'].startswith(pr+'_')]
        check(len(part)==12,pr)
        def span(engine):
            s=[float(x['elapsed_seconds']) for x in part if x['engine']==engine]
            return '%.3f--%.3f'%(min(s),max(s))
        s22.append([pr]+[job[k] for k in ['M','N','B','old_count','U']]+[service(part,'keep_q')+'/'+service(part,'migrate_q'),span('reference'),span('fast'),max(int(v['peak_states']) for v in part)])
    model=a.rows('timing/metrics/all_cases.csv')
    check(len(model)==80,'timing study')
    for n in (32,64,128,256,512):
        def filt(m,t):
            x=[r for r in model if r['kind']=='scale' and int(r['N'])==n and r['model']==m and float(r['multiplier'])==t]
            check(len(x)==2,(n,m,t))
            return x
        u=filt('uniform',1);base=filt('ap',1)
        s23.append([n,int(round(float(u[0]['next_allowance_ms']))),'%.2f'%float(base[0]['next_allowance_ms'])]+[service(p,'migrate_q') for p in (u,base,filt('ap',2))])
    print('VII, S21, S22, S23: 252 executions, 126 planner pairs, 80 allowance records.')
    return vi,s21,s22,s23
def dynamic(a,b):
    rows=a.rows('dynamic/metrics/episodes.csv');cuts=a.rows('dynamic/metrics/certificate_latencies.csv')
    bounds=b.rows('dynamic/metrics/boundary_episodes.csv')
    check(len(rows)==len(bounds)==8 and len(cuts)==66,'episode count')
    check(all(int(v['old_obligations_preserved'])==8 for v in rows) and all(int(v['old_preserved'])==8 for v in bounds),'old obligations')
    s11=[];s12=[]
    for scenario in ('stable','frequent_refresh','anchor_delay','supersede_before_completion'):
        trials=sorted((r for r in rows if r['scenario']==scenario),key=lambda r:r['repeat'])
        times=[float(r['since_job_start']) for r in cuts if r['scenario']==scenario]
        check(len(trials)==2 and times,scenario)
        s11.append([scenario,len(times),'%.3f--%.3f'%(min(times),max(times)),sum(int(t['discarded_prepared_candidates']) for t in trials),','.join(t['final_q'] for t in trials)])
    for scenario in ('churn_then_settle','churn_to_cutoff','ready_before_cutoff','ready_after_cutoff'):
        trials=sorted((r for r in bounds if r['scenario']==scenario),key=lambda r:r['repeat'])
        check(len(trials)==2 and len({r['latest_ready_budget_seconds'] for r in trials})==1,scenario)
        def total(k):return sum(int(r[k]) for r in trials)
        s12.append([scenario,'%.3f'%float(trials[0]['latest_ready_budget_seconds']),total('started_jobs'),'%d/%d'%(total('superseded_jobs'),total('cutoff_jobs')),'/'.join(t['final_q'] for t in trials)])
    print('S11 and S12: 8 replacement and 8 boundary episodes. Eight old commitments preserved in each.')
    return s11,s12
def timing_control(a):
    data=a.rows('inputs/seed_metrics.csv')
    check(len(data)==76800,'timing rows')
    pairs=defaultdict(dict)
    for row in data:
        if row['policy']!='migrate':continue
        d=pairs[row['scenario_id'],row['repetition']]
        k=row['cell'],row['seed'];check(k not in d,k)
        d[k]=tuple(int(row[f]) for f in ('all_promises_success','new_completed','old_completed','deadline_violations','invalid_or_incomplete'))
        check(sum(d[k][1:])==22,k)
    total=0;result=[]
    for (scenario,arm),x in sorted(pairs.items()):
        if arm!='original':continue
        y=pairs[scenario,'repeat_short']
        check(len(x)==1200 and x.keys()==y.keys(),scenario)
        if scenario.endswith('_nominal') and 'p0.00' not in scenario:
            total+=len(x)
            check(all(x[k][1]==y[k][1] for k in x),scenario)
        if scenario.startswith(('iid_p0.00','shared_p0.15')):
            all22,new,old,late,invalid=map(sum,zip(*x.values()))
            result.append([scenario,all22,new+old,late,invalid])
    check(total==10800 and len(result)==6,'nominal count')
    print('S17: 10,800 matched nominal next counts. Computed six timing controls.')
    return result
def extra(z):
    base='planning_phase/outputs/formal_v1/'
    traces=z[1].rows(base+'trajectories.csv')
    runs=z[1].rows(base+'budget_runs.csv')
    check(len(traces)==108 and len(runs)==432 and sum(int(r['candidate_count']) for r in traces)==767,'H5')
    check(Counter(r['run_id'] for r in runs)==Counter({r['run_id']:4 for r in traces}),'H5 budget match')
    check(len(z[2].rows('scalability/metrics/all_runs_with_costs_and_stages.csv'))==72,'controlled scale')
    check(sum(n.startswith('full_swaps/cases/') and n.endswith('.json') for n in z[6].mapping)==6,'full swaps')
    timing=[z[8].json('timing/records/compiled_%d.json'%i) for i in range(1,4)]
    check(all(len(t['pair_results'])==18 for t in timing),'18 pairs')
    check(sorted(round(x['elapsed_seconds'],3) for x in timing)==[2.038,2.257,2.310],'serial time')
    cc=z[9].rows('analysis/compact_matched.csv')
    check(len(cc)==6 and [sum(int(r[k]) for r in cc) for k in ['AP_allow','OM_allow','CC_prior','portfolio_prior']]==[66,60,48,48],'six matched cases')
    episodes=z[10].rows('episodes.csv')
    check(len(episodes)==200 and sum(int(r[k] or 0) for r in episodes for k in ['old','next'] if r['old'].isdigit() and r['next'].isdigit())==1451,'full swaps')
    print('H5: 108 runs, 432 checkpoints and 767 candidates. Archive-level checks for 2, 6, 8, 9 and 10 passed.')
def calculate():
    z={i:Archive(i) for i in range(1,11)}
    for a in z.values():a.inventory()
    out={}
    out['S10']=trials(z[1])
    out['VII'],out['S21'],out['S22'],out['S23']=times(z[3])
    out['S11'],out['S12']=dynamic(z[4],z[5])
    out['timing_controls']=timing_control(z[7])
    extra(z)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--show',action='store_true',help='print reconstructed tables as JSON')
    args=p.parse_args()
    verify_release()
    result=calculate()
    saved=json.loads((ROOT/'tables.json').read_text(encoding='utf-8'))
    for name,v in result.items():
        check(v==saved[name]['rows'],'table '+name)
    if args.show:print(json.dumps(result,indent=2))
    print('PASS: all seven tables and the timing controls agree with tables.json.')
if __name__=='__main__':main()
