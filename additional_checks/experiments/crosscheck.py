"""Independent service cross-check against the archived Python solver."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
from pathlib import Path
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DIGEST = "eebdefcf8b0489b7cf713205d1ed504c6281f3f74489eb918543dfb882492013"


def verify(cp):
    cases = defaultdict(dict)
    with (HERE / "service.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            i = int(r["draw"])
            if i <= 12:
                key = i, int(r["M"]), r["layout"]
                setting = int(r["A"]), int(r["B"]), r["policy"]
                assert setting not in cases[key]
                cases[key][setting] = r
    with (HERE / "orders.csv").open(encoding="utf8", newline="") as f:
        orders = {int(r[0]): list(map(int,r[1:])) for r in list(csv.reader(f))[1:]}
    totals = Counter()
    for i in range(1, 13):
        # The packing bound permits at most nine helpers for the smaller caps.
        caps = (201,217,235,450) if i in (2,9) else (201,217,235)
        cp.helper_limit = 22 if 450 in caps else 9
        for size,layout in ((16,"P"),(16,"H"),(16,"S"),(32,"P")):
            cp.tree.cache_clear()
            lookup = cases[i,size,layout]
            tested = set()
            for row,_ in cp.solve(size,"Z",layout,positions=orders[i],capacities=caps):
                setting = row["A"],row["B"],row["policy"]
                ref = int(lookup[setting][row["family"]])
                assert ref == (-1 if row["q"] is None else row["q"]), (i,row,ref)
                k = (setting,row["family"])
                assert k not in tested
                tested.add(k)
                totals[row["B"]] += 1
            assert len(tested) == 2*2*3*len(caps)
        print("Draw",i,"checked",sum(totals.values()),"entries",flush=True)
    assert totals == {201:576,217:576,235:576,450:96}
    print("Matched all", sum(totals.values()),"service or infeasibility entries.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, required=True)
    args = ap.parse_args()
    if not __debug__:
        raise SystemExit("Use Python without -O.")
    archive, = (args.repo/"archives"/"09").glob("design_alternatives*.zip")
    with ZipFile(archive) as z:
        data = z.read("analysis/capacity/capacity.py")
    assert hashlib.sha256(data).hexdigest() == DIGEST
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"capacity.py"
        path.write_bytes(data)
        spec = importlib.util.spec_from_file_location("archived_capacity",path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        verify(mod)


if __name__ == "__main__":
    main()
