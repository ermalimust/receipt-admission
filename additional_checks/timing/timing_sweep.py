"""Paired calendar sensitivity on the eight archived AP schedules (stdlib, Python 3.10+).

Run: python -B timing_sweep.py --repo PATH_TO_RECEIPT_ADMISSION
Receipts are scored from validated fragment requirements and CPU intervals.
No board, network connection, fresh proof generation or authentication is needed.
"""
from __future__ import annotations
import argparse
import csv
import functools
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
from statistics import fmean, stdev
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PINS = {
    1: "e009f061712371a0f47ef14ae7e184b2bf24271fc34dec1d72bd293601319a1f",
    5: "cbb41258b52d407ca4217d930277f57cb47090cf45336294a88addc79ceefaff",
    6: "bc4631971afa05806bc02206ffe45738bd6c0a87ac0470c631843750902e47b5",
}
CELLS = (1, 37, 39, 41)
SEEDS = range(202611140000, 202611140300)
STEPS = range(50_000, 29_999, -1_250)   # microseconds
SLOTS = ((0, 1, 2, 3, 6), (2, 3, 4, 5, 6))
POLICIES = ("migrate", "keep")          # archived names

def check(ok, detail):
    if not ok:
        raise ValueError(detail)

def archive(repo, part):
    name = repo / "archives" / "01" / f"evidence-01-0{part}.zip"
    check(hashlib.sha256(name.read_bytes()).hexdigest() == PINS[part], name)
    return ZipFile(name)

def inputs(repo):
    plans, originals = {}, {}
    with archive(repo, 1) as z:
        for path in z.namelist():
            if not re.search(r"/network_cell\d+_(keep|migrate)\.json$", path):
                continue
            raw = json.loads(z.read(path))
            f, p = raw["fixture"], raw["primary"]
            sizes = [len(bytes.fromhex(x["adv_data_hex"])) for x in f["pdus"]]
            check([(x["epoch"], x["subevent"]) for x in f["pdus"]] ==
                  [(e, i) for e in (0, 1) for i in range(7)], "schedule")
            check(max(sizes) == 249 and sizes[2:4] == [249, 34], "context")
            masks = [sum((size > 0) << i for i, size in enumerate(sizes[j:j+6]))
                     for j in (0, 7)]
            check(masks[0] == 29 and masks[1] in (29, 63), masks)
            # Each set bit is a required fragment once its frame is needed.
            plans[raw["cell"], raw["policy"]] = (
                f["initial"], p["requested"], set(f["selected"]), p["changed"], masks)
    check(len(plans) == 8, "expected eight schedules")
    with archive(repo, 6) as z:
        name, = (k for k in z.namelist() if k.endswith("/formal_v1/seed_metrics.csv")
                 and "/network_stress/" in k)
        for r in csv.DictReader(io.StringIO(z.read(name).decode("utf-8"))):
            if (r["timing_profile"] == "combined" and r["repetition"] == "original"
                    and r["loss_model"] == "iid" and float(r["p"]) in (0, .15)):
                key = int(r["cell"]), r["policy"], int(r["seed"]), float(r["p"])
                originals[key] = tuple(int(r[n]) for n in (
                    "old_completed", "new_completed", "all_promises_success",
                    "installed_at_activation", "notice_received", "deadline_violations",
                    "invalid_or_incomplete", "ack_confirmed"))
    check(len(originals) == 4800, len(originals))
    return plans, originals

def validate_endpoints(repo, plans):
    """Test the timing surrogate against each original, promised endpoint."""
    n = 0
    with archive(repo, 5) as z:
        name, = (k for k in z.namelist() if k.endswith("/formal_v1/endpoint_replays.jsonl.gz")
                 and "/network_stress/" in k)
        with z.open(name) as src, gzip.GzipFile(fileobj=src) as f:
            for line in f:
                if not re.search(br'"repetition":"original".*?"loss_model":"iid","p":(?:0\.0|0\.15),"timing_profile":"combined"', line[:200]):
                    continue
                row = json.loads(line)
                plan = plans[row["cell"], row["policy"]]
                for rec in row["endpoints"]:
                    if not rec["promised"]:
                        continue
                    e = rec["epoch"]
                    label = plan[e][rec["device"]]
                    frame_pair = [label, label + 1]
                    valid = rec["complete_frame_ordinals"] == frame_pair
                    check((valid, (3 + 2*e) * valid) == (rec["valid"], rec["hash_calls"]), rec)
                    n += 1
    check(n == 96600, n)

