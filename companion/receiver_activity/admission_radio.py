"""S24 radio-only projections from the S9/S17 schedules. Standard library only.

Run python -B admission_radio.py to write admission_radio.csv beside this file.
Optionally pass --source PATH pointing to archive 1 (receipt_admission_revision_evidence.zip),
its extracted directory, the revision/proof_engine directory, or all_ten_review_archives.zip.
The source check compares every embedded input to its original maximum witness
and checks AP against all eight serialized network fixtures, without importing
any project code. Use a different output path with --out PATH.

Each row represents one plan, assuming all registered receivers listen in
both waves, labels take effect on time and every required ACK is transmitted.
The denominators count planned admissions, regardless of verification.
No loss or deadline model, measured energy or calibrated currents are used.
The packet-duration and fixed-window scenarios use S24's radio parameters,
not S17's synthetic carrier timing. Empty advertising data incurs the same
12-byte packet overhead in the first scenario, or a full window in the second.
All figures exclude the gateway, uplink of records, verification, subscription
processing, startup, guard time, idle time and board losses.
"""
import argparse
import csv
import io
import itertools
import json
import zipfile
from pathlib import Path


# Archive 1, revision/proof_engine/cell_XX.json, formats.base.<family>.
# maximum_witnesses.<policy>. Each tuple records the next group-0 population,
# admissions by group, number of changes, old application bytes (without ACKs),
# next helper footprint and the next private-0/shared/private-1 body lengths.
# See run_matched.py for the O, OM and AP family names.
FAMILIES = {"O": "ordinary", "OM": "legacy_full", "AP": "all_parity"}
INPUTS = {
    ( 1, "O",  "keep"):    ( 8, 4, 4, 0, 597, (8, 8, 2), (204, 209, 204)),
    ( 1, "O",  "migrate"): ( 8, 6, 4, 4, 661, (9, 7, 1), (218, 235, 218)),
    ( 1, "OM", "keep"):    ( 8, 4, 4, 0, 495, (7, 7, 3), (150, 235, 150)),
    ( 1, "OM", "migrate"): (12, 8, 4, 4, 575, (9, 7, 1), (218, 235, 218)),
    ( 1, "AP", "keep"):    ( 8, 4, 4, 0, 447, (7, 7, 5), (150, 235, 150)),
    ( 1, "AP", "migrate"): (10, 8, 6, 6, 575, (9, 8, 2), (218, 235, 218)),
    (37, "O",  "keep"):    (16, 4, 4, 0, 597, (8, 8, 2), (204, 209, 204)),
    (37, "O",  "migrate"): (16, 6, 4, 4, 662, (9, 7, 1), (218, 235, 218)),
    (37, "OM", "keep"):    (16, 4, 4, 0, 495, (7, 7, 3), (150, 235, 150)),
    (37, "OM", "migrate"): (20, 8, 4, 4, 577, (9, 7, 1), (218, 235, 218)),
    (37, "AP", "keep"):    (16, 4, 4, 0, 447, (7, 7, 5), (150, 235, 150)),
    (37, "AP", "migrate"): (18, 8, 6, 6, 581, (9, 8, 2), (218, 235, 218)),
    (39, "O",  "keep"):    (16, 6, 4, 0, 597, (9, 7, 1), (218, 235, 218)),
    (39, "O",  "migrate"): (17, 6, 4, 1, 659, (9, 7, 1), (218, 235, 218)),
    (39, "OM", "keep"):    (16, 8, 4, 0, 495, (9, 6, 1), (218, 235, 184)),
    (39, "OM", "migrate"): (17, 8, 4, 1, 571, (9, 6, 1), (218, 235, 184)),
    (39, "AP", "keep"):    (16, 8, 6, 0, 447, (9, 8, 2), (218, 235, 218)),
    (39, "AP", "migrate"): (17, 8, 6, 1, 571, (9, 8, 2), (218, 235, 218)),
    (41, "O",  "keep"):    (16, 2, 6, 0, 597, (6, 9, 2), (150, 235, 218)),
    (41, "O",  "migrate"): (18, 4, 6, 2, 660, (7, 9, 1), (218, 235, 218)),
    (41, "OM", "keep"):    (16, 4, 6, 0, 495, (7, 8, 0), (218, 235, 218)),
    (41, "OM", "migrate"): (18, 8, 4, 2, 573, (9, 6, 0), (218, 235, 218)),
    (41, "AP", "keep"):    (16, 5, 6, 0, 447, (8, 8, 1), (218, 235, 218)),
    (41, "AP", "migrate"): (20, 8, 6, 4, 577, (9, 8, 2), (218, 235, 218)),
}


