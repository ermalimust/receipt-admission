# Scheduled copies, the break-even count and sensitivity to individual blocks

Run `python -B check.py` in this directory with Python 3.10+ and NumPy 2.x. The script reads local files and finishes with `All checks passed.` It also checks the charge and verification summaries against `../ap_schedules/rounds.csv` and `../periodic_check/episodes.csv` if present. The files in this folder reproduce all three post hoc analyses from existing trials. The paired omission check alone requires only the Python standard library.

## Data and design

Twenty randomized blocks each included retention, a full swap (S) and a full swap with scheduled copies (P). These analyses use the S and P episodes from every block. Each episode offered two receipts per receiver, one in each wave, to four receivers. The gateway scheduled five copies in P. Each receiver subscribed to three of the five copy positions.

- `receptions.csv` lists the three unmetered peers (E, F, G) per episode. It gives their observed verification outcomes in both waves and their next-wave application packet records at zero-based data positions 0–5. A blank means there was no recorded data packet at that position. Unsubscribed positions and filler packets also leave blanks. The control position carries no next-wave proof data.
- `next_frames.json` stores the six unique received byte strings keyed by layout and frame ordinal. Each nonempty position in the CSV indexes an actual recorded packet. The identical payloads of a copy and its original share a dictionary entry. Positions are retained separately. The file includes the provisioned next-wave root, the peers' test leaf commitments and their assigned private positions. Hardware identifiers and device logs are omitted.
- `blocks.csv` records the position of each episode within its three-episode block, observed local outcomes for the metered board C, total verifications on all four boards, and C's whole-board input charge in microcoulombs. The raw charge covers both waves, including any failed attempts. C verified both receipts in every included episode and produced no per-packet log.
- `expected.json` contains the reference counts, estimates and intervals checked by the script. `check.py` checks file digests, AP proof paths, counts and paired estimates. The archive starts from recorded data summaries. Recovering the original event clocks, waveform integration or phase fits would require the source logs and current traces.

## 1. Replay after removing the shared original

The code checks the application envelope, frame header and root for 349 packet records (117 S, 232 P). It first selects the recorded shared and assigned private data for each owner. Both must be present. It verifies the all-parity path from the test leaf commitment to the provisioned root using the received helper bytes. All 120 original next-wave verdicts match.

The code repeats this procedure after removing position 2, the 200-byte shared original, from each record. Only P schedules the same data at position 3. The other recorded inputs stay fixed. The test neither fills a gap from an unrelated episode nor measures the reception or processing cost of a missing packet.

| Next-wave offers to E, F and G | S | P |
|---|---:|---:|
| Observed verifications | 54/60 | 57/60 |
| Verifiable after removing position 2 | 0/60 | 54/60 |
| Still verifiable among observed successes with position 2 present | 0/54 | 53/56 |
| Still verifiable when position 2 was already absent | 0 | 1 |

The three P successes that became unverifiable were in the same episode (block 6). The receivers shared the same transmission opportunity. The 60 owner records per schedule are dependent. The replay tests sufficiency of the recorded inputs. It does not identify the net effect of transmitting copies. Replay counts never enter the charge denominators below.

## 2. Break-even threshold at a fixed baseline

Use the observed two-wave counts on all four boards (151/160 in S and 154/160 in P). Assume each board drew the charge measured on C in its episode, even on misses. The common factor of four cancels from the ratio. Let Q be the sum of the 20 measured board charges for a schedule. With S fixed at 151 successes, equal charge per verification occurs at an additional

    d = 151 × (Q_P / Q_S − 1)

successes for P. With raw board charge the relative increment is 0.469%, giving d = 0.708 receipts (95% interval 0.272 to 1.133). One extra receipt suffices at the point estimate. Two would be needed at the upper endpoint. Holding Q fixed, the relative change at an assumed gain of j receipts is 100 × [(Q_P / Q_S) × 151 / (151 + j) − 1] percent.

The script resamples the 20 paired blocks together 50,000 times using NumPy PCG64 with seed 470021. It computes percentile limits at 2.5% and 97.5%. The threshold keeps the reference count at 151 in each draw. A separate calculation resamples both observed counts and charges together. It gives a difference of 3 receipts (95% interval −10 to 17) and a conditional change of −1.49% in charge per verification (−10.19% to +7.58%). The direction is uncertain. This additional bootstrap uses a different number of draws and seed from the original charge analysis. These intervals describe repeatability at this site under the stated assumptions.

The sensitivity columns use a periodic correction fitted to the preceding 2 s (`phase`), neighbor averaging at range changes (`neighbor`), and both operations together (`both`). The low and high columns assign 0 and 1 A to flagged counter samples, respectively. Applying opposite extremes across S and P gives stress scenarios outside the statistical intervals. Those extremes do not specify instrument accuracy. These whole-board estimates depend on the power path, workload and observation window.

## 3. Leaving out one matched block at a time

Run `python -B leave_one_out.py` to compare the 21 rows in `leave_one_out.csv` with new calculations from `blocks.csv`. The general check above includes this comparison. Running `python -B leave_one_out.py --csv` prints the full table. The first row uses all 20 blocks. Each subsequent row omits a different block for both schedules, leaving 19 complete S/P pairs with 152 offered receipts per schedule. Blocks keep their original IDs. Every computation retains both waves. All original observations remain in the primary results.

For the retained blocks, sum the raw input charge Q of the single instrumented receiver and the observed verification count V over all four receivers separately for S and P. The measured percentage change is 100 × (Q_P / Q_S − 1). If all four receivers draw the same charge as the measured board in each episode, the percentage change per verified receipt is 100 × [(Q_P / Q_S) × (V_S / V_P) − 1]. The ratios use the unrounded totals. Neither the packet removal outcomes nor the fixed count of 151 enter the reduced samples.

Both schedules verified all eight receipts in 15 blocks. P verified more in blocks 10, 11 and 20. S verified more in blocks 16 and 18. Across the 20 paired omissions, the raw charge increase ranged from 0.398% to 0.544%. The estimated change per success ranged from −4.22% to +1.19%. It was positive only when block 11 or block 20 was left out. The ranges measure sensitivity to individual blocks. Table S34 gives the original paired interval using all 20 blocks.
