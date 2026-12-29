"""Offline extraction of exploratory position measurements from the local instrument records.

Run python -B extract_positions.py PAPER_DIRECTORY OUTPUT_FOLDER. Requires the
original experiment directories, not distributed. Never imports live modules.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from check_positions import write_csv

DURATION=(200,300,400)
THRESHOLDS=(5.5,6.5,7.5)

def read(path):
    return json.loads(path.read_bytes())

def extract_trace(root,row):
    folder=root/"private"/"traces"/row["trial"]
    meta=read(folder/"capture.json")
    review=read(folder/"review.json")
    q=review["charge"]
    r=review["receipt"]
    fields=meta["fields"]
    t0=q["start"]
    buf=(folder/"raw.bin").read_bytes()
    assert hashlib.sha256(buf).hexdigest()==meta["raw_sha256"]
    assert r["mode"]==review["mode"]==row["mode"]==meta["mode"]
    assert r["confirmed"] and r["crc_ok"] and r["verified"]==2
    assert t0==r["start"] and q["end"]==r["last_service"]
    assert meta["nominal_rate_hz"]==100000 and meta["setpoint_mv"]==5000
    words=np.frombuffer(buf,dtype="<u4")[t0:q["end"]+1]
    g=(words>>14)&7
    d=(words&16383).astype(float)
    assert np.all((g<5)&(d>0)&(d<16383))
    current=np.zeros(len(g))
    for j in range(5):
        R,G,L,O,S,X,U=(float(fields[key+str(j)]) for key in ("R","GS","GI","O","S","I","UG"))
        z=(4*d[g==j]-O)*1.8/(163840*R)
        current[g==j]=(G*z*z+L*z+5*S+X)*U*1e3
    assert abs(np.trapezoid(current,dx=0.01)-float(row["raw_uC"]))<1e-7
    ix=np.flatnonzero(np.diff(g))+1
    ix=ix[ix<len(g)-1]
    neighbor=current.copy()
    neighbor[ix]=.5*(current[ix-1]+current[ix+1])
    assert abs(np.trapezoid(neighbor,dx=0.01)-float(row["neighbor_uC"]))<1e-7
    flags=np.asarray(q["absolute_indexes"],dtype=int)-t0
    assert len(flags)==int(row.get("n_flag",row.get("service_flags")))
    events={k:(np.array(v)//10-t0).astype(int) for k,v in r["activity_us"].items()}
    return current,neighbor,flags,events

def measure(trace,pt,begin,end):
    return float(np.trapezoid(trace[pt+begin:pt+end+1],dx=0.01))

def interval(x,point,width):
    lo=50-width//2
    hi=lo+width
    window=x[point+lo:point+hi]
    # Two contiguous, equal-duration windows directly flank the analysis interval.
    area=measure(x,point,lo,hi)
    ref=(measure(x,point,lo-width,lo)+measure(x,point,hi,hi+width))/2.
    out=dict(window_uC=area,flank_mA=ref*100/width,excess_uC=area-ref)
    for th in THRESHOLDS:
        out["above_"+str(int(th*10))+"_us"]=int((window>th).sum())*10
    return out

def process(root):
    rows=list(csv.DictReader((root/"analysis/results/rounds.csv").read_text(encoding="utf-8-sig").splitlines()))
    slots=[]
    maps={}
    for row in rows:
        mode=row["mode"]
        block=int(row.get("pair",row.get("block")))
        current,neighbor,flags,pulses=extract_trace(root,row)
        log=root/"private"/"usb"/row["trial"]/"D.raw"
        events=[json.loads(x) for x in log.read_bytes().splitlines() if x.startswith(b"{")]
        tx=[e for e in events if e.get("event")=="TX_QUEUED"]
        queued={(e["a"],e["b"]):len(bytes.fromhex(e["wire_hex"])) for e in tx}
        assert len(queued)==len(tx)==14
        if mode not in maps:
            maps[mode]=queued
        assert maps[mode]==queued
        for w in [0,1]:
            for s in range(7):
                selected=s in ([0,1,2,3,6] if w==0 or mode=="K" else [2,3,4,5,6])
                t0=10000+w*40000+s*5000
                pulses_here=",".join(k for k,(a,b) in pulses.items() if a<t0+250 and b>t0-150)
                n=queued[w,s]
                rec=dict(block=block,mode=mode,wave=w,position=s,grid_ms=t0//100,subscribed=int(selected),queued_B=n,activity=pulses_here)
                if (mode in ("O","AP") and (w,s) in [(0,0),(1,2)]) or (mode in ("P","S") and (w,s) in [(0,1),(1,3),(1,5)]):
                    assert all(a>=t0+650 or b<=t0-550 for a,b in pulses.values())
                # Test each nominal center independently, with no peak registration.
                r=np.convolve((current[t0-25:t0+30]>6.5).astype(int),np.ones(6,dtype=int),mode="valid")>=6
                j=np.flatnonzero(r)
                rec["first_run_us"]=int(j[0]-25)*10 if len(j) else ""
                r2=np.convolve((current[t0+190:t0+220]>6.5).astype(int),np.ones(6,dtype=int),mode="valid")>=6
                rec["late_run"]=int(r2.any())
                rec["flags"]=int(sum((flags>=t0-100)&(flags<t0+200)))
                rec["flank_flags"]=int(sum((flags>=t0-400)&(flags<t0+500)))-rec["flags"]
                for width in DURATION:
                    for key,v in interval(current,t0,width).items():
                        rec[(str(width//100)+"ms_" if width!=300 else "")+key]=v
                for key,v in interval(neighbor,t0,300).items():
                    rec["neighbor_"+key]=v
                slots.append(rec)
    return slots

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper_directory",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    assert __debug__, "Run without -O"
    records=[]
    for prefix in ("34_*","36_*"):
        root,=args.paper_directory.glob(prefix)
        records.extend(process(root))
    assert len(records)==1400
    args.output.mkdir(parents=True,exist_ok=True)
    write_csv(args.output/"positions.csv",records)
    print("Rebuilt 1,400 board-current windows from 100 original captures.")
