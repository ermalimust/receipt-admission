"""Recalculate charges, endpoints and block contrasts directly from local CSV summaries.

Only Python, NumPy and the two CSV files are needed. No firmware imports, raw
timestamps or devices are used. Original marker decisions cannot be replayed here.
"""
import csv
import itertools
import json
import math
from pathlib import Path
import random

import numpy as np

HERE=Path(__file__).resolve().parent
MODES="KSP"


def require(ok,msg):
    if not ok: raise ValueError(msg)


def extract(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def recalc(rows,moments):
    order=["".join(p) for p in itertools.permutations(MODES)]*3+["KSP","SPK"]
    random.Random(360020).shuffle(order)
    require(len(rows)==60,"Expected 60 finished positions")
    lookup={}
    for rec in moments:
        key=int(rec["block"]),rec["mode"]
        g=int(rec["range_index"])
        parts=lookup.setdefault(key,{})
        require(0<=g<5 and g not in parts,"Range mismatch")
        parts[g]=rec
    result={}
    for i,r in enumerate(rows):
        m=r["mode"]
        b=i//3+1
        require((int(r["block"]),int(r["position"]),m)==(b,i%3+1,order[b-1][i%3]),"Order mismatch")
        n=int(r["C_verified"])
        require(n==(r["C_old"]=="verified")+(r["C_next"]=="verified") and int(r["C_offered"])==2,"C count")
        require(sum(int(r[z+"_verified"]) for z in "CEFG")==int(r["group_verified"]),"Group count")
        require((b,m) in lookup,"Missing moments")
        parts=lookup.pop((b,m))
        def weighted(tag):
            return math.fsum(float(p[k])*int(p[tag+"_"+col]) for p in parts.values()
                             for k,col in (("offset_uA","w"),("linear_uA","wd"),("quadratic_uA","wd2")))/200000
        def wsum(tag):
            return sum(int(p[tag+"_w"]) for p in parts.values())
        require(wsum("all")==2*(int(r["samples"])-1) and wsum("adj")==0 and
                wsum("flag")==2*int(r["service_flags"])-int(r["endpoint_flags"]), "Window moments")
        q=weighted("all")
        zero=q-weighted("flag")
        checks=dict(raw_uC=q,nominal_uJ_at_5V=5*q,zero_uC=zero,
                    one_A_uC=zero+5*wsum("flag"),neighbor_uC=q+weighted("adj"))
        for name,x in checks.items():
            require(math.isfinite(x) and abs(x-float(r[name]))<=1e-8,"Charge mismatch "+name)
        result[b,m]=(q,n)
    require(not lookup,"Unused ranges")
    return result


def estimates(data):
    # Independent implementation. A multinomial count vector weights each block.
    ix=np.random.Generator(np.random.PCG64(360021)).integers(0,20,size=(20000,20),dtype=np.int64)
    counts=np.zeros((20001,20),dtype=np.int64)
    counts[0]=1
    np.add.at(counts,(np.arange(1,20001)[:,None],ix),1)
    v=np.array([[data[b,m] for m in MODES] for b in range(1,21)])
    num=np.einsum("db,bm->dm",counts,v[:,:,0])
    den=np.einsum("db,bm->dm",counts,v[:,:,1])
    ratios=np.divide(num,den,out=np.full_like(num,np.nan),where=den>0)
    rows=np.column_stack((ratios,ratios[:,1]-ratios[:,0],ratios[:,2]-ratios[:,1]))
    out={}
    for key,x in zip(["K","S","P","S-K","P-S"],rows.T):
        bad=int(np.count_nonzero(~np.isfinite(x[1:])))
        def interval(lo):
            return None if bad else np.quantile(x[1:],[lo,1-lo],method="linear").tolist()
        out[key]=dict(estimate=float(x[0]) if np.isfinite(x[0]) else None,ci95=interval(.025),
                      ci975=interval(.0125),undefined_draws=bad)
    return out


def compare(a,b):
    for k,v in a.items():
        for name,x in v.items():
            y=b[k][name]
            if x is None or y is None:
                require(x is y,"Missing interval changed")
            else:
                require(np.allclose(x,y,atol=1e-8,rtol=0),k+" "+name)


if __name__=="__main__":
    folder=HERE/"results" if (HERE/"results").is_dir() else HERE
    values=estimates(recalc(extract(folder/"rounds.csv"),extract(folder/"ranges.csv")))
    if (folder/"summary.json").is_file():
        compare(values,json.loads((folder/"summary.json").read_bytes())["primary"]["per_verified_uC"])
        print("20 blocks and both contrast intervals match summary.json")
    for mode,v in values.items():
        print(mode,v)



