# Periodic current and whole-board charge

With Python 3.10 or later and NumPy 2.x, run this command in this folder.

    python -B recalculate.py

This post hoc check starts from fitted parameters and de-identified summaries. It recomputes charge corrections, paired contrasts, bootstrap intervals, first-second amplitudes and blank-window differences. Repeating the fits, sample-level range checks or waveform integration requires the original traces. The measurements cover one receiver board at the 5 V input. The correction cannot identify the mean current of an individual circuit or predict battery draw.

## Episodes and correction

`episodes.csv` contains 100 episodes, each represented twice. The two fits use the preceding 2 s or 1 s of the same recording. O (ordinary) and AP (all-parity) form 20 pairs. K (retention), S (swap) and P (swap with five scheduled copies) form 20 separate blocks. Block numbers correspond only within each study.

Each fit used 0.1 ms current averages, dropping the first and last bins of the fitting interval. The midpoint of the 20th and 65th percentiles separated the two current levels. Starting at 53.5 ms, two passes located transitions within 5 ms and then 3 ms of their predicted times. A robust line through successive half-cycle transitions gave the period and rising-edge phase. The step is the difference between median currents at least 3 ms from transitions. The tables retain edge counts, median absolute timing errors and the fraction of matching level classifications. All episodes remain in both analyses.

For period T, phase a and step D, let x = (t − a) mod T and F(t) = D min(x, T − x)/2. Subtract F(end) − F(start) from the observed charge. Time is in ms and current in mA, giving µC. Each full cycle contributes zero. The service window starts at the gateway marker and ends 100 ms after receiver closure. Its charge combines complete 0.1 ms bins and the fractional final bin. The neighbor sensitivity replaces each interior first sample after a range change with the mean of its original neighbors. Both adjustments use the same fit.

## Comparisons

`contrasts.csv` gives reference values in µC per successful verification. Each estimate divides total charge by total successes, 40 per condition. AP−O uses the 95% interval. S−K and P−S use 97.5% intervals for two comparisons. The script also prints both levels for all contrasts. Each of 20,000 draws resamples 20 entire pairs or blocks with replacement, using PCG64 seeds 340021 and 360021 respectively. Percentiles use linear interpolation. The intervals describe variation across the original groups with fixed fits.

For the first 1,000 ms only, `real_mA` and `imag_mA` encode the measured complex coefficient at the fitted frequency. The projection uses mean-centered 1 ms averages, bin centers, a symmetric Hann window and normalization by twice the reciprocal window sum. The script subtracts the model coefficient before taking the magnitude. It reports the median of the 100 individual percentage reductions.

## Blank controls

`blanks.csv` covers three separate startups with synchronized filler traffic. Each compares a later 800 ms window with the same first window, at lags of 1,200 and 1,600 ms. The later windows overlap by 400 ms. Each fit applies to all three windows in its startup. The six comparisons are dependent.

For each 1 ms bin, let r and p denote the measured and predicted later-minus-first current differences. The adjusted RMS is the square root of mean(r²) − 2 mean(rp) + mean(p²). The first two moments are supplied as `mean_square_mA2` and `cross_mA2`. The script computes p from the fit. Endpoint charge uses the two window totals. Changes in absolute discrepancy are rounded to five decimal places in µC when counting ties.

## Drawing the control comparison

Run python -B plot_blanks.py with Matplotlib to reproduce the two panels of Fig. S6 from plot_blanks.csv. This table contains the six comparisons fitted on 2 s of preceding data, ordered by lag and startup. Panel (b) shows the absolute values of the signed charge differences. An orange point inside a blue circle marks equal endpoints to plotting precision.
