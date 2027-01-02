# Additional checks for receipt admission

These files accompany *Proof Sharing and Receipt Admission for Duty-Cycled IoT Devices Under Fixed Blockchain Commitments*. They are distributed both as a self-contained set of extra checks and in [the public repository](https://github.com/ermalimust/receipt-admission). The ten numbered archives are unchanged from the [first release](https://github.com/ermalimust/receipt-admission/tree/805593d3a1a0d6ad407ada7ace8140ea3a8ed7f7). Paths below start in the directory containing check.py.

## Start here

Use Python 3.12 with assertions enabled. This first check needs only the standard library and these extracted files. It verifies every item listed in SHA256SUMS, recomputes the permutation statistics, and checks the reported totals against the tables and certificates. It also reconstructs grouped radio outcomes, paired intervals, local deadline checks and missing reports. For ID 1 the 24-block and eight-block series have distinct logging. Both are reported separately and pooled for a delivery sensitivity calculation. The ID 41 trial at 235 bytes has sixteen blocks plus four commissioning episodes. The 236- and 217-byte sessions each have twenty-four blocks plus six commissioning episodes. The [217-byte guide](boundary217/README.md) explains the two-wave repeats. The [236-byte follow-up](paired236/README.md) covers the common obligations, design dates, random orders and the fixed listening model. See [boundary236](boundary236/README.md) for file definitions, the optional C++ scheduling check and a command that reconstructs the one-fragment comparison.

~~~sh
python -B check.py
~~~

For the following optional rebuilds, set REPO to the local directory containing archives/ and verify.py in the public repository. Keep its ZIP volumes compressed. Running check.py with --repo REPO repeats the device record joins, notice protection analysis and timing sweep. To rerun the enumeration and independent comparisons too, build five programs in the current directory with C++17.

~~~sh
c++ -std=c++17 -O3 experiments/capacity.cpp -o capacity
c++ -std=c++17 -O3 experiments/feedback.cpp -o feedback
c++ -std=c++17 -O3 experiments/star.cpp -o star
c++ -std=c++17 -O3 typed_star/enumerate.cpp -o enumerate
c++ -std=c++17 -O3 onair/planner.cpp -o planner
python -B check.py --repo REPO --bin-dir .
~~~

A Visual Studio x64 developer prompt accepts these equivalent compiler commands.

~~~text
cl /nologo /O2 /EHsc /std:c++17 experiments\capacity.cpp
cl /nologo /O2 /EHsc /std:c++17 experiments\feedback.cpp
cl /nologo /O2 /EHsc /std:c++17 experiments\star.cpp
cl /nologo /O2 /EHsc /std:c++17 typed_star\enumerate.cpp
cl /nologo /O2 /EHsc /std:c++17 onair\planner.cpp
~~~

For the optional packet checks use the Python packages in Archive 9. The tested versions were opentimestamps 0.4.5, python-bitcoinlib 0.12.2 and pycryptodomex 3.24.0. No radio, private logs, device keys or blockchain connection are required. The following command includes all previous checks plus live-plan reconstruction for the 235-byte ID 41 profiles, full-context ID 1 and 235-byte ID 41 software and radio replays and native packet comparisons for the notice and timing experiments.

~~~sh
python -B check.py --repo REPO --bin-dir . --native
~~~

If the tools are installed elsewhere, pass their common directory to --bin-dir. The scripts compare generated output with the attached records. For independent checks see logs/README.md and timing/README.md. These files describe the channel assumptions, timing grid and denominators.

For a fast check of the combined copy schedules, run `python -B protection/replay.py --repo REPO`. This is also included in `check.py --repo REPO`. The optional `--native` workflow compares 36,000 replays from five layouts against the original decoder and validates the radio evidence with the archived local fixtures.

## Which files support each result?

| Paper | Evidence | Unit |
|---|---|---|
| VII-A, S9-A | experiments/orders.csv, service.csv, distribution.csv | The same permutation across formats and settings |
| IV-B, S8-C | experiments/feedback.csv | Largest new service under each limit on individual reports |
| S8-C | experiments/grouped_id1.json | Individual verification from a shared class stream in software |
| VIII-B, S20-I | experiments/star.csv, star_certificates.json, benchmark_star.csv | A pair of policies for each three-group input |
| VIII-B, S20-I | [typed_star](typed_star/README_DP.md) | O and OM, including 12 infeasible settings and 204 independently checked optima |
| S17-I | [protection_audit](protection_audit/README.md) | Exact burst probabilities, shared-position comparisons and the 39 incomplete notices |
| S23-F, S24-E | [pooled](pooled/README.md) | All 32 matched ID 1 blocks, with joint and stratified resampling |
| VII-A, VII-E, S9-A, S23-H | [boundary236](boundary236/README.md) | Counts on eighteen inputs and nine layouts, 144 formal episodes and six commissioning summaries |
| VII-E, S23-I, Table IX(a) | [boundary217](boundary217/README.md) | Both-wave repeats, 144 formal episodes, six commissioning episodes, paired endpoints and one-fragment schedules |
| VII-E, VII-F, S23-H, S24-E, Table X | [paired236](paired236/README.md) | Twenty common obligations, 2,048 record orders and block resampling for a 32-receiver projection |
| VII-E, S23-G | [onair](onair/README.md) | 64 formal episodes and four commissioning runs. The [secondary checks](onair/paired_service.py) separate recipients, old obligations, private fragments and filler costs |
| S23-F, first series | radio/episodes.jsonl, by_episode.csv, comparison.json | One experiment per format within each of 24 matched blocks. See [radio/README.md](radio/README.md) for timestamps, frame fields and counting rules. |
| S23-F, diagnostic | [id1](id1/README.md) | Local deadlines, missing positions and the separate diagnostic with controller reports |
| S23-E, S24, S25 | [loss_audit](loss_audit/README.md) | Receiver and wave indicators for the swaps, equal-load tests, AP schedules and fixed groups |
| VIII-A, S9-A, S22, S24-E | [numerics](numerics/README.md) | Reply-slot budget, common orders, grouped outcomes and radio-energy projections |
| VII-D, S17-I | [protection](protection/README.md) | Paired protection strategies across both waves |
| VII-F, S23-E | logs/check_notices.json | One physical receiver in one evaluated swap |
| VII-D, S17-I | logs/notice_replay.json | Four workloads for each of 300 common seeds |
| VII-D, S17-J, Fig. S3 | timing/timing_sweep.csv and timing_sweep.pdf | Common-seed timing and loss sensitivity |

### Paired orders

The first Python shuffle with seed 20261113 reproduces J in Fig. S4. The next 2,048 are distinct. Entry i in a row of orders.csv assigns owner i to its next leaf. M is 16 or 32. P repeats 0011, H separates halves and S repeats 0001. M = 32 uses P. A is the context length in bytes, B the body budget in bytes. Eight old receipts remain due. The old labels follow the same pattern over the first eight owners. Policy keep fixes labels and allow permits up to eight moves including retention.

Each service.csv row reports the largest new service for ordinary (O), ordinary/mixed (OM) and all-parity (AP). A value of -1 marks an infeasible earlier wave. A value of zero means the earlier wave fits. The solver optimizes admission without a separate byte cap on the sum over frames. Per-frame limits apply. distribution.csv includes every feasible comparison. A gap is AP minus the reference on that draw. The 5th, 50th and 95th percentiles use nearest ranks. sum_reference and sum_AP are totals. gap_counts records exact multiplicities. Fixed-input gains in main Table V retain their original denominators.

permutations.py checks all 588 fixed-order entries in Archive 9, then compares the new output. crosscheck.py compares 1,824 further entries with the archived Python solver, the first twelve shuffles at 201, 217 and 235 bytes plus shuffles 2 and 9 at 450 bytes. The 131,072 rows share the same orders and must not be pooled as independent draws.

### Feedback and owner verification

feedback.cpp visits 3^16 assignments including deferral, checks old and new frame packing and records maxima through sixteen changes. In this case all owners are eligible to retain their labels. Limits beyond eight only relax a packing constraint. The radio profile reserves eight individual responses.

grouped_id1.py uses the public owner inputs, selected plans and native verifier in Archives 1 and 9. The two digits of each class give its old and new labels. The check reconstructs each owner's proof from its two received frames and own record, tests missing inputs and an incorrect record, and counts confirmations separately. Removing gateway confirmations leaves the published plan in force. These are software outcomes with logical acknowledgments. They provide no measurement of a physical radio, simultaneous replies or actual processing delays.

### Three-group AP star

P, B and R denote prefix, bit reversal and the original fixed permutation. Initial groups repeat 001122 (pairs), 012 (cyclic) or 000112 (skew). The order of the twelve owners is fixed in each run. Each admitted owner takes one of three labels. A hyphen in assignment means deferred. Requiring all three groups to receive new service sets require_all to 1. Results maximize q and then minimize application bytes across the two waves. total_bytes includes 20 uploads of 85 bytes, frame bodies and envelopes, and 46 bytes per mover. The common notice costs zero for retention or min(65, 61 + changes) bytes otherwise.

star.cpp visits 4^12 choices per order. star.py checks concrete placements. verify_star.py independently solves by merging demand sets up the tree and tries every shared context prefix. The two methods agree on service and minimum bytes for the 108 settings. This calculation uses a nine-position, 550-ms event. The four-receiver ring in S25 has fixed subscriptions and a different calendar.

To measure the complete enumeration again, run the command below with star.exe on Windows or ./star on a Unix-like platform. Choose a new output filename. The timed command includes program startup, the three orders, packing, comparison with the certificates and process exit. It excludes the independent tree solver. Reported peak working sets are separate process high-water marks. On platforms other than Windows those fields remain empty. The published batch was measured serially on Windows 11, Core i7-12700H, Python 3.12.14, x64 MSVC 14.44 with /O2. Timings vary between runs.

~~~sh
python -B experiments/benchmark_star.py --binary ./star --output local_times.csv
~~~

### Host time, transmissions and energy sensitivity

Run `python -B delivery_costs.py` here for the extra checks on the 217- and 236-byte sessions. The script uses the released schedules, per-episode times, changes and receipt outcomes. Each session uses its own 24 blocks. The checks exclude commissioning.

* **Host time.** Sum `ready_to_checked_ns`, `gap_to_write_ns` and `transfer_ns` within each episode before taking the range and median. The intervening wait is 15–47 ms on a clock with roughly 15–16 ms steps. The approximate totals end at USB transfer completion and exclude radio setup. The separate software publication test in Section S16 ends before transfer.
* **Receiver roles.** At 217 bytes the four classes carry 3/0/1/6 new obligations under OM and 5/2/1/4 under AP. Their physical assignments rotate. One radio changes subscriptions under OM and two under AP. Of 216 planned radio changes, the gateway observed a reply in 208 cases, and a receiver heard new private data in 208. The two observations coincide in 203 cases. Five had a reply only, five had new private data only and three had neither.
* **Byte budgets.** The planner score excludes common uploads and counts each frame once plus one logical reply per owner change. The old layout at 236 bytes adds 19 application bytes to OM and AP in both copy conditions. Each full-frame copy adds its frame length to the application charge. The net downlink queue increase per copy also includes 4 advertising and 12 fragmentation bytes and removes a 5-byte marker. At 217 bytes repeating both waves therefore adds 1,254/1,258 application bytes and 1,320/1,324 queued bytes for OM/AP.
* **Radio model.** The [fixed listening model](paired236/README.md) uses 32 individual receivers. The packet-duration alternative bills each scheduled packet at 2 Mbit/s, including misses. Each wave has a private and a shared window and a 26-byte control packet. Each occupied fragment carries 16 bytes of outer overhead. Each unused second position carries a 5-byte marker. All five packets per wave incur 12 further on-air bytes each. Both models charge a 46-byte logical reply plus 12 on-air bytes per mover. Neither session measured current.
* **Denominators.** For each condition, divide the full cost of all episodes by timely verifications across both waves. The exploratory common-only calculation at 236 bytes retains the same full cost and counts only successes among eight old and twelve common new obligations. No one replans a reduced workload. With old copies, AP verifies 446 common obligations plus 42 additional ones. OM verifies 467 common obligations. The credit endpoint in Table IX instead requires every old obligation to succeed before any new verification earns credit.

Positive reductions mean a lower projected cost per verification for the first arm. BA and BM repeat both waves under AP and OM. PA and PM repeat the earlier wave only. Unprefixed arms send each frame once. The 100,000 paired resamples use the session seeds and percentile ranks in the respective protocols. The intervals describe delivery variation conditional on the model. Comparing formats under a common copy policy differs from comparing copy policies within one format. For example, BA versus AP has a 2.92% reduction under fixed listening and a 75.34% increase under packet timing.

### Interpreting failures

The 199 evaluable swaps used provisioned roots. Missing fragments are observations from those records. The alternative layouts for both-wave protection and the timing sweep use full plans on stored checkpoints in software. The first ID 41 trial changes both the placement and repetition of old AP frames. At 236 bytes each format keeps its old placement fixed and varies repetition alone. At 217 bytes both OM and AP can repeat old and new frames. The latter trial uses different sets of new recipients, so only four new obligations are common. The comparison with old private copies alone belongs to the software replay. A higher number of timely individual receipts can coexist with fewer episodes meeting every deadline. Keep the marginal, all-receipt and acknowledgment denominators separate.

## ID 41 shared gaps and alternative plans

Use Python 3.10 or later with assertions enabled. From the repository root run

    python -B additional_checks/id41_plans_and_gaps/shared_misses.py
    python -B additional_checks/id41_plans_and_gaps/subsets217.py
    python -B additional_checks/id41_plans_and_gaps/capacity450.py

The first script also works in the standalone supplement. It uses the three public sets
of episode, position and receipt records. A simultaneous gap means all four radios
missed the same transmitted position of the new shared frame as recorded at reception.
A queue record alone cannot establish RF transmission. Commissioning runs are separate.
The two-sided Fisher comparison is exploratory and pools sessions without accounting for
blocks or the post hoc choice of one arm. The paired completion checks use discordant blocks.
At 217 bytes the eleven new AP receipts requiring a shared copy occur in blocks 4, 9 and 17.

The next two scripts also require Archive 9. The first compares the two plans actually
used at 217 bytes, then searches for alternative plans in both directions.
The pretrial protocol fixed the original schedules. The planner uses a fixed
tie-break (boundary217/planner.cpp). After the trial, enumeration found another
1,300-byte OM plan serving the AP recipients except owners 1 and 20, the two
additional movers under AP. The alternative was checked offline only.
With the optional dependencies described above, add
--wire to subsets217.py to reconstruct and decode its two waves under complete delivery.
The capacity check reads analysis/capacity/by_id.csv, capacity.csv, reference_sweep.csv
and witnesses.json in Archive 9. ID 41 uses order R. The 450-byte comparison is
offline, and the 18-input totals count each matched input once.
