# Planning and verification on four radios, ID 41

Each formal block contains one ordinary (O), one ordinary/mixed (OM), one all-parity (AP) and one protected all-parity (PR) episode. Each episode uses a separately solved plan and a new service identifier. Four additional commissioning episodes precede the 16 blocks and do not enter the estimates. The [test design](protocol.md) describes locations, class assignment, allocation, timing and the planned contrasts.

## Recompute the results

Use Python 3.12 from this directory for these offline checks. The first two use only the standard library. Leave assertions enabled.

~~~sh
python -B replay41.py
python -B results41.py
~~~

* [replay41.py](replay41.py) checks the registration barrier, both sets of seven queued positions, exact frame bytes, recorded changes, receiver reconstruction, verdicts and reply attribution. It checks the recorded control decisions without a device key.
* [positions41.py](positions41.py) matches controller reports, application callbacks and received bytes to each requested position. For a repeated old frame, one complete instance suffices. A receiver that never changed may be listening to the old private window. The intended position in the new window then lies outside its active subscription.
* [results41.py](results41.py) checks the balanced schedule, derives per-episode outcomes and deadlines, recomputes paired contrasts and compares every published derivative. Only the optional `--write` switch regenerates the CSV and summary files.
* With Archive 9 and the optional packages in the [parent instructions](../README.md), run the following commands with REPO replaced by the path to the repository root. Build the solver first, or give the location of the executable produced by the parent build.

~~~sh
c++ -std=c++17 -O3 planner.cpp -o planner
python -B plan.py --binary ./planner --repo REPO
python -B replay41.py --repo REPO
~~~

[planner.cpp](planner.cpp) solves from installed labels and all 32 new positions. [plan.py](plan.py) reconstructs the original cached-header inputs, builds the receipt frames and verifies each admitted owner against the archived software implementation. It checks the result against [witness.json](witness.json). The PR row retains the AP optimizer score and packing before protection. Its frame bytes include the shift. The transmission code schedules both instances. Native replay checks the verification outcomes for the received frames and the structure of the notices and replies. The released data record the device control decisions. They do not reproduce device authentication keys.

## Records and units

File | Contents
---|---
[episodes.jsonl](episodes.jsonl) | One de-identified event set per episode, in execution order. The `run` fields identify the stage, order, block, condition, role rotation, attempt and experiment label. Each board supplies a timer frequency in Hz and rows of event, relative tick, three event-specific integers and an optional hex field.
[by_episode.csv](by_episode.csv) | Outcomes for both stages. Counts refer to individual receipts, except mover counts and radio responses. A moving radio can report one or two owners in its first reserved slot. A complete episode requires every old and new receipt. Setup events before the gateway barrier are counted separately.
[data_positions.csv](data_positions.csv) | Scheduled non-padding positions at each intended radio, plus triggers at position 6. Only active positions 0 to 5 enter the gap fraction. A missed copy counts as a position gap even if its twin arrived. Received signal is recorded only for received data.
[receipts.csv](receipts.csv) | One record for each planned verification. Each local completion bound starts from the first complete frame or trigger callback minus its slot offset and adds 1 ms and one timer tick for rounding.
[movers.csv](movers.csv) | Two moving radios per episode. Notices, requests, successful calls and observed private receptions have separate columns.
[results.json](results.json) | Formal results. Timing triples are minimum, median and maximum, in the units indicated by the suffix. Paired arrays are mean difference and the two 95% percentile endpoints, based on matched blocks. The exact paired tests condition on discordant episodes. No bootstrap treats co-hosted receipts as independent.

The gateway is distinct from receiver roles 0 through 3 (C, E, F, G). Timestamps are local to each board. A tick can be negative for a setup event before the capture reference. The host timing fields cover the C++ kernel in microseconds, the solver subprocess including startup, frame construction, validation and paced writes in nanoseconds. The kernel lies within the solver interval. The host launched a solver process for each plan. Its elapsed interval can include process creation, waiting, transfer through pipes and termination. The descriptive table also identifies checks exceeding 300 ms, to compare with the separate cutoff experiment. No on-air episode used that cutoff. The separate delay between validation and the write is from a lower-resolution host log. A completed host write does not time over-the-air delivery or blockchain confirmation.

At 235 body bytes the unprotected AP old frames take 163, 251 and 163 application bytes including the frame headers. PR sends 181, 233 and 181 twice. This adds 613 application bytes. With the 16-byte fragment wrapper it adds 645 bytes on nonempty data packets, or 635 counting the two five-byte padding packets displaced by PR. The control position and next wave are unchanged. The comparison in Section S17-I uses a different baseline that already repeats private frames.

The radio comparison uses a stored order R. The separately generated 2,048 orders establish how often the same admission counts occur. These are delivery and computation observations without current measurements.

## Recipient and obligation checks

Run `python -B paired_service.py` in this folder. The top-level additional checks also run it. The script uses the released events and profile assignments. It matches transmitted and received bytes at each position, identifies the owners of verified receipts, and checks the recomputed totals against [paired_service.json](paired_service.json).

The primary comparisons in [the design](protocol.md) are unchanged. The following breakdowns are post hoc. All 16 blocks enter the old-obligation calculation. An episode contributes its new verifications when all eight old obligations verified, and zero otherwise. This scoring rule leaves all on-board verdicts intact. An owner belongs to the common set when both OM and AP admitted that owner. For a mover, seeing one private fragment, receiving both, and receiving all required data are distinct outcomes. The paired intervals use 100,000 whole-block resamples with seed 61041.

The ID 41 solver reads the input of the archived simulation and may select a different tied optimum. The on-air masks and expected frame digests are fixed by profile. To inspect the radio outcomes use the witness in this directory. The ID 1 packet-duration sensitivity counts five additional bytes for each transmitted filler. Fixed listening uses the same time in either calculation.
