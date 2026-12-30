# Archive index

The [additional checks](additional_checks/README.md) supplement all ten archives. Their own checksum list and the root manifest cover the same copies of the receiver records, permutation data and robustness checks.

The ten numbers are stable across the paper, supplement and public release. Volumes are separate ordinary ZIP files. Extract volumes with the same number into one folder if you need to inspect them. The root verification script reads ZIP entries directly. The checksums in index.json and SHA256SUMS cover this edition.

| No. | Evidence | Files |
|---|---|---|
| 01 | Original inputs, two-board trials and planning phases | [01-01](archives/01/evidence-01-01.zip) · [01-02](archives/01/evidence-01-02.zip) · [01-03](archives/01/evidence-01-03.zip) · [01-04](archives/01/evidence-01-04.zip) · [01-05](archives/01/evidence-01-05.zip) · [01-06](archives/01/evidence-01-06.zip) · [inventory](archives/01/inventory.csv) |
| 02 | Controlled scale, baselines and cohort states | [02-01](archives/02/evidence-02-01.zip) · [inventory](archives/02/inventory.csv) |
| 03 | Native and scaled planner jobs and processing allowances | [03-01](archives/03/evidence-03-01.zip) · [inventory](archives/03/inventory.csv) |
| 04 | Compiled replacements and 32-owner comparison | [04-01](archives/04/evidence-04-01.zip) · [04-02](archives/04/evidence-04-02.zip) · [04-03](archives/04/evidence-04-03.zip) · [inventory](archives/04/inventory.csv) |
| 05 | Cutoff and readiness boundary episodes | [05-01](archives/05/evidence-05-01.zip) · [inventory](archives/05/inventory.csv) |
| 06 | Earlier five-board trials, settings and test firmware | [06-01](archives/06/five_board_review_R17.zip) |
| 07 | Activity model and software timing and loss replay | [07-01](archives/07/energy_model_R19.zip) |
| 08 | Serial planning, capacity sweep and sensitivity checks | [08-01](archives/08/paired_sensitivity_R21.zip) |
| 09 | Alternative schedules, shared windows and benchmark supplement | [09-01](archives/09/design_alternatives_R27.zip) |
| 10 | BENCH1 packet replay, matched assignments and outcome checks | [10-01](archives/10/BENCH1_evidence.zip) |

## Table and file locator

Each path below is the complete ZIP entry name. These names retain the study folders used by the original analysis code. For the two-board record, look in the two_board folder of volume 01-01.

- evidence-01-01.zip · `two_board/receiver.csv`
- evidence-01-01.zip · `two_board/gateway.csv`
- evidence-01-01.zip · `two_board/inputs.csv`
- evidence-01-01.zip · `two_board/cases.json`
- evidence-01-01.zip · `two_board/wire_fixtures.json`
- evidence-01-01.zip · `two_board/normal_timing.csv`
- evidence-01-06.zip · `paper_1/08_後續驗證準備_20261114/planning_phase/outputs/formal_v1/budget_runs.csv`
- evidence-01-06.zip · `paper_1/08_後續驗證準備_20261114/planning_phase/outputs/formal_v1/trajectories.csv`
- evidence-02-01.zip · `paper_1/10_基線與可擴展性強化_20261114/scalability/metrics/all_runs_with_costs_and_stages.csv`
- evidence-03-01.zip · `paper_1/11_正文重整與規劃加速_20261114/performance/metrics/all_runs.csv`
- evidence-03-01.zip · `paper_1/11_正文重整與規劃加速_20261114/performance/metrics/paired_runs.csv`
- evidence-03-01.zip · `paper_1/11_正文重整與規劃加速_20261114/timing/metrics/all_cases.csv`
- evidence-04-03.zip · `paper_1/12_動態規劃與M32比較_20261115/dynamic/metrics/episodes.csv`
- evidence-04-03.zip · `paper_1/12_動態規劃與M32比較_20261115/dynamic/metrics/certificate_latencies.csv`
- evidence-05-01.zip · `paper_1/13_基線定位與動態臨界負載_20261115/dynamic/metrics/boundary_episodes.csv`

## Other data

Archive 6 separates earlier full swaps from an asymmetric assignment. Archive 7 supplies 76,800 input rows, including 1,200 plan–seed pairs per configuration. Archive 8 uses the paired seed records in 7. Archive 9 includes a de-identified typeset copy of Additional Benchmark Records. In archive 10, PACKET_REPLAY.md describes input matching and its limits. Earlier section numbers in historical notes may differ from the current paper.

The companion folders contain the numerical evidence for Sections S23–S25. Each folder has its own README. Run the optional replay script from the repository root to check the recorded contrasts and assignments.

- [ap_schedules](companion/ap_schedules/README.md)
- [background](companion/background/README.md)
- [copy_replay](companion/copy_replay/README.md)
- [figure_caption](companion/figure_caption/README.md)
- [four_owners](companion/four_owners/README.md)
- [operating_point](companion/operating_point/README.md)
- [paired_receiver](companion/paired_receiver/README.md)
- [periodic_check](companion/periodic_check/README.md)
- [ratios](companion/ratios/README.md)
- [receiver_activity](companion/receiver_activity/README.md)
- [ring_radio](companion/ring_radio/README.md)
- [slots](companion/slots/README.md)