@functools.lru_cache(maxsize=600_000)
def draw(seed, *coords):
    payload = json.dumps([seed, *coords], separators=(",", ":")).encode()
    return (int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") >> 11) / 2**53

@functools.lru_cache(maxsize=12_000)
def delays(seed, d):
    def u(name):
        return draw(seed, "timing", d, name)
    return (round((2*u("phase")-1)*150), 1 + (2*u("ppm")-1)*100 / 1_000_000,
            round(u("opening")*100), round(u("queue")*3000),
            3500 + round(u("ack")*3000), 45000 + round(u("install")*50000),
            tuple(round(u(f"verify_{e}")*80000) for e in (0, 1)))

def finish(ready, duration, busy):
    for left, right in sorted(busy):
        if ready+duration <= left:
            break
        ready = max(ready, right)
    return ready + duration

def replay(plan, seed, p, delta, width, guard, ack_offset=5000):
    """Both activations and canonical deadlines stay fixed. Installation overlaps CPU."""
    initial, requested, selected, movers, required = plan
    ctrl = 6*delta
    check(ack_offset + 7*1250 + 584 + 200 < 25_000, "reply window")
    completed = [0, 0]
    installed = notices = late = missing = acks = 0
    for d in selected | set(range(8)) | set(movers):
        phase, scale, opening, queue, ack_time, delay, extra = delays(seed, d)
        def local(t):
            return round(phase + t / scale)
        windows, data_end, received = [], [0, 0], [0, 0]
        install = None
        for e in (0, 1):
            for i in range(7):
                t = e*400_000 + i*delta
                left = local(t) - guard + opening
                active = (e and install is not None and left >= install)
                if i not in SLOTS[requested[d] if active else initial[d]]:
                    continue
                right = local(t + (25_000 if i == 6 else width)) + guard
                windows.append((left, right))
                if i < 6:
                    data_end[e] = right
                # Even at 5 ms the longest packet ends by 2 ms + 8*(249+11) us.
                launch = t + round(draw(seed, "downlink_launch", e, i)*2000)
                if launch < left or draw(seed, "packet_erasure", d, 8*e+i, "down") < p:
                    continue
                received[e] |= 1 << i
            if not e and d in movers and received[0] & 12 == 12:
                notices += 1
                install = local(ctrl + 25_000) + queue + delay
                installed += (install <= 400_000)
                if received[0] & 64:
                    # Slot 6 is always monitored. ACK prep is inside the blocked control window.
                    ready = launch + 8*(11+26) + queue + ack_time
                    start = local(ctrl) + ack_offset + 1250*movers.index(d)
                    acks += (ready + 150 <= start and
                             draw(seed, "packet_erasure", d, 6, "ack") >= p)
        for e in (0, 1):
            if (not e and d >= 8) or (e and d not in selected):
                continue
            label = requested[d] if e else initial[d]
            need = required[e] & (15 if label == 0 else 60)
            valid = (received[e] & need == need)
            work = 25_000 + (3000 + 2000*e)*valid + extra[e]
            end = finish(data_end[e] + queue, work, windows)
            windows.append((end-work, end))
            cutoff = 800_000 if e else (300_000 if label == 0 else 400_000)
            timely = valid and end <= min(cutoff, local(cutoff))
            completed[e] += timely
            missing += not valid
            late += valid and not timely
    return (*completed, int(completed == [8, len(selected)]), installed,
            notices, late, missing, acks)

def summary(policy, p, delta, width, guard, offset, plans, originals):
    sums, by_cell = [], {}
    admitted = sum(len(plans[c,policy][2]) for c in CELLS)
    changes = sum(len(plans[c,policy][3]) for c in CELLS)
    for cell in CELLS:
        scores = []
        for seed in SEEDS:
            metrics = replay(plans[cell,policy], seed, p, delta, width, guard, offset)
            if (delta, width, guard, offset) == (50000, 50000, 100, 5000):
                check(metrics == originals[cell,policy,seed,p], (cell,policy,seed,p))
            scores.append(metrics)
        by_cell[cell] = scores
        sums.extend(scores)
    old, new, joint, installed, notices, late, missing, acks = map(sum, zip(*sums))
    next_n = admitted * len(SEEDS)
    check(old + new + late + missing == 8*len(sums) + next_n, "accounting")
    joint_by_cell = [sum(row[2] for row in scores) for scores in by_cell.values()]
    # Average Bonferroni-adjusted Wilson bounds as in S17 (shared seeds across plans).
    z = 2.497705474412374
    n = len(SEEDS)
    def wilson(k, sign):
        r = k/n
        return (r + z*z/(2*n) + sign*z*(r*(1-r)/n + z*z/(4*n*n))**.5)/(1+z*z/n)
    per_seed = [fmean(rows[i][1] for rows in by_cell.values()) for i in range(n)]
    se = stdev(per_seed) / n**.5
    return dict(policy="change" if policy=="migrate" else "retain", iid=p,
                spacing_ms=delta/1000, margin_ms=(375000-6*delta)/1000,
                data_ms=width/1000, guard_us=guard, first_ack_ms=offset/1000,
                episodes=len(sums), new_admitted_mean=admitted/4, old_due=8*len(sums),
                next_due=next_n, old_ontime=old, next_ontime=new, valid_late=late,
                invalid_incomplete=missing, joint=joint, **dict(zip(("joint_1","joint_37",
                "joint_39","joint_41"), joint_by_cell)),
                changes=changes*n, notices=notices, installed_at_activation=installed,
                ack_confirmed=acks, next_mean=round(fmean(per_seed),6),
                next_mean_se=round(se,6),
                joint_pct=round(100*joint/(4*n),6),
                joint_lo_pct=round(100*fmean(wilson(k,-1) for k in joint_by_cell),6),
                joint_hi_pct=round(100*fmean(wilson(k,1) for k in joint_by_cell),6))


def calendar_check():
    """Timing arithmetic under the declared synthetic carrier and clock bounds."""
    max_packet = 8*(249 + 11)
    max_delay = 2000
    ack_airtime = 8*(46+16+11)
    ctrl_error = 181  # us through 300 ms incl. rate drift, phase and rounding
    for delta in STEPS:
        check(delta % 1250 == 0 and 7500 <= delta <= 318750, "spacing unit")
        check(7*delta <= 400000, "event overlap")
        check(6*delta+25000+ctrl_error+350 < 400000-191-350, "control overlap")
        for offset in (5000, 12500):
            check(offset % 1250 == 0 and offset + 8*1250 <= delta, "slot geometry")
            check(max_delay + max_packet + 150 < offset, "airtime")
            check(1250-2*ctrl_error-ack_airtime > 150, "reply separation")
            last = offset + 7*1250 + ack_airtime + ctrl_error
            check(last + max_delay < 25000, "eighth reply")
    check(2000 + 8*(26+11) + 3000 + 6500 + 150 < 12500-ctrl_error, "late reply offset")
    check(3000+95000 + 184 + 191 + 350 < 99000, "installation screen")
    check(231 + 100 <= 350, "opening guard")
    check(max_delay + max_packet < 5000 - 231, "data reservation")

def sweep(repo):
    calendar_check()
    plans, originals = inputs(repo)
    validate_endpoints(repo, plans)
    print("Matched 96,600 promised endpoint requirements and work counts.", flush=True)
    rows = []
    @functools.lru_cache(None)
    def score(policy, p, delta, width, guard, offset):
        return summary(policy, p, delta, width, guard, offset, plans, originals)
    def add(case, policy, p, delta, width, guard, offset=5000):
        row = score(policy,p,delta,width,guard,offset)
        rows.append(dict(case=case, **row))
        return row
    for policy in POLICIES:
        for p in (0,.15):
            add("archived",policy,p,50000,50000,100)
    print("Matched eight metrics per episode on 4,800 original replays.", flush=True)
    for d in STEPS:
        whole = add("spacing", "migrate", 0, d, d, 100)
        wide = add("guard", "migrate", 0, d, d, 350)
        early = add("release", "migrate", 0, d, 5000, 350)
        # Before admitting any old receipts, choose one calendar for both waves.
        # The installation-only screen uses the precomputed retain plan below 99 ms.
        policy = "migrate" if 375000 - 6*d >= 99000 else "keep"
        gate = add("screen", policy, 0, d, 5000, 350)
        print("spacing, margin, joint by calendar, screened admissions, screened joint",
              d/1000, early["margin_ms"], whole["joint"], wide["joint"], early["joint"],
              gate["new_admitted_mean"], gate["joint"], flush=True)
    add("release_original_guard", "migrate", 0, 40000, 5000, 100)
    for p in (0, .15):
        old = add("loss_control","migrate",p,40000,5000,350)
        new = add("delayed_ack","migrate",p,40000,5000,350,12500)
        check(all(old[k] == new[k] for k in old if k not in ("first_ack_ms","ack_confirmed")),
              "response offset changed service")
        print("iid, timely new, joint, ACKs before and after offset",
              p, old["next_ontime"], old["joint"], old["ack_confirmed"],
              new["ack_confirmed"], flush=True)
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Public release root")
    parser.add_argument("--write", action="store_true", help="Regenerate the attached CSV")
    opt = parser.parse_args()
    rows = sweep(opt.repo)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path = HERE / "timing_sweep.csv"
    if opt.write:
        path.write_bytes(output.getvalue().encode())
    else:
        check(output.getvalue() == path.read_text(encoding="utf8"), "timing_sweep.csv")
    print(f"Verified {len(rows)} rows of paired calendar summaries.")

if __name__ == "__main__":
    main()
