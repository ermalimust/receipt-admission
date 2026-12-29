# Receiver activity and native schedules

This folder reproduces the repeated-trial and admission estimates in Supplementary Section S24. It contains no current measurements. Python 3.10 or later with the standard library suffices. Run from this folder in the public repository.

```text
python -B repeat_cost.py ../../archives/10/BENCH1_evidence.zip
python -B admission_radio.py --source ../../archives/01/evidence-01-01.zip
```

The first command checks the assignments, both verification intervals, ACK queue and gateway outcomes, and subscription updates against the de-identified tables in archive 10. It also computes the contrast after excluding pairs with flagged starts. Without the archive argument this extra check and subset are skipped. Scripts regenerate the derived CSV and JSON files in this directory. The original 199-episode input is `receiver_activity.csv`.

## Repeated swaps

Each input row corresponds to one receiver during one full swap. C, E, F and G denote roles R0 to R3. Intervals are local 32,768 Hz ticks, extracted from the serial logs after verifying file digests, event order and counters. No duration is charged to an operation without a recorded start. The full schedule of 10 subscribed positions includes failed attempts, four padding packets and a trigger. This is an exposure assumption. An unreported packet need not mean that the receiver listened to it. The private packets have the same length under either mask within a given wave.

- Verification uses the two begin-to-end intervals. For the 141 missing input sets the check never began.
- ACK preparation runs from trigger reception to the response call for the 743 queued ACKs. The 38 observed triggers without a call have no such interval. The enqueue wait is retained and excluded from the main estimate. Each queue success is charged one transmission, including those without gateway confirmation.
- Installation and restoration use request-to-return intervals. Their completion time is distinct from the instant a new mask takes effect.
- The exported durations are sufficient for the calculation. The full private serial streams are held separately. In particular the additional preparation and restoration durations cannot be recovered from the packet table alone.

In `episode_costs.csv` the radio and processing columns give modeled microjoules summed over four receivers. Packet and fixed are alternatives. All pooled ratios charge failed attempts. In `repeat_summary.json`, interval arrays are [point, lower, upper]. The 100 O and 99 AP episodes are used for the marginal estimates. For the O minus AP comparison, only pairs 2 through 100 are resampled, preserving both waves and every receiver. Pair 1 has only its O observation. We used 20,000 draws and Python's random.Random(32199), first O, then AP, then pairs, with inclusive percentile interpolation. The analysis treats episodes or pairs as independent across draws. It describes this setup conditional on the assumed currents and listening rule.

## Native admissions

`admission_radio.py` contains the 24 schedule summaries for four cases, three proof families and two policies, plus AP copy variants. The 32 rows in `admission_radio.csv` use the original selected groups and packet sizes, including the common 26-byte control position in each wave. The script checks the body lengths and produces next-wave reception per admission and two-wave radio cost including ACKs per admission. The selected-only scenario needs advance admission knowledge. The optional source check reads the public volume 01-01 of archive 1. The input summaries are embedded for independent recalculation.

The counts are schedule capacities. No completion rate or timing measured on the four provisioned-root receivers is assigned to the native workloads. The 2 Mbit/s projection and its 12-byte overhead are separate from the 1 Mbit/s software replay in S17. Archive 7 reproduces the five earlier full swaps and the software break-even results in S24-C and S24-D.
