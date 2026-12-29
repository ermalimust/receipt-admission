# Receiver verification markers

These four excerpts describe board input charge during software verification markers on one receiver. Each format ran once, with an old and a next wave. O denotes ordinary proofs and AP denotes all-parity. Both full service windows failed the current-trace checks. The O window had 16 sample-counter discontinuities and a repeated run of 140 words at a lag of 512 samples. AP had 12 discontinuities. The excerpts serve only as local diagnostics.

## Reproduce the arithmetic

Run `python -B verify.py` in this folder. The script uses the Python standard library. It checks the extract digest, sample order, GPIO levels, counter increments, ADC endpoints and range stability. It then prints each integral and the minimum and maximum from moving each endpoint independently by up to one sample. These extrema describe endpoint sensitivity only.

| Format | Wave | Duration (µs) | Charge (µC) | Mean (mA) | Previous 50 µs (mA) | Endpoint range (µC) |
|---|---|---:|---:|---:|---:|---:|
| O | Old | 510 | 2.108174 | 4.133675 | 4.186304 | 2.023216–2.192245 |
| O | Next | 510 | 3.045686 | 5.971932 | 6.214442 | 2.925675–3.165697 |
| AP | Old | 430 | 1.802309 | 4.191417 | 4.125965 | 1.718041–1.886183 |
| AP | Next | 430 | 1.788429 | 4.159137 | 4.431496 | 1.705801–1.871351 |

## Selection and interpretation

In the original streams D0 and D1 marked the gateway and receiver capture intervals. D2 marked application activities and later carried a status report. The exploratory screen required 20 consecutive samples at a new level and assigned the edge to the first such sample. The AP status report decoded directly. O required post hoc interpretation of a noisy status train. Its activity labels are provisional. Both reports placed old and next verification first and fourth in the activity sequence. Only these two pulses per run are included.

In [markers.csv](markers.csv), relative index 0 is the first high sample of D2. The first low sample after the pulse is the right endpoint. Five additional samples on each side preserve the local context. At nominal 100 kS/s the trapezoidal integral uses both endpoints and a 10 µs step. The file retains the three raw digital levels, 14-bit ADC code, range index, decoded signed current in µA and six-bit counter. The original streams and instrument coefficients are outside this extract. Verification here starts from the decoded current and cannot independently establish the status labels or full-stream integrity.

No background was subtracted. In O's next wave the mean current before the marker already exceeded the mean during verification. These data cannot isolate incremental computation cost or determine energy per successful receipt. They do not support a comparison of energy efficiency, calibration of other episodes or extrapolation to larger admission schedules.
