"""Exploratory accounting from exported summaries. No device access."""
from pathlib import Path
import numpy as np
import csv,json,sys
H=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def need(v):
    if not v: raise ValueError('Inconsistent inputs')
def mean(rows,k):return float(np.mean([float(t[k]) for t in rows]))
def interval(x):
    x=np.asarray(x)
    ix=np.random.default_rng(380023).integers(len(x),size=(20000,len(x)))
    return [float(x.mean()), *np.quantile(x[ix].mean(axis=1),[.025,.975]).tolist()]
def analyse(inputs):
    rows=read(H/'intervals.csv')
    need(len(rows)==100)
    slots=read(H.parent/'slots/positions.csv')
    need(len(slots)==1400)
    episode=read(inputs/'receiver_activity/episode_costs.csv')
    need(len(episode)==199)
    bymode={}
    for r in rows:
        bymode.setdefault(r["mode"],[]).append(r)
        need(int(r["verified"])==2 and int(r["eligible"])==
             int(int(r["cleanup_lead_ticks"])>=40960 and int(r["ready_lead_samples"])>=120000))
        for key in (['','marker_'] if int(r['eligible']) else ['']):
            for form in ['_uC']:
                need(abs(sum(float(r[key+x+form]) for x in ['head','events','tail'])-float(r[key+'whole'+form]))<1e-6)
    def delta(sel,name,adj=False):
        k=name+('_adj_uC' if adj else '_uC')
        return interval([(float(t[k])-float(t['marker_'+k]))/2 for t in sel])
    def eligible(rs):return [r for r in rs if int(r['eligible'])]
    out={}
    for m in ['O','AP','K','S','P']:
        rs=bymode[m]; sel=eligible(rs)
        need(sorted(int(r['block']) for r in rs)==list(range(1,21)))
        d=dict(n=len(sel),board_mean_mA=100*mean(rs,'whole_uC')/mean(rs,'interval_steps'),
               board_uC_per_success=mean(rs,'whole_uC')/2,service_sub_mA=100*mean(sel,'whole_uC')/mean(sel,'interval_steps'),
               marker_mA=100*mean(sel,'marker_whole_uC')/mean(sel,'interval_steps'),
               events_mA=mean(sel,'events_uC')/800,marker_events_mA=mean(sel,'marker_events_uC')/800,
               service_uC=mean(sel,'whole_uC'),marker_uC=mean(sel,'marker_whole_uC'),
               marker_flags=sum(int(t['marker_flags']) for t in sel),
               verification_gross_uC=(mean(rs,'verify_old_uC')+mean(rs,'verify_next_uC'))/2)
        for name in ('whole','head','events','tail','late'):
            d[name+'_diff_uC_per_success']=delta(sel,name)
            d[name+'_diff_adj_uC_per_success']=delta(sel,name,True)
        d["negative_differences"]=sum(float(t['whole_uC'])<float(t['marker_whole_uC']) for t in sel)
        if m!='K':
            d['ack_call_gross_uC']=mean(rs,'ack_api_uC')
            d['change_calls_gross_uC']=mean(rs,'install_api_uC')+mean(rs,'restore_api_uC')
        out[m]=d
    for mode in (['O','AP'],['K','S','P']):
        ss=eligible([r for r in rows if r['mode'] in mode])
        n=len(ss)
        out["".join(mode)]=dict(n=n,
          marker_mA=100*mean(ss,'marker_whole_uC')/mean(ss,'interval_steps'),
          service_mA=100*mean(ss,'whole_uC')/mean(ss,'interval_steps'),
          whole_diff=delta(ss,'whole')[0],events_diff=delta(ss,'events')[0])
    da={}
    for threshold in ['55','65','75']:
        def duration(m):
            affected=[t for t in slots if t['mode']==m and
                (t['wave'],t['position']) in [('0','0'),('1','2')]]
            need(len(affected)==40 and not any(t['activity'] for t in affected))
            return 2*mean(affected,'above_'+threshold+'_us')/1000
        da[threshold]=duration('O')-duration('AP')
    out['changed_position_ms']=da
    for m in ['O','AP']:
        records=[r for r in episode if r['mode']==m]
        n=len(records);v=sum(int(t['verified']) for t in records)
        need((n,v)=={'O':(100,727),'AP':(99,724)}[m])
        d=out[m]
        for cost in ('packet','fixed'):
            e=mean(records,cost)*n/v
            d[cost+'_uJ']=e
            d[cost+'_board_energy_multiple']=5*d['board_uC_per_success']/e
            d[cost+'_board_charge_multiple']=d['board_uC_per_success']/(e/3)
        # Anchored differential scenario. Do not convert the total duration of
        # a current excursion into radio residence time or add it to CPU time.
        for h,diff in da.items():
            dt=(diff-0.272 if m=='O' else 0.)
            d['anchored_'+h+'_uJ']=sum(float(t['packet'])+4*3*5.2*dt for t in records)/v
    need(out['OAP']['n']==26 and out['KSP']['n']==43)
    return out
def main():
    base=next((Path(v) for v in sys.argv[1:] if not v.startswith('--')),H.parent)
    doc=analyse(base)
    s=json.dumps(doc,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    file=H/'account.json'
    if '--save' in sys.argv:file.write_text(s,encoding='utf8')
    if '--check' in sys.argv:
        def check(x,y):
            if isinstance(x,dict):
                need(x.keys()==y.keys())
                for k in x:check(x[k],y[k])
            else:need(np.allclose(x,y,rtol=0,atol=1e-7))
        check(doc,json.loads(file.read_text(encoding='utf8')))
        print("Window and model accounting verified.")
    for m in ['O','AP','K','S','P']:
        d=doc[m]
        print(m,d['n'],*[np.round(d[k],3) for k in ('board_mean_mA','marker_mA','whole_diff_uC_per_success','events_diff_uC_per_success','tail_diff_uC_per_success','negative_differences')])
    print("Changed slots, O minus AP in ms",doc["changed_position_ms"])
if __name__=='__main__':main()
