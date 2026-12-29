# Receiver charge under three all-parity schedules

## Reproduce the comparisons

Run both commands in this directory with Python 3.10 or later and NumPy 2.x. The checks run offline and leave the files unchanged. Tested with Python 3.12.12 and NumPy 2.4.4.

```text
python -B recalculate.py
python -B check_schedules.py
```

The first command reconstructs charge and the primary block bootstrap from the CSV files. The second checks the sensitivity analyses, four-receiver rates, replacement records and copy events. A successful run ends with `All checks passed.`

| Schedule | Gateway bytes | C verified | µC per verification on C | All receivers | All eight verified |
|---|---:|---:|---:|---:|---:|
| K, keep subscriptions | 696 | 40/40 | 1122.767 | 151/160 | 15/20 |
| S, swap both groups | 790 | 40/40 | 1126.462 | 151/160 | 17/20 |
| P, swap with scheduled copies | 1221 | 40/40 | 1131.746 | 154/160 | 18/20 |

## Design and interpretation

Twenty randomized blocks each contain one round per schedule. Each round offers the same owners one old and one next receipt apiece, using provisioned roots. Four receivers each listen to five of seven positions in each of two 400 ms events. S changes the notice, fragmentation, trigger, ACKs, subscription operations and next listening positions together. P adds four 64-byte private copies and one 200-byte next shared copy in place of five 5-byte fillers. The old shared frame needs two distinct fragments. Gateway byte counts include padding and exclude responses and link overhead. There were no feedback-driven retries or injected losses.

Only receiver C supplied charge measurements. A PPK2 sampled the board input at 100 kHz from gateway service start through 100 ms after C closed service. Integration includes background draw and any unsuccessful attempts. It excludes setup and subsequent reporting. Divide summed charge by the number of verifications on C in the same schedule. Multiplication by the nominal 5 V converts µC to µJ. Board voltage was not measured independently.

Resample whole blocks with replacement for 20,000 draws using PCG64 seed 360021. Recompute each ratio and its paired differences in each draw. The 95% and 97.5% percentile intervals describe repeated trials on this board at this site. The latter account for the two planned comparisons by Bonferroni adjustment. Instrument uncertainty is separate. Each retained window contained isolated counter anomalies at range changes. The primary comparison keeps those samples. One sensitivity analysis substitutes the neighboring mean for the first reading after each range change. Another assigns 0 A and 1 A in opposite directions to flagged samples alone.

## Data guide

- `rounds.csv` lists 60 retained rounds. Positions and ordinals start at 1. Trial numbers identify attempts. Letters identify board roles. Blank timing cells indicate absent operations. ACK API duration measures the software call.
- `exclusions.csv` links eight technical or interrupted attempts in seven blocks to their replacements at the same positions. Wireless misses remain in the outcomes. Three preliminary rounds are separate.
- `ranges.csv` contains per-range current coefficients and weighted moments of ADC code and squared code. The prefixes `all`, `flag` and `adj` denote the full integral, flagged contribution and neighbor correction. Weights are twice the trapezoidal weights.
- `copy_events.csv` gives one row per assisted peer verification. Slots start at 0. The application logged the copy before verification and no corresponding original. These five observations in four rounds document use of a copy. They cannot establish the cause of a missing callback or the number of additional successes. C has no packet log.
- `summary.json` contains reference estimates. `exploratory.json` covers four-receiver completion differences in percentage points and omission of blocks 16 and 17 around a USB interruption. Each interval array there gives the estimate and its lower and upper 95% limits.

The summaries support integration, resampling and consistency checks. Independent detection of marker edges or packet arrivals requires the original streams. This release excludes raw logs, device identifiers, packet content and firmware.
