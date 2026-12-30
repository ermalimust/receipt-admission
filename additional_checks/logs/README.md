# Change notices and delivery

Use Python 3.12 with assertions enabled. Supply the local root of the public
[receipt-admission repository](https://github.com/ermalimust/receipt-admission/tree/805593d3a1a0d6ad407ada7ace8140ea3a8ed7f7)
to both commands. Keep the public ZIPs compressed. The scripts run offline.

~~~sh
python -B check_notices.py --repo /path/to/receipt-admission
python -B notice_replay.py --repo /path/to/receipt-admission
~~~

The commands recompute the two JSON summaries using the standard library.
The second command uses the archived channel generator and counts complete
fragment sets under nominal timing. It checks the two baseline policies
against all 7,200 corresponding rows in archive 9. To rerun every serialized
frame through the native verifier, install opentimestamps 0.4.5,
python-bitcoinlib 0.12.2 and pycryptodomex 3.24.0 as in archive 9, then run

~~~sh
python -B notice_replay.py --repo /path/to/receipt-admission --native
~~~

Use the optional argument `--deps PATH` for a separate dependency directory.
Both scripts support `--out NEW_FILE` to write a new summary. The default
compares against the supplied file. No raw serial streams, keys or devices
are needed.

## Radio observations

`check_notices.py` joins public archive 10's packet events, receiver windows,
required positions, episodes and setup flags by episode and receiver.
Each observation is one receiver in one episode. The old shared frame took
two distinct fragments. Its complete 62-byte notice required both pieces.
Among 39 observations with no change request, 19 lacked position 2 and 20
lacked position 3. A controller failure was reported in 17. The other 22
had a gap between neighboring reports. These observations locate the break
in reassembly but leave the radio cause unresolved. The 35 subsequent
packets on the old private window provide no direct evidence of reception
on the target window.

The first AP assignment stopped before a valid outcome. Archive 10's
`protocol/AMENDMENT_A.md` records the changed eligibility rule before
assignments 2 through 200. The sensitivity subset drops the unpaired O
assignment and all pairs containing a recovered start. Separately, the
script recounts six software fault cases from archive 01-06, in
`network_stress/outputs/qualification_v1/qualification.json`.

## Protecting the notice in full-context software plans

`notice_replay.py` reads archive 9's four AP change witnesses, IDs 1, 37,
39 and 41. The old shared inner frame is 251 bytes. Shortening its context
prefix by 18 bytes leaves exactly 233 bytes. Both old private suffixes
gain those 18 bytes. Each receiver reconstructs the same 135-byte context.
All helper bytes, notice bytes, owners, change sets, next frames, deadlines
and seven-position events stay fixed. Each receiver listens to five
positions per wave. Slot 6 carries the control trigger. The new packing and
copy choices below were evaluated in software.

| Policy | Old data positions | Added application downlink bytes per episode |
|---|---|---:|
| original | private 0 and 4, distinct shared pieces 2 and 3 | 0 |
| private | original plus private copies 1 and 5 | 320–330 |
| shift | private 0 and 4, single shared 2 | 18 |
| shared | shift plus shared copy 3 | 251 |
| both | shared plus private copies 1 and 5 | 607–617 |

The extra 18 bytes for shift count the net change across three frames.
The shared policy adds a single 233-byte copy. It costs 69–79 fewer
downlink application bytes than the private policy. The number of actual
ACK attempts depends on delivery. The application total adds uploads and
46 bytes per attempt. The separate carrier total counts both downlink
events, their triggers and reservations, and attempted replies under the
original simulator's header convention. It excludes uploads. In the
shared-only option, the archived copy scheduler leaves the old private
copy slots empty. No feedback changes a published schedule.

Each channel uses 15% marginal erasure probability, nominal timing and
300 original seeds from 202611140000 through 202611140299. Each seed
covers four workloads with the same addressed erasures across policies.
The five policies and three channels give 18,000 simulations. The full
run checks native outcomes and byte counts for every simulation against
the independent fragment count. It uses both the unmodified witness and
the repacked witness. The archived owner decoder checks delivered frames
against the original trust inputs.

Totals in `notice_replay.json` cover 1,200 episodes per policy and channel,
9,600 old receipts, 16,800 new receipts and 5,100 requested changes. The
paired contrasts report the mean per episode followed by a nominal 95%
interval. Average the four within-seed differences before taking the mean
and its standard error over 300 seeds, using 1.96 as the multiplier. To
express a receipt contrast in percentage points, multiply each value by
100 and divide by 8 for old receipts or 14 for new receipts. For joint
completion, multiply by 100. These intervals describe seed variation at
the four fixed workloads. Channel labels denote independent erasures
(iid), per-device bursts (burst), or one common burst process (shared).
