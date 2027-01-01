# Proof sharing and receipt admission

This repository contains de-identified evidence for receipt admission under fixed blockchain commitments and duty-cycled listening schedules. It covers all ten numbered evidence archives, plus the charge, scheduling and radio checks. The files support two distinct questions. How many requests fit the reserved frames? How many receipts did the receivers actually verify?

## Radio logs and robustness checks

The [additional checks](additional_checks/README.md) include the 2,048 [record orders](additional_checks/experiments/orders.csv), [per-order results](additional_checks/experiments/service.csv), [ID 1 receiver events](additional_checks/radio/README.md), and the [separate receiver diagnostic](additional_checks/id1/README.md). They also cover [missing inputs by board and position](additional_checks/loss_audit/README.md), [protection in both waves](additional_checks/protection/README.md), and the [reply budget and conditional energy model](additional_checks/numerics/README.md). The original evidence volumes are unchanged.

Three ID 41 trials connect planning and gateway transfer to four receiving radios. At [217 bytes](additional_checks/boundary217/README.md), the one-fragment limit, 24 matched blocks compare OM and AP without copies, with old frames repeated and with both waves repeated. The [design](protocols/delivery217.md) was public before commissioning. At [235 bytes](additional_checks/onair/README.md), 16 matched blocks compared O, OM, AP and AP with old-frame protection. At [236 bytes](additional_checks/boundary236/README.md), 24 matched blocks compared each of the three formats with and without repeats using the same old placement within a format. Commissioning runs stay separate throughout. The [236-byte analysis](additional_checks/paired236/README.md) counts the twenty obligations common to OM and AP and projects radio costs for 32 separate receivers. [The paired analysis](additional_checks/pooled/README.md) pools the two ID 1 series for an energy sensitivity calculation. Other checks cover [shared bursts and notice reception](additional_checks/protection_audit/README.md) and [all three formats on the star](additional_checks/typed_star/README_DP.md).

With Python 3.12, the following command checks the extra data offline. It reads the local files, leaving hardware and network connections unused.

~~~sh
python -B additional_checks/check.py
~~~