def pack(footprint, notice):
    """Reconstruct both nonempty cohorts' three bodies as in expanded_footprint.py."""
    m0, m1, common = footprint
    candidates = []
    for c, a, b in itertools.product(range(common + 1), range(m0 - common + 1),
                                     range(m1 - common + 1)):
        fixed = 6 + 34 * (c + a + b) + notice
        x = min(135, 235 - fixed)
        if x < 1:
            continue
        suffix = 141 - x if x < 135 else 0
        bodies = (34 * (m0 - c - a) + suffix, fixed + x, 34 * (m1 - c - b) + suffix)
        if max(bodies) <= 235:
            count = sum(n > 0 for n in bodies)
            candidates.append((sum(bodies) + 16 * count, count, c, a, b, bodies))
    return min(candidates)[-1]


def ad_lengths(bodies, copies=False):
    """package_transport.py partitions the envelope plus body into 233-byte pieces."""
    lengths = []
    for body in bodies:
        assert 0 < body <= 235
        frame = body + 16
        first = min(frame, 233) + 16  # fragment descriptor and AD wrapper
        second = frame - 233 + 16 if frame > 233 else (first if copies else 0)
        lengths.extend([first, second])
    return lengths + [26]  # ten trigger bytes plus fragment descriptor and wrapper


def heard(ad):
    return [sum(ad[j] for j in mask) for mask in ((0, 1, 2, 3, 6), (2, 3, 4, 5, 6))]


def load_sources(path):
    names = {f"cell_{i:02}.json" for i, _, _ in INPUTS}
    names.update(f"network_cell{i:02}_{p}.json" for i, _, p in INPUTS)
    if path.is_dir():
        matches = [p.parent for p in path.rglob("cell_01.json")
                   if p.parent.name == "proof_engine" and all((p.parent / n).exists() for n in names)]
        if len(matches) != 1:
            raise ValueError("Provide one original revision/proof_engine directory or archive 1.")
        return {n: json.loads((matches[0] / n).read_bytes()) for n in names}
    with zipfile.ZipFile(path) as z:
        if "receipt_admission_revision_evidence.zip" in z.namelist():
            return load_sources_zip(io.BytesIO(z.read("receipt_admission_revision_evidence.zip")), names)
    return load_sources_zip(path, names)


def load_sources_zip(path, names):
    with zipfile.ZipFile(path) as z:
        data = {}
        for n in names:
            match, = [p for p in z.namelist() if ("/" + p).endswith("/proof_engine/" + n)]
            data[n] = json.loads(z.read(match))
        return data


def check_source(data, key, size, old, new, notice):
    cell, method, policy = key
    raw = data[f"cell_{cell:02}.json"]
    assert (raw["population"], raw["profile"], raw["layout"]) == (size, "cached235", "pair_blocks")
    family = raw["formats"]["base"][FAMILIES[method]]
    m = family["maximum_witnesses"][policy]
    w = m["frontier_witness"]
    a = w["analytic_packing_witness"]
    b0, b1 = a["private_body_bytes"]
    assert (m["requested"].count(0), *map(len, m["next_plan"]["selected_groups"]),
            len(m["changed"]), w["old_full_tx"], tuple(w["root_footprint"]),
            (b0, a["shared_body_bytes"], b1)) == INPUTS[key]
    assert w["chosen_exact_q"] == family["summary"][policy]["qmax"] == sum(INPUTS[key][1:3])
    assert w["control_tlv_bytes"] == notice
    assert w["attempted_ack_tx"] == len(m["changed"]) * 46
    assert w["next_full_tx"] == sum(new) + 48
    assert m["old_plan"]["selected_groups"] == [[0, 1, 4, 5], [2, 3, 6, 7]]
    assert m["old_plan"]["ordinary"] == [{"O": 1, "OM": 0, "AP": 2}[method]] * 2
    if method == "AP":
        net = data[f"network_cell{cell:02}_{policy}.json"]
        assert net["primary"] == m
        assert [len(bytes.fromhex(row["adv_data_hex"])) for row in net["fixture"]["pdus"]] == (
            ad_lengths(old) + ad_lengths(new))


