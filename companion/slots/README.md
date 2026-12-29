# Exploratory board current at scheduled positions

Two five-board experiments supplied 100 retained traces on one instrumented receiver. The format series comprised 20 ordinary (O) and all-parity (AP) pairs. A separate AP schedule series comprised 20 blocks of retention (K), a full swap (S) and a swap with five prescheduled copies (P). Block numbers are local to each experiment. Each trial supplied one earlier and one next receipt to the instrumented board, which verified both. We chose these diagnostics after inspecting the traces. They supplement the original whole-window comparisons.

## What the waveforms resolve

The gateway marked the start of service. The receiver marked service boundaries, verification, the ACK call and subscription operations. Neither board marked the receiver's radio-on state. These measurements resolve changes in board activity around packet opportunities. They also include power conversion, background draw and unmarked work. They cannot identify packet reception time, the current of any one component or the consumption of a synchronized receiver with no data.

Gateway log lengths are queued bytes, including five-byte fillers. For wave w (0 or 1) and position s (0 to 6), the analysis grid in ms from the gateway service marker is 100 + 400w + 50s. The 100 ms offset comes from the observed burst train and timing of the marked operations. The two 400 ms events and 50 ms spacing follow the schedule. We used the same grid for all trials without peak alignment. The monitored receiver subscribed to 0, 1, 2, 3 and 6 in wave 0. In wave 1 it retained those positions in K and selected 2, 3, 4, 5 and 6 otherwise.

A check searched for six successive samples above 6.5 mA with a start in the half-open range [−250, +250) µs around each grid point. It found runs at 1,000/1,000 scheduled positions and 5/400 other positions. The first such run in each trial at old position 0 began 100–160 µs before the grid point. No six-sample run fell wholly within the 1.90–2.20 ms inspection band at the right edge of any scheduled window. This check tests alignment of board activity. It cannot prove that a packet arrived or that the entire radio interval was captured.

## Measurements

- Integrate the raw converted current by the trapezoidal rule over [−1,+2] ms. Subtract the mean of the charges in the two adjoining 3 ms windows [−4,−1] and [+2,+5] ms for the descriptive local excess. These flanks may include periodic draw and nearby work. The result can be negative. The flanks are not idle controls.
- The duration proxy counts samples strictly above 6.5 mA inside [−1,+2) ms, multiplying by 10 µs. No baseline is subtracted. This count need not represent a continuous pulse. Thresholds were selected for exploratory discrimination of a high-current part of the waveform. Duration at 5.5 and 7.5 mA tests sensitivity.
- Alternative widths of 2 and 4 ms use the same center (+0.5 ms) and two flanks of the same width. For the neighbor sensitivity replace each first reading after a range change with the mean of its two original neighbors across the service trace before segmentation. Primary analyses retain isolated flagged samples at their observed values.
- For each contrast sum over the listed positions in one trial first, then subtract within the original pair or block. Resample 20 entire pairs or blocks with replacement 20,000 times using NumPy PCG64 with seed 380021, restarted for each contrast. Report the mean difference and the 2.5th and 97.5th percentiles. These exploratory intervals describe repeatability on this receiver at one site. They exclude instrument uncertainty and selection of the diagnostic rules.

## Results across the ten scheduled positions

Means per trial. The ten primary windows occupy 30 ms. Flank current averages the neighboring intervals. The 3 ms windows at some positions include verification and portions of the ACK call. Adding separate costs for those operations may double count work.

|Mode|Time above 5.5 / 6.5 / 7.5 mA (ms)|Gross charge (µC)|Mean flank (mA)|Local excess (µC)|
|---|---:|---:|---:|---:|
|O|8.386 / 4.987 / 3.006|122.856|2.414|50.425|
|AP|7.954 / 4.690 / 2.791|118.042|2.334|48.012|
|K|7.143 / 4.199 / 2.617|116.205|2.359|45.425|
|S|8.207 / 4.724 / 3.018|123.748|2.516|48.261|
|P|9.110 / 5.847 / 3.472|126.049|2.298|57.108|

