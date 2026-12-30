# Timing sensitivity for fixed receipt plans

This paired software replay asks how much time receivers need for installation and verification when the old and next deadlines are fixed. Each calendar is chosen before any promises and before enabling the advertising train. The timing and loss distributions are synthetic. The data cover four AP plans with changes and their four retained alternatives.

## Reproduce the results

Use the public [receipt-admission release](https://github.com/ermalimust/receipt-admission/tree/805593d3a1a0d6ad407ada7ace8140ea3a8ed7f7). Keep its ZIP volumes compressed. Replace REPO below by its root directory. The first command uses Python 3.10 or later with the standard library only.

~~~sh
python -B timing_sweep.py --repo REPO
python -B plot_timing.py
python -B verify_native.py --repo REPO
~~~

* The first command checks the input archive digests, evaluates the grid and compares all 77 summaries with timing_sweep.csv. Add --write to regenerate the CSV.
* The optional plot uses ReportLab 4.4.9 and its bundled Vera fonts to regenerate timing_sweep.pdf.
* The optional native check uses Python 3.12, opentimestamps 0.4.5, python-bitcoinlib 0.12.2 and pycryptodomex 3.24.0. It uses a temporary copy of the Archive 9 replay code. It changes only the subevent spacing, CPU reservation width, guard, control times and reply offsets. Receipt bytes, parsing and owner verification stay unchanged. No board, radio session or remote service is required.

## Inputs and checks

Archive 01-01 supplies saved assignments, selected owners and fragment sizes for IDs 1, 37, 39 and 41. Volumes 01-05 and 01-06 supply the endpoint records, timing model and original per-seed comparisons. Each plan uses seeds 202611140000 through 202611140299. Draws match by seed, device, event index and direction as applicable. Launch delays are common across receivers. All frames use single transmissions. One seed covers all four inputs.

For the eight selected plans, the timing script checks the required private and shared frame pair and the verification workload against 96,600 promised endpoints. It reproduces eight fields for every original case with combined timing stress and either no erasures or 15% independent erasures, including 4,800 episodes across the two policies. In the original change plans without erasures, 4,990 of 5,100 movers received the notice and 2,854 finished installation by activation. Of 26,400 promised receipts, 6,670 verified late and 2,530 were invalid or incomplete. Just one of 1,200 episodes met all 22 deadlines.

The independent native check replays 4,800 further episodes at 40 ms spacing with the 5 ms data reservation and 350 µs guard, using both loss rates and both first-response offsets. Its native endpoint cache keys include the actual delivered bytes. It checks individual episode counts for old and next timely completions, joint completion, installed changes, notices, valid late receipts, invalid or incomplete receipts and confirmed replies.

## Calendar

Each 400 ms event uses six data positions and a 25 ms common control interval starting at six times the spacing Δ. Both events use the same Δ from 30 to 50 ms in 1.25 ms increments. The remaining margin for installation is 375 − 6Δ ms. Deadlines stay at 300 or 400 ms for old owners and 800 ms for next owners. Every owner monitors four data positions plus control per wave. Installation can overlap verification. The CPU requires one contiguous free interval for a check.

The model uses the [Bluetooth Core 5.4 timing units](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-54/out/en/low-energy-controller/link-layer-specification.html) in Vol. 6, Part B, Section 4.4.2.2.4. Seven subevents of length Δ fit within 400 ms. The synthetic S17 carrier models extra launch delay relative to the nominal calendar. It schedules replies from the local estimate of the nominal control start. Bluetooth specifies the response delay relative to the transmitted indication. These synthetic counts therefore assess the abstract calendar. Real controller reaction times, radio startup, energy and the feasibility of releasing the CPU on a given platform require separate measurements.

* **spacing** changes Δ alone. A receiver blocks its CPU for each entire subscribed position plus the original 100 µs guard on each side.
* **guard** increases each guard to 350 µs. Across 800 ms, ≤150 µs phase error, ≤81 µs drift and ≤100 µs opening delay together fit this guard. Allow up to 0.50 ms of receiver preparation before time zero. Five pairs of guards total 3.5 ms per wave, an increase of 2.5 ms before accounting for overlaps.
* **release** keeps the wider guard and lets the CPU resume after a 5 ms data reservation plus guard. A 2 ms launch delay and 249+11 bytes at 1 Mbit/s occupy at most 4.08 ms. The control reservation stays 25 ms. The five CPU reservations sum to 45 ms per wave before guards. The nominal position occupies the full spacing Δ, with only the initial portion reserved for reception. At Δ=40 ms, control runs from 240 to 265 ms. Installation ends by 363.18 ms even with the maximum queue and delay. The next data window can open as early as 399.46 ms.
* **screen** applies the same guard and release rule, but allows a change plan only when at least 99 ms remain for installation. This conservative cutoff covers 3 ms queueing, 95 ms installation and under 1 ms total clock and guard margin. The other calendars use the saved retained plans with 8, 8, 14 and 11 new admissions. This check addresses installation alone. Its retained-plan completion rate uses each plan's own promises. The three fixed-change curves always use eight old and fourteen new receipts.

The robustness checks use the same eight reply slots at 1.25 ms spacing. The local clock bound at any control start in this sweep is 0.181 ms. The original first slot starts 5 ms after scheduled control. An optional offset of 12.5 ms allows 11.946 ms for worst-case trigger arrival, queueing, processing and the preparation guard, even when a slot opens 0.181 ms early. Replies occupy 0.584 ms. The minimum separation under opposite clock errors is 1.25 − 2(0.181) − 0.584 = 0.304 ms. The eighth reply ends by 22.015 ms, or 24.015 ms even with an additional common 2 ms shift. Only up to six devices reply on the four change plans.

## Reading the figure and CSV

Panel (a) applies the installation cutoff. The dashed segment shows the original fourteen admissions. Panel (b) keeps all fourteen new admissions for direct comparisons. Without erasures, at Δ=45 ms the 105 ms margin accommodates all 5,100 installations but 749 valid checks are late and only 643 episodes meet all deadlines. Under the same combined stress, shortening the original spacing to 40 ms alone raises joint completion from 1 to 107 episodes. Widening the guard raises it to 148. With both changes and early CPU release, all 1,200 meet every deadline. The same outcome occurs at the five tested spacings from 38.75 to 43.75 ms. Moving control earlier still reduces the first cohort's uninterrupted verification time before control. At 35 ms, 692 episodes meet every deadline.

Moving the first response to 12.5 ms raises received acknowledgments (ACKs) from 2,320 to 5,100 in the 40 ms loss-free case, with unchanged completion. With 15% independent erasures, the 40 ms release calendar completes 8,139 of 16,800 next receipts and 5,704 of 9,600 old receipts. No episode completes all 22. The calendar addresses timing, leaving packet loss a separate constraint.

Rows for archived, release_original_guard, loss_control and delayed_ack contain matched controls. Several controls intentionally repeat points from the grid, so never pool the CSV rows as independent data. Joint rates refer to complete episodes. The reported standard error for timely next counts uses 300 seed means, each averaging the four fixed inputs. As in S17, pointwise intervals for joint rates average the four Wilson limits adjusted for four inputs. They cover one grid point at a time.