The [ID 41 checks](additional_checks/README.md#id-41-shared-gaps-and-alternative-plans) trace simultaneous gaps to individual blocks, test both directions of recipient containment at 217 bytes and locate the 450-byte witnesses in Archive 9.

## Start here

Download the repository as a ZIP and extract the outer ZIP, or clone it. Keep the numbered archive files compressed. The full download is about 365 MB in decimal units. Use Python 3.10 or later from this directory. The first command uses the standard library only and requires no network or boards.

~~~sh
python -B verify.py
python -B verify.py --show
~~~

The first command verifies the release hashes, checks the first five inventories, rebuilds 55 rows of seven tables and compares them with [tables.json](tables.json). It also checks the H5 phase counts and the nominal and stressed replay controls. The second command prints the numbers. The saved-data check does not retime the planner or run a new radio experiment.

For additional offline checks use an environment with NumPy 2.x. The script runs the included checks on temporary copies and leaves the archive files unchanged. It covers the earlier five-board data, 199 evaluable swaps, a four-owner example, monitored receiver charge, removal of a shared input and a three-group ring.

~~~sh
python -B replay.py
~~~

See [the archive index](ARCHIVES.md) for paths and [the machine-readable manifest](index.json) for filenames, sizes and hashes. The release-wide [checksum list](SHA256SUMS) covers every distributed file except itself. Place the working directory near a drive root on systems with short path limits.

## Which records support each result?

| Result | Public evidence | What to check |
|---|---|---|
| Main Table VII | 03, performance/metrics/all_runs.csv | Six native cases, three repeats and two engines. Use the median of the three paired time ratios for speedup. |
| Table S10 | 01, two_board | Pair 288 receiver decisions with final gateway replies, check 684 fragments and use the 36 positive trials for timing. |
| Table S11 | 04, dynamic/metrics | Eight episodes and 66 completed jobs. Latency starts with each job. |
| Table S12 | 05, dynamic/metrics | Eight boundary episodes with a 12 s candidate cutoff. Keep both zero-admission conditions. |
| Tables S21 and S22 | 03, performance | Six native stage rows and 18 controlled profiles. Across the two studies the 252 executions form 126 matched pairs, including the runs in Table VII. |
| Table S23 | 03, timing/metrics/all_cases.csv | Six native and ten synthetic conditions under five allowance settings. The table reports synthetic cases. |
| Sections S23-F and S24-E | additional_checks/radio, id1 and pooled | Separate and pooled results for the two ID 1 series. |
| Table IX(a), Section S23-I | additional_checks/boundary217 | Six 217-byte profiles, fixed physical assignments, matched differences, deadline checks and repeated frames. |
| Section S23-G | additional_checks/onair | The 235-byte outcomes and the post hoc comparison of old obligations and new recipients. |
| Table IX(b), Section S23-H | additional_checks/boundary236 | The separate 236-byte trial, radio assignments, scheduled copies and paired endpoints. |
| Table X, Sections S23-H and S24-E | additional_checks/paired236 | Common obligations, body limits on 2,048 random orders, design dates and the 236-byte radio model. |
| Sections VII-E, VII-F, VIII-C, S23-H, S23-I and S24-E | [delivery_costs.py](additional_checks/delivery_costs.py) | Host times including waits, radio roles, copy charges and sensitivity to listening time and common obligations. |
| Tables I, V and VI, Section S9-A | additional_checks/boundary236/matched.py and layouts.py | Recount the eighteen fixed inputs from Archive 9, compare random orders and check frame lengths. |
| Sections S17-I and S20-I | additional_checks/protection_audit and typed_star | Shared paths, notice gaps and three-group O and OM certificates. |
| Additional Benchmark Records H5 | 01, planning_phase/outputs/formal_v1 | 108 runs, 432 budget observations and 767 candidates. |
| Section S17 | 07, inputs/seed_metrics.csv | Compare four inputs on 300 common seeds. The 10,800 nominal comparisons share inputs and seeds. |
| Sections S23–S25 | 06, 09, 10 and companion folders | Distinguish verified receipts, acknowledgments, measured one-board charge and modeled cost per admission. |

## Interpretation

* The historical field `migrate` denotes a window change. In the dynamic experiments `activation_seconds` is the start of the two-wave reservation. New leases apply one wave later. Original column names remain intact for code compatibility.
* The two-board checks measure local processing after reassembly. The 100 kHz current experiments used a separate five-board setup and one monitored receiver. Charge at the nominal 5 V board input includes background current. The 55 µC example is a sensitivity assumption.
* The measured window totals remain the primary results. Per-trace charges and phase fits support the published comparisons. Reintegrating the full streams or fitting the oscillation again would require the original recordings. The four short [pilot marker excerpts](marker_excerpts/README.md) illustrate a diagnostic and do not enter the retained service-window comparisons.
* The three-group test uses four receivers on a single tree. Its purpose is to check that devices can reassemble the authentication context across different windows. Larger networks were evaluated offline.

## Scope of the release

The first five archives are public derivatives. We normalized workstation paths, replaced the two-board serial captures with paired event tables and omitted local deployment files, historical packaging tools, earlier manuscripts and third-party runtime installations. Some historical scripts assume their original workspace, SDK, compiler or installation. Source and runtime digests inside historical records describe those captures. Use the distributed inventories for the public files and the two commands above for portable saved-data checks.

The two-board source and earlier five-board test firmware document the radio configuration. The later BENCH1 images bind specific owners to installed roles, so the release uses the protocol, assignments, de-identified inputs and outputs for replay. Raw serial streams expose device identifiers. The public byte comparisons do not reauthenticate private control tags. Deployment keys and installed images stay local. The full current captures are omitted to keep the distribution compact. The activity summaries and marker excerpts explain which calculations can be repeated.

Included third-party notices apply to their respective files. The repository does not distribute Nordic SDK installations, private credential files or deployable board images.
