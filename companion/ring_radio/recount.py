"""Recount formal episodes and local outcomes with Python 3.10+."""
import csv
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
MODES = ("G2", "G3")
BOARDS = "CEFG"
LEAVES = (10, 11, 30, 31)


def check(test, label):
    if not test:
        raise ValueError(label)


def table(name):
    with (HERE / (name + ".csv")).open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def read(name):
    return json.loads((HERE / name).read_bytes())


def wilson(count, total):
    z = 1.95996398454
    c = (count + z*z/2) / (total + z*z)
    d = z * math.sqrt(count*(total-count)/total + z*z/4) / (total + z*z)
    return [round(100*x, 4) for x in (max(0, c-d), min(1, c+d))]


def slots(mode, leaf):
    if leaf in (30, 31):
        return [0, 4]
    return [2, 4] if mode == "G3" and leaf == 11 else [0, 2]


def recount():
    episodes, pairs, owners = map(table, ("episodes", "pairs", "receivers"))
    check((len(episodes), len(pairs), len(owners)) == (60, 30, 240), "table lengths")
    check(len({e["id"] for e in episodes}) == 60, "repeated trial")
    check(Counter(p["first"] for p in pairs) == {"G2": 15, "G3": 15}, "order")
    check(Counter(p["rotation"] for p in pairs) == dict(zip("0123", (8,8,7,7))), "rotation")
    for i,p in enumerate(pairs):
        block = episodes[2*i:2*i+2]
        check(int(p["pair"]) == i+1 and block[0]["mode"] == p["first"] and
              set(e["mode"] for e in block) == set(MODES), "pair assignment")
        check(int(p["difference"]) == int(p["G3"])-int(p["G2"]), "difference")
        for j,e in enumerate(block):
            tid = e["id"]
            check(int(e["index"]) == 2*i+j+1 and e["pair"] == p["pair"] and
                  e["rotation"] == p["rotation"] and e["retry"] == "0", tid+" index")
            rows = [r for r in owners if r["id"] == tid]
            check(sorted(r["board"] for r in rows) == list(BOARDS), tid+" boards")
            check(sum(int(r["verified"]) for r in rows) == int(e["verified"]) ==
                  int(p[e["mode"]]), tid+" total")
            for r in rows:
                label = tid+" "+r["board"]
                check(all(r[k] == e[k] for k in ("index","pair","rotation","mode","retry")),
                      label+" metadata")
                leaf = LEAVES[(BOARDS.index(r["board"])+int(e["rotation"])) % 4]
                required = slots(e["mode"],leaf)
                check(int(r["leaf"]) == leaf and json.loads(r["slots"]) == required and
                      r["cohort"] == "".join(str(s//2) for s in required) and
                      int(r["mask"]) == 64+sum(3 << s for s in required), label+" mask")
                have = json.loads(r["received"])
                check(sorted(have + json.loads(r["missing"])) == required, label+" records")
                check(r["verified"] in ("0","1") and int(r["attempted"]) == int(len(have)==2),
                      label+" attempt")
                if r["verified"] == "1":
                    check(len(have) == 2 and r["verify_code"] == "0" and
                          r["context_bytes"] == "135" and r["anchor_ok"] == "True",
                          label+" verification")
    return episodes, pairs, owners


def overview(episodes, owners, mode):
    trials = [e for e in episodes if e["mode"] == mode]
    rows = [r for r in owners if r["mode"] == mode]
    done = [r for r in rows if r["verified"] == "1"]
    full = sum(e["verified"] == "4" for e in trials)
    represented = sum(len({r["cohort"] for r in done if r["id"] == e["id"]}) == int(mode[1])
                      for e in trials)
    return dict(local_verified=[len(done),len(rows)], all_four=[full,len(trials)],
                all_four_Wilson95_pct=wilson(full, len(trials)),
                all_cohorts_represented=[represented,len(trials)],
                leaf11_split_verified=sum(r["leaf"] == "11" and
                                          json.loads(r["context_progress"]) == [26,135] for r in done),
                median_verify_us=median(float(r["verify_us"]) for r in done),
                missing_data_records=sum(len(json.loads(r["missing"])) for r in rows))


if __name__ == "__main__":
    episodes, pairs, owners = recount()
    print(json.dumps({m:overview(episodes,owners,m) for m in MODES}, indent=2))
    for u in owners:
        if u["verified"] == "0":
            print("Incomplete episode",u["index"],u["mode"],"board",u["board"],
                  "leaf",u["leaf"],"missing subevent",u["missing"],"context bytes",u["context_bytes"])
