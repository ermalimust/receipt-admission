"""Check four local marker extracts with the Python standard library only."""
import csv
import hashlib
import math
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def summarize(rows):
    end = len(rows) - 11
    check(end >= 20, "short marker")
    uA = {}
    for i, r in enumerate(rows, -5):
        check(int(r["relative_index"]) == i, "nonconsecutive indices")
        check(r["D0"] == r["D1"] == "1" and r["D2"] == str(int(0 <= i < end)), "GPIO")
        check(int(r["counter6"]) == (int(rows[0]["counter6"]) + i + 5) % 64, "counter")
        check(0 < int(r["adc14"]) < 16383 and r["range"] == rows[0]["range"], "ADC or range")
        uA[i] = float(r["current_uA"])
        check(math.isfinite(uA[i]), "invalid current")

    def charge(a, b):
        return math.fsum((uA[i] + uA[i + 1]) / 200000 for i in range(a, b))

    q = charge(0, end)
    varied = [charge(a, end + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    return (end * 10, q, q * 100 / end, math.fsum(uA[i] for i in range(-5, 0)) / 5000,
            min(varied), max(varied))


path = Path(__file__).with_name("markers.csv")
digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
check(digest == "673da2d8d4ec51c38777f38be19c83fd15a145a0227e6c7d0263e250ab2c558a", "extract changed")
with path.open(encoding="ascii", newline="") as f:
    data = list(csv.DictReader(f))
check(len(data) == 232, "row count")
print("mode,wave,duration_us,charge_uC,mean_mA,preceding_50us_mA,min_shift_uC,max_shift_uC")
for mode in ("O", "AP"):
    for wave in ("old", "next"):
        rows = [r for r in data if (r["mode"], r["wave"]) == (mode, wave)]
        duration, *values = summarize(rows)
        print(mode, wave, duration, *(f"{x:.6f}" for x in values), sep=",")