Mean local excess per position was 4.985 µC for the 1,000 scheduled positions and −0.095 µC at the 400 other positions. The latter provide a timing check. They are drawn from other positions in the schedule, so their background distributions can differ.

## Same positions, different queued bytes

The comparisons below avoid positions with marked operations. None of their windows or flanks, including the widest sensitivity windows, overlaps a verification, ACK, installation or restoration marker. An earlier or later pulse in the service trace can still change board state.

|Contrast|Wave / position|Queued bytes|Mean change in time above 6.5 mA (µs)|Mean local excess difference (µC)|
|---|---|---:|---:|---:|
|O minus AP|0 / 0|98 vs 64|147.0|0.937|
|O minus AP|1 / 2|234 vs 200|203.0|1.789|
|P minus S|0 / 1|64 vs 5|213.5|1.574|
|P minus S|1 / 3|200 vs 5|753.5|4.544|
|P minus S|1 / 5|64 vs 5|214.5|1.400|

Only three of P's five added copies fell in the monitored receiver's subscribed positions. S minus K also changes the positions, control operations and fragmentation, so it does not supply the same fixed-position comparison.

|Contrast per trial|Packet model Δ (µs)|Duration proxy Δ (µs), 95% interval|Local excess Δ (µC), 95% interval|
|---|---:|---:|---:|
|O minus AP, two positions|272|350.0 [294.0, 406.5]|2.725 [1.305, 4.050]|
|P minus S, three positions|1,252|1,181.5 [1,135.5, 1,228.0]|7.517 [6.654, 8.376]|

The packet model assigns 4 µs per additional byte, and a fixed duration gives zero change. All 20 paired duration differences at the chosen threshold were positive in each comparison. At thresholds of 5.5 and 7.5 mA, the O minus AP difference became 625.5 and 649.5 µs. The P minus S difference became 1,004 and 537 µs. Wider or narrower windows and the neighboring-sample adjustment also retained positive mean differences. Only five format pairs and four schedule blocks had no flags in either compared trial's selected windows and flanks. See summary.json for all estimates. The threshold dependence and unknown radio boundaries preclude direct calibration of radio time. Both models remain assumptions about the radio.

## Files and offline checks

Run `python -B check_positions.py` with Python 3.10 or later and NumPy 2.x. Run without optimization so assertions are active. The check recomputes episodes.csv and summary.json from positions.csv, verifies the masks and logged packet lengths for subscribed positions, and compares the results with the supplied tables.

- positions.csv gives 14 rows per trial. Positions are numbered from zero. The activity field indicates receiver markers overlapping the widest central window. Flags count the counter anomalies in the 3 ms central window or flanks using half-open boundaries. Columns with 2ms or 4ms prefixes use the alternative width. The neighbor prefix indicates substitution after range changes. Above-threshold columns encode tenths of mA and give µs. Blank first_run_us indicates that the run test failed.
- episodes.csv sums the ten scheduled windows, including their threshold counts. The reported flank current is a mean. Blocks 1–20 in the O and AP series are independent of the indices 1–20 in the K, S and P series.
- summary.json contains position checks, episode means, paired comparisons and sensitivities. In each entry, means follows the stated contrast order and delta_ci95 gives the estimate and the lower and upper limits.
- extract_positions.py records the extraction procedure for the original local instrument streams and gateway logs. These files are outside the shared evidence. With access to them, use `python -B extract_positions.py PAPER_DIRECTORY OUTPUT_FOLDER` and then `python -B check_positions.py --build OUTPUT_FOLDER` in a fresh output directory. The original capture files are checked by SHA-256, and reconstructed whole-window charges must match both earlier analyses within 0.0000001 µC. Rechecking pulse edges and the grid from raw waveforms requires those original captures.
