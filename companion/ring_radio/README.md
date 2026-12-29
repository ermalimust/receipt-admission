# Two and three subscription groups on one commitment tree

This archive contains all 60 formal PAwR episodes on one gateway and four USB-powered XIAO nRF52840 receivers. Each episode offered four receipts from a 32-leaf test tree. The comparison measures local completion at this fixed load. It does not estimate saturation capacity, battery consumption or a synchronized end-to-end deadline.

## Reproduce the results

Use Python 3.10 or later in this directory. The first command needs only the standard library. The second also needs NumPy 2.x. Neither command uses hardware or a network.

~~~sh
python -B recount.py
python -B replay.py
~~~

`recount.py` checks assignments and recounts local and joint outcomes. `replay.py` compares the queued and received application bytes, reconstructs the 238 complete proofs, checks the two incomplete cases, recomputes the paired intervals and compares the statistics with `summary.json`. An in-memory negative control checks that a packet bearing a different trial ID is rejected. The final line should read `All checks passed.`

## Matched design

Each of 30 blocks contains one two-group episode (G2) and one three-group ring episode (G3). Each condition went first in 15 blocks. Board assignments stayed fixed within each block and rotated over the four leaves across blocks (8, 8, 7 and 7 blocks). Devices rebooted between episodes. Two successful commissioning runs were separate. All formal episodes were retained without replacements. Four gateway connection errors occurred before the ready barrier in episodes 4, 11, 36 and 47. Setup recovered in each case.

| Zero-based leaf | G2 windows | G3 windows |
|---|---|---|
| 10 | 0, 1 | 0, 1 |
| 11 | 0, 1 | 1, 2 |
| 30 and 31 | 0, 2 | 0, 2 |

One 400 ms event has seven subevents spaced 50 ms apart. Each receiver subscribes to both subevents of each selected window and to the common marker at position 6. The gateway queues a 5-byte filler at positions 1, 3 and 5 and a 13-byte marker at position 6. The three application data bodies are identical across conditions. Each has a 16-byte envelope carrying a trial identifier.

| Window | Data subevent | Body bytes | Context offset | Context bytes |
|---|---|---|---|---|
| 0 | 0 | 209 | 0 | 135 |
| 1 | 2 | 202 | 109 | 26 |
| 2 | 4 | 217 | 0 | 109 |

Each body starts with a six-byte fragment descriptor and the indicated context bytes, followed by typed 34-byte all-parity helpers. The replay uses the deterministic test records and nonces defined in `tree()` to check helper values. For each complete reception, `replay()` uses the assigned leaf and the helpers received by that board to reconstruct the provisioned root. It checks the received 135-byte OpenTimestamps profile against a cached 80-byte Bitcoin regtest header and a pinned checkpoint at height 2. This fixed-profile check excludes live chain synchronization, header acquisition and block publication.

## Results and uncertainty

G2 completed 120/120 local verifications and all four in 30/30 episodes. G3 completed 118/120 and all four in 28/30 episodes. Every G3 group had a successful verification in the same 28 episodes. In 29/30 G3 episodes, leaf 11 received the 26-byte suffix and then the 109-byte prefix, assembled the context and verified.

In G3 episodes 25 and 48, receiver C had no application record at subevent 2. In episode 25, leaf 10 had the full context but lacked required helpers. In episode 48, leaf 11 had only the 109-byte prefix. Neither verification started. The application records cannot determine the physical cause.

The G3 minus G2 difference in local verification fraction was −1.67 percentage points (95% paired percentile interval −4.17 to 0). The difference in all-four completion was −6.67 points (−16.67 to 0). For each outcome the replay samples 30 whole blocks with replacement 50,000 times using NumPy's default random generator seeded with 450030. Only two blocks differed and both favored G2. Resampling these observed differences cannot produce a positive estimate. The intervals do not establish equivalence. Separate descriptive Wilson intervals for all-four completion treat episodes within each condition as independent.

## Files and units

| File | Contents |
|---|---|
| `episodes.csv` | Chronological index, trial ID, pair, mode, rotation, verification count, queued bytes and setup errors |
| `pairs.csv` | Trial order and counts by matched block, with G3 minus G2 count difference |
| `receivers.csv` | Four rows per episode, including window assignments, received data positions, context progress, decisions and local times |
| `packets.csv` | 420 gateway queue records and 478 receiver application data records, including bytes and local ticks |
| `setup.csv` | Recovered gateway errors before service |
| `fixture45.json` | Test header, checkpoint, root, context tail, frame layout and source fingerprints |
| `summary.json` | Reference totals, timing summaries and uncertainty estimates |

Treat trial IDs and two-digit cohort labels as text. Cohort digits identify logical windows. The mask selects physical subevents by bit position. `accepted` refers to a packet and `verified` to a receipt. Context progress counts distinct bytes. Queue entries establish what the gateway submitted. Receiver data records establish what reached the application.

Local clocks run at 32,768 Hz. Times in microseconds include instrumentation overhead. Verification time includes the cached-header check. Assembly time sums the per-packet processing intervals. The service span includes the delay between received data positions. Timing summaries use attempted verifications, all of which succeeded. The export contains derived timing intervals and packet timestamps. It omits console streams and device identifiers.
