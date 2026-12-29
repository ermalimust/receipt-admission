# Receiver charge, group completion and conditional admission costs

Keep this directory alongside `paired_receiver`, `ap_schedules` and `receiver_activity`. With Python 3.10 or newer and NumPy 2.x, run the following commands here. The first prints the results and the second checks them against `results.json`.

    python -B compare.py
    python -B compare.py --check

A different parent directory can be passed as the first argument. Inputs are the retained `rounds.csv` files and `paired_receiver/timings.csv`. When present, `receiver_activity/admission_radio.csv` also checks the ID 1 inputs in Table S29. The script never combines the two hardware series.

## What was observed

Each episode offers two receipts to each of four receivers. Only C was instrumented. Within each condition, sum C's whole-window charge and divide by C's total local verifications. C completed 40 of 40, so these observations cannot estimate the charge of an unsuccessful attempt. Group completion uses the observed total verifications across all four receivers divided by 160. Both waves count. The gateway is outside both quantities.

## What an equal-draw assumption changes

Assigning C's charge to each receiver in the same episode gives a hypothetical group cost of 4 × sum of C's charge divided by the sum of all four receivers' successes. This exploratory proxy assumes equal charge even for a peer that misses an input. No peer current trace tests that assumption.

| Condition | C measured µC per verification | Group verified | Equal-draw proxy µC per verification |
|---|---:|---:|---:|
| O, ordinary | 1130.33 | 146/160 | 1238.72 |
| AP, all-parity | 1128.95 | 150/160 | 1204.21 |
| K, AP retention | 1122.77 | 151/160 | 1189.69 |
| S, AP swap | 1126.46 | 151/160 | 1193.60 |
| P, AP swap with five scheduled copies | 1131.75 | 154/160 | 1175.84 |

For each contrast A−B, relative change is 100 × (A/B − 1). A completion difference is in percentage points. Brackets give 95% percentile intervals.

| Contrast | C charge change (%) | Group completion difference (pp) | Equal-draw proxy change (%) |
|---|---:|---:|---:|
| AP−O | −0.122 [−0.472, 0.225] | 2.500 [−3.125, 8.750] | −2.786 [−9.202, 3.468] |
| S−K | 0.329 [0.056, 0.583] | 0.000 [−8.750, 8.125] | 0.329 [−7.906, 10.511] |
| P−S | 0.469 [0.185, 0.750] | 1.875 [−6.250, 10.625] | −1.488 [−10.245, 7.644] |

Each of 20,000 draws resamples 20 complete pairs or 20 complete three-episode blocks with replacement and recomputes the ratios of totals and their contrasts. Each draw preserves both waves, all conditions and all receivers within a unit. NumPy PCG64 uses seed 340021 for formats and 360021 for schedules. Quantiles use linear interpolation. The intervals reflect repeated trials under the original sampling rules, using the retained charge values. They exclude instrument uncertainty and uncertainty in the equal-draw assumption. The small AP/O interval does not establish equivalence on another workload.

## Conditional comparison at native ID 1

Under reassignment without copies, the plans offer 10, 12 and 14 next-wave admissions for O, OM and AP. All 16 registrants listen at five positions with 575 bytes per listener. Let T denote aggregate next-wave reception cost. The cost per admission for AP relative to reference R equals (T_AP/T_R) × q_R/14.

Equal aggregate cost gives 28.57% lower cost per admission than O and 14.29% lower than OM. Break-even T_AP/T_R is 1.40 and 1.1667, respectively. The inputs describe modeled next-wave reception. These ratios do not assign any measured currents or observed completion rates to the native 16-device plans. They exclude processing, changes, ACKs and gateway costs.
