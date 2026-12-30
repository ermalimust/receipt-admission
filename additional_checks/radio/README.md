# Full-context radio test for ID 1

Section S23-F and Table IX(b) use one stored ID 1 plan per format and a single test site. Each of 24 blocks contains an ordinary (O), mixed (OM) and all-parity (AP) episode. `protocol.md` records the design before collection. The three commissioning runs have stage `smoke` and are reported separately. The primary outcome counts verified next-wave receipts per episode. Paired intervals resample the 24 entire blocks. Co-hosted owners share a receiver and can lose a fragment together.

## Reproduce the table

Run these commands in the parent directory with Python 3.12 and assertions enabled. The first two use the standard library. The last also needs the pinned archive tree REPO and the packages listed in the parent README.

~~~sh
python -B radio/summary.py
python -B radio/process.py
python -B radio/replay.py --repo REPO
~~~

The main comparison includes every block. A post hoc check in `comparison.json` omits all five blocks containing a gateway setup retry (code −10 before the registration barrier). The six retries preceded service. Each affected episode still reached readiness on all four radios.

The first command checks the order, frame bytes, receiver events, outcomes, timing summaries and paired differences against `by_episode.csv` and `comparison.json`. The second checks notice coverage against received old shared fragments on each moving board. It prints totals by format. The last replays the submitted bytes against the original reference decoder, including control records, receipt checks and test-chain checkpoints. It uses exactly the received fragments. Add `--tables new.csv` to write a separate episode table at a new path.

## Inputs and units

* `witness.json` holds the precomputed frame layouts, triggers, selected owner sets, assigned classes and requested changes. Each episode binds the 64-byte change notice to its own identifier. `experiments/grouped_id1.py` in the parent directory checks the three plans and the individual logical responses separately.
* `site.json` lists physical receiver positions. Receiver b hosts assigned group (b + rotation) modulo four. OM splits its four owners moving from label 1 to 0 between two radios. One moving radio can send one response containing two or four 46-byte logical ACK records in its first reserved slot. Count a valid response once even if several owner records are present. Count a change request, a successful controller return and reception in a new private position separately.
* `episodes.jsonl` contains one episode per line. The run object identifies stage, block, format, rotation and chronological index within stage. The event lists use gateway and receiver indices 0–3. The data omit USB identities, serial ports and host paths. Packet identifiers describe the public test fixture. No current was sampled in this experiment.
* Each row is [event, local ticks, a, b, c, hex bytes]. Ticks are relative to that device's capture start. Divide by its `hz` value for seconds. The clocks are local. Wave 0 carries the eight old receipts, wave 1 carries 10, 12 or 14 new receipts. Positions 0–5 carry data or padding, position 6 is the trigger. All episode counts include incomplete deliveries.

| Event | a, b, c | Interpretation |
|---|---|---|
| TX_QUEUED | wave, position, status | Scheduled gateway payload |
| RX_WIRE on receiver | event counter, position, RSSI in dBm | Received bytes |
| RX_WIRE on gateway | subevent, response slot, status | Response bytes |
| INITIAL_MASK_API_RETURN | label, status, owner mask | Initial subscription |
| NOTICE_RX_VALID | status, owner mask, pending flag | Validated notice |
| INSTALL_REQUEST | requested label, subscription mask, owner mask | Requested change |
| API_RETURN | status, label, subscription mask | Controller result |
| MASK_NEW_WINDOW_OBSERVED | event counter, position, label | New private reception |
| ACK_TX_QUEUED | status, event counter, slot | Response queued |
| ACK_RX_VALID | status, owner mask, slot | Gateway validation |
| ASSEMBLE_END | wave, active label, status | Reassembled data |
| VERIFY_BEGIN | wave, owner, label | Local check begins |
| VERIFY_END | wave, owner, status | Zero denotes acceptance |
| RESTORE_API_RETURN | status, original label, subscription mask | Return to the original subscription |

A missing frame can prevent an owner check from starting. The denominator still includes that owner. If a receiver keeps its old label after missing the notice, it can assemble a different helper set and reject a receipt. The reference replay retains both outcomes.
