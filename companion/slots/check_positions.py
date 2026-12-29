"""Reproduce comparisons from position summaries. No hardware or raw files required."""
import argparse
import collections
import csv
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
MODES=("O","AP","K","S","P")
SUB0=[0,1,2,3,6]
SUB1=[2,3,4,5,6]
SIZES={"O":([98,5,249,29,26],[234,5,64,5,5]),
       "AP":([64,5,249,29,26],[200,5,64,5,5]),
       "K":([64,5,200,5,5],[64,5,200,5,5]),
       "S":([64,5,249,29,26],[200,5,64,5,5]),
       "P":([64,64,249,29,26],[200,200,64,64,5])}

def by_episode(rows):
    totals=[]
    for mode in ('O','AP','K','S','P'):
        for block in range(1,21):
            items=[r for r in rows if r["mode"]==mode and int(r["block"])==block and int(r["subscribed"])]
            assert len(items)==10
            total={"block":block,"mode":mode}
            for key in ("above_55_us","above_65_us","above_75_us","window_uC","flank_mA","excess_uC",
                        "neighbor_above_65_us","neighbor_excess_uC","flags","flank_flags"):
                a=sum(float(r[key]) for r in items)
                total[key]=round(a/10,8) if key=="flank_mA" else (round(a,8) if key.endswith("_uC") else int(a))
            totals.append(total)
    return totals

def write_csv(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def summaries(pos):
    records={(int(r["block"]),r["mode"],int(r["wave"]),int(r["position"])):r for r in pos}
    assert len(records)==len(pos)==1400
    for i in range(1,21):
        for m in MODES:
            for w in (0,1):
                mask=SUB0 if not w or m=="K" else SUB1
                for s in range(7):
                    r=records[i,m,w,s]
                    assert int(r["grid_ms"])==100+50*s+400*w and int(r["subscribed"])==int(s in mask)
                    if s in mask:
                        assert int(r["queued_B"])==SIZES[m][w][mask.index(s)]
                    for width,prefix in ((2,"2ms_"),(3,""),(4,"4ms_"),(3,"neighbor_")):
                        net=float(r[prefix+"window_uC"])-width*float(r[prefix+"flank_mA"])
                        assert abs(net-float(r[prefix+"excess_uC"]))<1e-8
                        vals=[int(r[prefix+"above_"+str(k)+"_us"]) for k in [55,65,75]]
                        assert 0<=vals[2]<=vals[1]<=vals[0]<=width*1000
    def agg(rows,keys):
        return {k:round(float(np.mean([float(r[k]) for r in rows])),8) for k in keys}
    episodes=by_episode(pos)
    mode_summary={m:agg([r for r in episodes if r["mode"]==m],list(episodes[0])[2:]) for m in MODES}
    coverage={}
    for sub in [1,0]:
        r=[d for d in pos if int(d["subscribed"])==sub]
        starts=[int(d["first_run_us"]) for d in r if d["first_run_us"]!=""]
        fields=agg(r,("window_uC","excess_uC","flank_mA","above_65_us"))
        coverage[("subscribed" if sub else "unsubscribed")]=dict(n=len(r),runs=len(starts),
                 late_runs=sum(int(d["late_run"]) for d in r),flagged_samples=sum(int(d["flags"]) for d in r),
                 means=fields)
    first=[int(d["first_run_us"]) for d in pos if int(d["wave"])==int(d["position"])==0]
    coverage["old0_run_us"]=[min(first),max(first)]
    def ci(x):
        draw=np.random.Generator(np.random.PCG64(380021)).integers(len(x),size=(20000,len(x)))
        return [round(float(v),7) for v in np.r_[x.mean(),np.quantile(x[draw].mean(1),[.025,.975],method="linear")]]
    def comparison(aa,bb,slots):
        assert not any(records[i,m,w,s]["activity"] for i in range(1,21) for m in (aa,bb) for w,s in slots)
        def metric(key,subset=slots,blocks=range(1,21)):
            def arr(m):
                return np.array([sum(float(records[i,m,w,s][key]) for w,s in subset) for i in blocks])
            x=arr(aa)
            y=arr(bb)
            return dict(n=len(x),means=[round(float(x.mean()),6),round(float(y.mean()),6)],
                        delta_ci95=ci(x-y),positive=int((x>y).sum()))
        main={k:metric(k) for k in ["queued_B","above_55_us","above_65_us","above_75_us","neighbor_above_65_us",
              "2ms_above_65_us","4ms_above_65_us","window_uC","excess_uC","2ms_excess_uC","4ms_excess_uC",
              "neighbor_excess_uC"]}
        details={str(w)+"/"+str(s):{key:metric(key,[(w,s)]) for key in ("above_65_us","excess_uC")} for w,s in slots}
        main["packet_model_delta_us"]=4*main["queued_B"]["delta_ci95"][0]
        main["positions"]=details
        clean=[i for i in range(1,21) if not any(int(records[i,m,w,s][f]) for f in ("flags","flank_flags")
               for m in (aa,bb) for w,s in slots)]
        main["no_flags_local"]={k:metric(k,blocks=clean) for k in ("above_65_us","excess_uC")}
        return main
    return episodes,dict(coverage=coverage,modes=mode_summary,
                         O_minus_AP=comparison("O","AP",[(0,0),(1,2)]),
                         P_minus_S=comparison("P","S",[(0,1),(1,3),(1,5)]))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build",type=Path,help="Rebuild all scores using positions.csv in this directory.")
    args=parser.parse_args()
    if not __debug__:
        raise ValueError("Run without -O")
    root=args.build if args.build else HERE
    def table(name):
        with (root/name).open("r",encoding="utf8",newline="") as f:
            return list(csv.DictReader(f))
    eps,report=summaries(table("positions.csv"))
    if args.build:
        write_csv(root/"episodes.csv",eps)
        (root/"summary.json").write_text(json.dumps(report,indent=2,ensure_ascii=True)+"\n",encoding="utf8",newline="\n")
    published=table("episodes.csv")
    assert len(published)==len(eps)==100
    for a,b in zip(eps,published):
        assert all(str(v)==b[k] for k,v in a.items())
    assert report==json.loads((root/"summary.json").read_bytes())
    print("Mean across 1000 subscribed positions",report["coverage"]["subscribed"])
    print("Mean across 400 unsubscribed positions",report["coverage"]["unsubscribed"])
    for group in ("O_minus_AP","P_minus_S"):
        for key in ("above_65_us","excess_uC"):
            print(group,key,report[group][key])
    print("All 100 episodes and 1,400 position summaries checked.")