def project(key, inputs, sources):
    cell, method, policy = key
    size = 16 if cell == 1 else 32
    g0, n0, n1, u, old_tx, footprint, new = inputs
    notice = min(60 + 2 * (size // 8), 61 + u) if u else 0
    # In the old 8-leaf tree groups {0,1,4,5} and {2,3,6,7} each need
    # four leaf hashes plus two sibling hashes (O), or five helpers.
    # The mixed pair shares the root. AP shares both parents above pairs too.
    old = pack({"O": (6, 6, 0), "OM": (5, 5, 1), "AP": (5, 5, 3)}[method], notice)
    assert sum(old) + 48 == old_tx and pack(footprint, 0) == new
    assert n0 <= g0 and n1 <= size - g0 and (u == 0) == (policy == "keep")
    if sources:
        check_source(sources, key, size, old, new, notice)
    q = n0 + n1
    for copies in ([False, True] if method == "AP" else [False]):
        ad0, ad1 = ad_lengths(old, copies), ad_lengths(new, copies)
        old0, old1 = heard(ad0)
        new0, new1 = heard(ad1)
        old_bytes = (size // 2) * (old0 + old1)
        new_bytes = g0 * new0 + (size - g0) * new1
        selected_bytes = n0 * new0 + n1 * new1
        # mA x V x ms = microjoules. All ten positions are charged.
        radio = 3 * 5.2 * 0.004
        new_rx = radio * (new_bytes + size * 5 * 12)
        selected_rx = radio * (selected_bytes + q * 5 * 12)
        old_rx = radio * (old_bytes + size * 5 * 12)
        fixed_rx = 3 * 5.2 * 5 * 1.10 * size
        ack = u * 3 * 4.8 * 0.004 * (46 + 12)
        both = old_rx + new_rx + ack
        fixed_both = 2 * fixed_rx + ack
        yield dict(cell=cell, method=method, policy=policy, copies=int(copies), M=size,
                   old_q=8, next_q=q, next_group0=g0, next_group1=size - g0,
                   next_q0=n0, next_q1=n1, notice_B=notice, acks=u,
                   old_body_B="/".join(map(str, old)), next_body_B="/".join(map(str, new)),
                   old_ad_B="/".join(map(str, ad0)), next_ad_B="/".join(map(str, ad1)),
                   old_heard_B0=old0, old_heard_B1=old1, next_heard_B0=new0, next_heard_B1=new1,
                   old_rx_uJ=old_rx, next_rx_uJ=new_rx, ack_tx_uJ=ack,
                   next_rx_uJ_per_admission=new_rx / q,
                   next_fixed_rx_uJ_per_admission=fixed_rx / q,
                   next_selected_only_rx_uJ_per_admission=selected_rx / q,
                   next_selected_only_fixed_rx_uJ_per_admission=fixed_rx / size,
                   both_radio_uJ=both, both_radio_uJ_per_admission=both / (8 + q),
                   both_fixed_radio_uJ=fixed_both, both_fixed_radio_uJ_per_admission=fixed_both / (8 + q))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_suffix(".csv"))
    args = parser.parse_args()
    sources = load_sources(args.source) if args.source else None
    rows = [row for key, inputs in INPUTS.items() for row in project(key, inputs, sources)]
    assert len(rows) == 32
    if sources:
        print("Checked 24 maximum witnesses and eight AP packet schedules against archive 1.")
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        for row in rows:
            writer.writerow({k: f"{v:.6f}" if isinstance(v, float) else v for k, v in row.items()})
    print(f"Wrote {len(rows)} modeled radio scenarios to {args.out}.")
