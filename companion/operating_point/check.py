"""Reproduce the sensitivity checks using the other evidence directories. No device access."""
import argparse, csv, json, math, subprocess, sys
from pathlib import Path
from statistics import mean, median

here = Path(__file__).resolve().parent

def need(ok, label):
    if not ok:
        raise ValueError(label)

def rows(name):
    with (root/name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def cp(k,n):
    # Equal-tailed Clopper-Pearson endpoints by inversion of the binomial tails.
    def solve(upper):
        lo,hi = 0.0,1.0
        for _ in range(80):
            p = (lo+hi)/2
            tail = sum(math.comb(n,i)*p**i*(1-p)**(n-i)
                       for i in (range(k+1) if upper else range(k,n+1)))
            if (tail > 0.025) == upper:
                lo=p
            else:
                hi=p
        return 100*(lo+hi)/2
    return [solve(False),solve(True)]

def calculate():
    plans={a["method"]:a for a in rows("receiver_activity/admission_radio.csv")
           if (a["cell"],a["policy"],a["copies"])==("1","migrate","0")}
    need([int(plans[j]["next_q"]) for j in ("O","OM","AP")]==[10,12,14],"workload")
    workload={}
    for field in ("next_rx","next_fixed_rx","both_radio","both_fixed_radio"):
        c={j:float(plans[j][field+"_uJ_per_admission"]) for j in ("O","OM","AP")}
        vals=[100*c["AP"]/c[j] for j in ("O","OM")]
        workload[field]={"cost_uJ":c,"completion_ratio_pct_vs_O_OM":vals,
                         "cost_reduction_pct_vs_O_OM":[100-v for v in vals]}
    ring=[int(r["verified"]) for r in rows("ring_radio/episodes.csv") if r["mode"]=="G3"]
    need(len(ring)==30 and sum(ring)==118 and ring.count(4)==28,"ring episodes")
    episodes=[r for r in rows("periodic_check/episodes.csv") if r["fit_s"]=="2"]
    need(len(episodes)==100 and all(int(r["verified"])==2 for r in episodes),"metered successes")
    modes=("O","AP","K","S","P")
    need(len({(r["mode"],r["block"]) for r in episodes})==100,"duplicates")
    for m in modes:
        need(sum(r["mode"]==m for r in episodes)==20,"mode")
    raw={m:mean(float(r["raw_uC"]) for r in episodes if r["mode"]==m) for m in modes}
    phase={m:mean(float(r["adjusted_uC"]) for r in episodes if r["mode"]==m) for m in modes}
    a=[r for r in rows("slots/positions.csv") if r["subscribed"]=="1"]
    fill=[r for r in a if int(r["queued_B"])==5]
    need(len(a)==1000 and len(fill)==380 and all(not r["activity"] for r in fill),"positions")
    excess=lambda items: mean(float(r["excess_uC"]) for r in items)
    def total(m,slots=None):
        subset=[r for r in a if r["mode"]==m and
                (slots is None or (int(r["wave"]),int(r["position"])) in slots)]
        need(len(subset)==20*(10 if slots is None else len(slots)),"position count")
        if slots is not None:
            need(all(not r["activity"] for r in subset),"marked overlap")
        return math.fsum(float(r["excess_uC"]) for r in subset)/20
    proj=mean(5.2*.004*(int(r["queued_B"])+12) for r in a)
    fixed=5.2*1.10
    position={"pooled_uC":excess(a),"five_byte_uC":excess(fill),"packet_uC":proj,
              "fixed_uC":fixed, "ratio_vs_packet":excess(a)/proj,"ratio_vs_fixed":excess(a)/fixed,
              "S_ten_uC":total("S"),"P_ten_uC":total("P")}
    effects={}
    for x,y,slots in [("P","S",[(0,1),(1,3),(1,5)]),("O","AP",[(0,0),(1,2)])]:
        effects[x+"-"+y]={"whole":(raw[x]-raw[y])/2,"phase":(phase[x]-phase[y])/2,
                          "matched_positions":(total(x,slots)-total(y,slots))/2}
    contrasts=effects["P-S"]
    b=rows("copy_replay/blocks.csv")
    successes={j:sum(int(r["all_verified"]) for r in b if r["mode"]==j) for j in ("S","P")}
    vs=successes["S"]
    need(vs==151 and successes["P"]==154,"observed counts")
    def scenario(q,d):
        return {"S_uC_per_episode":q,"extra_uC_per_episode":d,
                "increase_pct":100*d/q,"break_even_receipts":vs*d/q,
                "smallest_integer_gain":math.ceil(vs*d/q),
                "at_most_nine_can_cover":vs*d/q<=160-vs}
    scenarios={"input":scenario(raw["S"],2*contrasts["whole"]),
               "ten_positions_only":scenario(total("S"),total("P")-total("S"))}
    scenarios.update({"assumed_55_"+key:scenario(55.0,2*d) for key,d in contrasts.items()})
    return {"ID1":workload, "ring_all_four_exact_95_pct":cp(ring.count(4),len(ring)),
            "raw_board_uC_per_success":{m:v/2 for m,v in raw.items()},
            "positions":position,"contrasts_uC_per_local_success":effects,
            "break_even":scenarios,"max_extra_pct":100*(160-vs)/vs,
            "illustrative_phase_bound_uC":1.856*53.5/4,
            "format_pct_AP_vs_O":100*(raw["AP"]/raw["O"]-1)}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--inputs",type=Path,default=here.parent)
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args()
    root=args.inputs
    data=calculate()
    text=json.dumps(data,indent=2,sort_keys=True,allow_nan=False)
    if args.json:
        print(text)
    else:
        def compare(a,b):
            if isinstance(a,dict):
                need(a.keys()==b.keys(),"key mismatch")
                for key in a:
                    compare(a[key],b[key])
            elif isinstance(a,list):
                need(len(a)==len(b),"length mismatch")
                for x,y in zip(a,b):
                    compare(x,y)
            else:
                need(math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9),"summary mismatch")
        compare(data,json.loads((here/"results.json").read_bytes()))
        subprocess.run([sys.executable,"-B",str(here/"compute42.py")],check=True)
        print("Operating point checks passed.")
