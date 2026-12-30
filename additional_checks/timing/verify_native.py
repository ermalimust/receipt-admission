"""Optional packet-level check for the 40-ms synthetic calendar.

Use Archive 9's Python 3.12 environment with the packages listed in README.md.
Only the timing constants in a temporary copy of the model change.
"""
import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile
from timing_sweep import CELLS, SEEDS, check, inputs, replay

PIN = "b86a8c87030c83353cadc68ab5e3233dc2c40cc2e10471e3c53a2e236c700eea"
FIELDS = ("old_completed", "new_completed", "all_promises_success",
          "installed_at_activation", "notice_received", "deadline_violations",
          "invalid_or_incomplete", "ack_confirmed")

def load_model(repo, dest):
    package = repo / "archives/09/design_alternatives_R27.zip"
    check(hashlib.sha256(package.read_bytes()).hexdigest() == PIN, package)
    with ZipFile(package) as archive:
        for item in archive.namelist():
            if not item.startswith("analysis/replay/"):
                continue
            rel = item.removeprefix("analysis/replay/")
            if not (rel == "model.py" or rel.startswith(("scripts/","revision/"))):
                continue
            path = dest / rel
            check(path.resolve().is_relative_to(dest), rel)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(item))
    model = dest / "model.py"
    txt = model.read_text(encoding="utf8")
    for before, after in (
        ("SLOT_US = 50_000", "SLOT_US = 40_000\nOFFSET_US = 5000"),
        ("guard_us=100 if clock", "guard_us=350 if clock"),
        ("if slot == 6 else SLOT_US", "if slot == 6 else 5000"),
        ("local_time(300000, timing)+5000", "local_time(240000, timing)+OFFSET_US"),
        ("300000 <= ack_start and ack_end <= 325000", "240000 <= ack_start and ack_end <= 265000"),
        ("local_time(325000, timing)", "local_time(265000, timing)"),
    ):
        check(txt.count(before) == 1, before)
        txt = txt.replace(before, after)
    model.write_text(txt, encoding="utf8", newline="\n")
    sys.path.insert(0, str(dest))
    import model as m
    check(Path(m.__file__).resolve() == model.resolve(), "native module")
    return m

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    repo = parser.parse_args().repo
    plans, _ = inputs(repo)
    with tempfile.TemporaryDirectory(prefix="receipt-calendar-") as d:
        m = load_model(repo, Path(d).resolve())
        verifier = m.NativeVerifier()
        verifier.wire.RESPONSE_START, verifier.wire.RESPONSE_END = 2.4, 2.65
        for offset in (5000, 12500):
            m.OFFSET_US = offset
            for p in (0., .15):
                for cell in CELLS:
                    item = m.load_witness(cell, "migrate")
                    for seed in SEEDS:
                        r = m.simulate(item, seed, "iid", p, "combined", "original", verifier)
                        out = tuple(r["metrics"][k] for k in FIELDS)
                        saved = replay(plans[cell, "migrate"], seed, p, 40000, 5000, 350, offset)
                        check(out == saved, (cell, seed, offset, p, out, saved))
                print(f"Matched all 1,200 replays at p={p}, response offset {offset} us.", flush=True)
        print(f"{verifier.calls} native checks and {verifier.hits} exact-input cache hits.")

if __name__ == "__main__":
    main()
