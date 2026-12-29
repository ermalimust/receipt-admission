# Interpreting measured charge, completion and the board supply

Keep this folder next to receiver_activity, slots, periodic_check, copy_replay and ring_radio. Run the following commands in this directory with Python 3.10+ and NumPy 2.x. The first verifies results.json and the divider records. The second prints the arithmetic summary. The third repeats just the divider analysis.

    python -B check.py
    python -B check.py --json
    python -B compute42.py

For a separate data root, supply --inputs PATH to check.py, pointing to the common parent of those evidence folders. All scripts read local data only.

## Costs and denominators

For S24-E, select ID 1 with changes and no copies from receiver_activity/admission_radio.csv. The next-wave denominator uses 10, 12 or 14 admissions. The two-wave denominator adds eight old admissions and the numerator includes ACK transmission. If c is cost per admission and p is the fraction verified, then c/p gives cost per verification at that scheduled expenditure. Compare only fractions from the same workload and time span. There are no measured completion rates for this 16-listener example.

For S24-J and L, select subscribed positions from slots/positions.csv. The 1,000 scheduled positions include 380 five-byte fillers. Each 3-ms window uses local flank subtraction. The comparison to 3 V radio estimates at 5.2 mA is descriptive. It neither converts supply rails nor measures radio-on time. Aggregate the two changed positions for O minus AP and three for P minus S. The monitored receiver verified both receipts in every episode, so divide by two to report charge per verification. The whole-window and phase-adjusted contrasts use the 2 s fit rows of periodic_check/episodes.csv. K, S and P form a separate experiment from O and AP.

For S24-M, use observed completions from copy_replay/blocks.csv. With equal draw on the four receivers, 151 times the ratio of incremental charge to the baseline yields the number of extra successes at break-even. The nine missing receipts impose a ceiling. The ten-position sum includes some verification and ACK work and omits activity outside these windows. The 55 µC baseline is illustrative, near the S local sum with room for other operations. Each scenario holds one measured contrast fixed while changing the assumed denominator. The point estimates do not describe measured battery use. The three contrasts have different coverage and correlated errors. Use the original intervals for uncertainty.

For S25, count four local successes in each ring event from ring_radio/episodes.csv and invert the two equal-tailed binomial tests. This descriptive interval assumes independent episodes and a common probability. The 30 paired differences in fractions of individual verifications are reported separately.

## Battery-divider observations

The two adc CSVs contain previously recorded, de-identified observations on the same USB-powered receiver with no battery, the radio off, no PPK2 and no charge setting change. The diagnostic application enabled the divider during sampling. The two sample intervals were 1,000 and 1,471 µs. The fields are sample index, elapsed time from a 32,768 Hz clock in µs, battery-divider and VDD ADC codes, and the software threshold flag. No USB identifier or machine name is included.

The original compute42.py reconstructs estimates.csv and edges.csv from the two input series and checks equality. It uses the nominal 12-bit scale with 3.6 V full scale and a 1 MΩ / 510 kΩ divider. A split at the midpoint of the 20th and 80th percentiles gives two medians. Their midpoint with ±25 mV hysteresis sets the transition levels. The midpoint of consecutive samples dates each crossing. Mean period uses the first and last rises over 111 intervals per run. The level gap uses the medians. Voltages were not externally calibrated. These data and the service current traces have separate clocks.

The published board schematic lists the charger on sheet 3. The TI datasheet gives the detection levels and timing on p. 7 and describes missing-battery operation in Section 8.4.6. The observations support a possible mechanism. Neither the mean contribution of the charger nor the battery current follows from the fit.

- [Seeed board schematic](https://files.seeedstudio.com/wiki/XIAO-BLE/Res/260828_XIAO_nRF52840.pdf)
- [Texas Instruments bq2510x datasheet](https://www.ti.com/lit/ds/symlink/bq25101.pdf)
