"""Recreate all new ADC estimates using only the enclosed CSVs. No hardware access."""
from pathlib import Path
import csv, io, sys
import numpy as np
A=Path(__file__).resolve().parent

def table(name,rows,write):
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    for row in rows:w.writerow({k:f'{v:.8f}' if isinstance(v,float) else v for k,v in row.items()})
    data=out.getvalue().encode('ascii')
    p=A/name
    if write and not p.exists():p.write_bytes(data)
    if p.read_bytes()!=data:raise ValueError('Table differs '+name)

def states(x,mid,width):
    value=int(x[0]>=mid)
    out=[]
    for v in x:
        if v>=mid+width:value=1
        elif v<=mid-width:value=0
        out.append(value)
    return np.array(out)
def load_adc(p):
    i,t,b,v,m=np.loadtxt(A/f'adc_{p}.csv',delimiter=',',skiprows=1,dtype='int64').T
    assert len(i)=={1000:6000,1471:4080}[p] and np.array_equal(i,np.arange(len(i)))
    assert np.all(np.diff(t)>0) and np.all((b>0)&(v>0)&(b<4095)&(v<4095))
    y=b*3600*1510
    # Integer cross-check of the firmware marker with the firmware's initial value.
    out=states(np.r_[0,y],4000*4096*510,25*4096*510)[1:]
    assert np.array_equal(out,m)
    return t/1000,y/(4096*510),v*3600/4096,m
def fit(t,x):
    q=np.quantile(x,[.2,.8]).mean()
    assert np.min(x)<q<np.max(x)
    low,high=np.median(x[x<q]),np.median(x[x>=q])
    cut=(low+high)/2
    state=states(x,cut,25)
    i=np.flatnonzero(np.diff(state))+1
    edges=(t[i-1]+t[i])/2
    sign=state[i]
    return cut,state,edges,sign
def estimate(p):
    t,x,v,m=load_adc(p)
    cut,s,e,sign=fit(t,x)
    rising=e[sign==1]
    falling=e[sign==0]
    def period(z):return (z[-1]-z[0])/(len(z)-1)
    def halves(b):return np.diff(e)[sign[:-1]==b]
    def gap(z):return np.median(z[s==1])-np.median(z[s==0])
    rows=[dict(period_us=p,edge=k+1,kind='rise' if b else 'fall',t_ms=a)
          for k,(a,b) in enumerate(zip(e,sign))]
    return dict(period_us=p,n=len(t),span_ms=t[-1]-t[0],dt_min_us=round(np.min(np.diff(t))*1000),
        dt_max_us=round(np.max(np.diff(t))*1000),adc_lsb_bat_mV=3600*1510/(4096*510),
        low_mV=np.median(x[s==0]),high_mV=np.median(x[s==1]),gap_mV=gap(x),mid_mV=cut,
        vdd_at_low_mV=np.median(v[s==0]),vdd_at_high_mV=np.median(v[s==1]),
        vdd_gap_mV=gap(v),vdd_p01_mV=np.quantile(v,.01),vdd_p99_mV=np.quantile(v,.99),
        rises=len(rising),falls=len(falling),cycles=len(rising)-1,mean_ms=period(rising),
        fall_mean_ms=period(falling),mean_hz=1000/period(rising),
        low_time_ms=halves(0).mean(), high_time_ms=halves(1).mean(),
        shortest_half_ms=np.min(np.diff(e)),longest_half_ms=np.max(np.diff(e)),
        fixed_threshold_rises=np.sum(np.diff(m)==1),state_disagreements=np.sum(m!=s)),rows
def main():
    write=sys.argv[1:]==['--write']
    stats,edges=[],[]
    for p in [1000,1471]:
        z,h=estimate(p)
        stats.append(z)
        edges.extend(h)
        print(p,'intervals',z['cycles'],'mean ms %.4f'%z['mean_ms'],'gap mV %.2f'%z['gap_mV'],'VDD difference mV %.2f'%z['vdd_gap_mV'])
    table('estimates.csv',stats,write)
    table('edges.csv',edges,write)
if __name__=='__main__':main()
