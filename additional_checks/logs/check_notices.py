"""Recount the four-receiver notice path and the independent software fault controls."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile


def faults(repo):
    with ZipFile(repo / "archives/01/evidence-01-06.zip") as z:
        key, = (n for n in z.namelist() if n.endswith("network_stress/outputs/qualification_v1/qualification.json"))
        raw = z.read(key)
        assert hashlib.sha256(raw).hexdigest() == "d905a4b5248880c73b006d99ad22b0ef3416b6d98f6c763c0a351ad7c69d87b4"
        cases = json.loads(raw)["injected_faults"]
    out = {}
    for name, case in cases.items():
        assert case["cell"] == 1 and case["policy"] == "migrate"
        ctrl = case["controls"]
        device, = (r for r in ctrl if r["device"] == 2)
        completed = []
        for wave, n in enumerate((8, 14)):
            rows = [r for r in case["endpoints"] if r["epoch"] == wave and r["promised"]]
            assert len(rows) == n
            completed.append(sum(r["accepted"] for r in rows))
        out[name] = dict(confirmed=sum(r["source_confirmed"] for r in ctrl),
                         device_2_ack=device["ack_reason"], install_us=device["install_us"],
                         old_completed=completed[0], next_completed=completed[1])
        assert len(ctrl) == 6 and completed == [case["metrics"][k] for k in ("old_completed", "new_completed")]
    return out


def trials(rows):
    episodes = {int(r["episode"]): r for r in rows("episodes")}
    assert set(episodes) == set(range(1, 201))
    first = episodes.pop(1)
    assert (first["mode"], first["status"]) == ("AP", "unresolved")
    recovery = rows("setup_events")
    starts = Counter(int(r["episode"]) for r in recovery)
    assert all(int(r["attempt"]) < int(r["recovered_at"]) for r in recovery)
    pairs = defaultdict(dict)
    for i, e in episodes.items():
        assert e["status"] == "validated"
        assert starts[i] == int(e["setup_events"])
        assert int(e["recovered_setup"]) == bool(starts[i])
        pairs[int(e["pair"])][e["mode"]] = e
    assert tuple(pairs.pop(1)) == ("O",)
    assert len(pairs) == 99 and all(set(pair) == {"O", "AP"} for pair in pairs.values())
    clean = [pair for pair in pairs.values() if all(e["recovered_setup"] == "0" for e in pair.values())]

    def totals(sample):
        return {k: sum(int(pair[k]["all_eight"]) for pair in sample) for k in ("O", "AP")}

    return episodes, dict(recoveries=len(recovery), flagged_episodes=len(starts), pairs=len(pairs),
                          pairs_with_recovery=len(pairs) - len(clean), complete=totals(pairs.values()),
                          pairs_without_recovery=len(clean), complete_without_recovery=totals(clean))


def diagnose(z):
    def rows(path):
        return list(csv.DictReader(io.StringIO(z.read(path + ".csv").decode("utf-8-sig"))))

    episodes, setup = trials(rows)
    cfg = json.loads(z.read("packets/fixed_inputs.json"))
    windows = {(int(x["episode"]), x["receiver"]): x for x in rows("windows/receiver_windows")}
    positions = {(int(x["episode"]), x["receiver"], x["wave"], int(x["position"])): x
                 for x in rows("windows/required_positions")}
    observations = defaultdict(dict)
    changes, returns, replies, verified = set(), set(), set(), set()
    templates = defaultdict(dict)
    for row in rows("packets/events"):
        i, board, event = int(row["episode"]), row["board"], row["event"]
        f = cfg[episodes[i]["mode"]]
        data = bytes.fromhex(row["bytes_hex"])
        a, b = int(row["a"]), int(row["b"])
        if board == "D":
            assert event in ("RX_WIRE", "ACK_RX_VALID")
            assert hashlib.sha256(data).hexdigest() == f["ack_sha256"][str(b)]
            if event == "ACK_RX_VALID":
                replies.add((i, f"R{b}"))
            continue
        key = (i, f"R{'CEFG'.index(board)}")
        if event == "RX_WIRE":
            wave = data[8]
            assert a == int(windows[key][("old_counter", "next_counter")[wave]])
            assert hashlib.sha256(data).hexdigest() == f["data_sha256"][f"{wave},{b}"]
            assert (wave, b) not in observations[key]
            observations[key][wave, b] = data
            if wave == 0:
                templates[episodes[i]["mode"]][b] = data
        elif event == "INSTALL_REQUEST":
            assert a == int(windows[key]["target_label"])
            changes.add(key)
        elif event == "API_RETURN":
            assert a == 0
            returns.add(key)
        elif event == "VERIFY_END":
            assert b == 1 and data.hex() == f["roots"][a]
            verified.add((key, a))
    assert changes == returns
    assert len(windows) == 796 and len(positions) == 3980
    counts, by_reason, no_request, missing = Counter(), defaultdict(Counter), Counter(), Counter()
    episode_failures, sample = Counter(), defaultdict(Counter)
    omit = {int(e["pair"]) for e in episodes.values() if int(e["recovered_setup"])} | {1}
    for key, win in windows.items():
        packets = observations.pop(key)
        old = 4 * int(win["initial_label"])
        new = 4 - old
        for wave, required in enumerate(((old, 2, 3), (new, 2))):
            for pos in required:
                row = positions.pop((*key, ("old", "next")[wave], pos))
                absent = (wave, pos) not in packets
                assert bool(int(row["missing"])) == absent
                if wave == 0 and absent and pos in (2, 3):
                    assert row["hci_bracketed"] == "1" and row["hci_statuses"] in ("255", "")
                    missing["rx_failed" if row["hci_statuses"] else "gap"] += 1
                    missing[f"position_{pos}"] += 1
            assert ((key, wave) in verified) == all((wave, s) in packets for s in required)
        notice = (0, 2) in packets and (0, 3) in packets
        trigger = (0, 6) in packets
        queued, ack = bool(int(win["ack_queued_ok"])), key in replies
        success = (key, 1) in verified
        assert notice == bool(int(win["notice_valid"])) == (key in changes) == bool(int(win["install_api_ok"]))
        assert trigger == bool(int(win["trigger_observed"]))
        assert queued == (trigger and notice) and ack == bool(int(win["gateway_ack_valid"]))
        assert not ack or queued
        reason = ("missing_notice" if not notice else "missing_trigger" if not trigger
                  else "queued_unconfirmed" if not ack else "confirmed")
        by_reason[reason].update(receivers=1, trigger=trigger, old=(key, 0) in verified, new=success)
        sample[win["mode"]].update(n=1, missing_new=not success, no_request=not notice)
        if int(win["pair"]) not in omit:
            sample["pairs_without_recovery"].update(n=1, missing_new=not success, no_request=not notice)
        if not notice:
            assert (1, new) not in packets and ((0, 2) in packets) != ((0, 3) in packets)
            episode_failures[key[0]] += 1
            no_request.update(trigger=trigger, next_shared=(1, 2) in packets,
                              next_old_private=(1, old) in packets, old_private=(0, old) in packets)
        elif not success:
            assert (1, 2) not in packets or (1, new) not in packets
            gap = "both" if (1, 2) not in packets and (1, new) not in packets else (
                  "shared_only" if (1, 2) not in packets else "private_only")
            missing["after_request_" + gap] += 1
        counts.update(observations=1, notices=notice, triggers=trigger, requests=key in changes,
                      queued=queued, confirmed=ack, old=(key, 0) in verified, new=success)
    assert not observations and not positions
    assert sum(episode_failures.values()) == 39
    no_request.update(episodes=len(episode_failures), multiple=sum(n > 1 for n in episode_failures.values()))
    for mode, data in templates.items():
        # Both old shared pieces are necessary under this wire format.
        frames = [data[0][16:], data[2][16:] + data[3][16:], data[4][16:]]
        assert len(data[2]) == 249 and len(data[3]) == 29
        assert len(frames[1]) == 246 and int.from_bytes(frames[1][14:16], "big") == 62
        assert int.from_bytes(frames[1][12:14], "big") == 4 * 34
        assert len(frames[0]) == len(frames[2]) == (82 if mode == "O" else 48)
    return dict(setup=setup, counts=counts, paths=dict(by_reason), subsets=dict(sample),
                no_request=no_request, missing_inputs=missing)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", type=Path, required=True)
    cli.add_argument("--out", type=Path, help="Write new JSON instead of checking supplied results")
    args = cli.parse_args()
    if not __debug__:
        cli.error("Run without -O")
    path = args.repo / "archives/10/BENCH1_evidence.zip"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "d9b10f494260f6759a6ffb8aaed6492ee1186b2889f65a4b87ef33778f9d2847"
    with ZipFile(path) as z:
        results = dict(board_observations=diagnose(z), software_faults=faults(args.repo))
    text = json.dumps(results, indent=2, sort_keys=True) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as target:
            target.write(text)
    else:
        assert text == Path(__file__).with_name("check_notices.json").read_text(encoding="utf8")
        print("Matched check_notices.json")


if __name__ == "__main__":
    main()
