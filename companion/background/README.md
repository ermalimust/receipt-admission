# Matched marker references and cost boundaries

Place this folder beside slots/ and receiver_activity/. To reproduce the numerical checks here, use Python 3.10 or later and NumPy 2.x with assertions enabled.

    python -B account.py --check

To regenerate the figure, run the following in a working copy with Matplotlib and NumPy installed. The script reads account.json and ../slots/summary.json and writes window_checks.pdf here.

    python -B plot.py

## What was observed

The 100 service intervals came from 20 pairs of O and AP swaps and a separate 20 blocks of K (retention), S (swap) and P (swap and five copies). The two series have different block assignments. Only one receiver was instrumented. It completed two verifications in each trial.

The receiver was already listening to diagnostic markers in 69 eligible trials. We moved both integration boundaries earlier by 120,000 sample steps at 100 kHz, an offset of three 400 ms periods. Eligibility required a ready lead of at least 120,000 samples. The first gateway LINK_EDGE after the monitored receiver's READY also had to precede the gateway capture marker by at least 40,960 ticks at 32,768 Hz. This gives 50 ms of margin. We checked that the receiver subscription marker stayed high and the gateway service and receiver operation lines stayed low throughout the reference. Other receivers might still be registering.

The reference carries 13-byte diagnostic traffic. It measures synchronized operation on this board, including its 5 V supply path. It cannot identify sleep current, battery energy or circuit-specific draw. Missing reference fields identify ineligible traces. All 100 remain in the original whole-window comparisons. Repeating the hash, event, GPIO, counter and range checks requires the local raw traces and device logs.

## Reading intervals.csv

All times use the service marker as origin, or its shifted counterpart. The whole window ends 100 ms after the receiver closes. Head runs from 0 to 50 ms, events from 50 to 850 ms, and tail from 850 ms to the end. Late denotes the last 100 ms and is nested within tail. We integrated current by trapezoids. Raw head, events and tail sum to whole. Neighbor replacements at range changes use samples interior to each interval, so adjusted partitions can differ at a boundary. Fields for individual processor and API operations overlap the same totals. Flags count the isolated sample-counter signature.

The script divides each service-minus-reference difference by two. A negative difference means the reference drew more over that interval. Reported exploratory intervals resample eligible trials within each condition with replacement 20,000 times (seed 380023). These intervals describe repeated observations under the selection rule. They do not quantify absolute meter error.

## Applying the duration contrast

The model check uses a separate set of 199 scheduled swaps in receiver_activity/episode_costs.csv. It keeps the AP reception time at 3.088 ms. For O only, the mean excess duration from two changed positions replaces the 0.272 ms packet-duration increment. The change applies to four receivers in each O episode at 3 V and 5.2 mA. Processor terms, ACK charges and observed verification counts are unchanged. Threshold durations are exploratory board measurements. This procedure does not calibrate the radio's absolute listening time.
