# Where ID 1 deliveries stopped

This folder supplements the original [72-episode comparison](../radio/README.md). The original and diagnostic series have different instrumentation and stay separate. Run from this folder using Python 3.12 with assertions enabled.

~~~sh
python -B positions.py
python -B validate.py
python -B validate.py --repo REPO
~~~

The first command reproduces [results.json](results.json) for both series. The second checks the diagnostic orders and reconstructs the receiver counts independently. The optional third command runs the reference verifier with the archived plans and test-chain headers. REPO is the root of the public repository. The optional dependencies are the same as for the original ID 1 replay.

## Counting rules

* The fixed [plan witness](../radio/witness.json) and the rotation map the four receiver aliases C, E, F and G (indices 0–3) to logical owners. For each board and wave the admitted set is the intersection of the assigned owners with the selected requests. The largest co-hosted population is 6, 8 or 6 for O, OM or AP. Each radio has at most four actual checks per wave.
* A receipt is unassembled if no verdict was produced. Rejection means a negative recorded verdict. Every scheduled receipt remains in the denominator. The sharing of inputs within a radio prevents treating owners as independent trials.
* The planned-data denominator counts per-radio private and shared non-filler fragments once each, even if that radio has no selected receipt in the wave. The requested set uses the initial mask and successful change API returns. Positions outside this set are reported separately. The API cannot establish physical readiness. We do not count the trigger, idle packets, registration, or setup as data. RSSI medians in dBm use received data only.
* A common gap means at least two radios missed the same requested fragment in the same episode, wave and position. Counts of affected positions and distinct transmission opportunities differ. A missing gateway queue entry would invalidate the replay. A queue entry is not proof of radiation.
* The first complete frame or trigger sets the local reference. Subtract the scheduled subevent offset (50 ms times the position index plus 400 ms times the wave index) from its receive timestamp. The firmware records RX_WIRE immediately before sampling the receive time in integer milliseconds. Subtracting the earlier RX_WIRE timestamp from VERIFY_END and adding back the offset plus one millisecond and one tick gives a conservative upper bound independent of the removed boot-time origin. The old deadlines are 300 and 400 ms for labels 0 and 1. The new deadline is 800 ms. A successful local check is timed against this receiver reference. There is no independent absolute end-to-end timestamp.
* Both runs used USB for the five boards, with no current meter. Durations and signal levels characterize these runs only. Neither the difference between runs nor the comparison with the metered study estimates a causal USB effect.

## Diagnostic extension

The original application already logged to static RAM before it drained the event stream over USB after local closure. The receiver build set CONFIG_BT_CTLR_SDC_PERIODIC_SYNC_BUFFER_COUNT to 3 in both series. The diagnostic uses the same 135-byte contexts, owner assignments, masks, two 400 ms waves, packet layouts and control rules. The operator reported approximately the same positions as [the first series](../radio/site.json). The additional guard is local. It does not synchronize independent USB clocks.

The diagnostic records the ten-byte periodic advertising v2 header before the unchanged host handler runs. It also records callback lengths, including NULL (-1) and zero (0). Capacity rose from 192 to 336 event records to retain the extra observations. The four receivers and the gateway waited a further 1,200 ms after closing or draining their captures before exporting the RAM log over USB. The footer checks sequence length and the number of records lost at the logger. These checks cannot recover an unreported upstream event.

The de-identified [diagnostic streams](diagnostic.jsonl) retain relative integer ticks, event counters, positions and header status. The transient sync handle is zeroed. Device serials, USB identities, exact host timestamps and installed images are excluded. The [design](protocol.md) separates the three commissioning episodes from eight subsequent blocks of three. Rotation uses each assignment twice. All six orders appear, with an additional order and its reverse. The named board aliases describe devices across studies, not globally unique identifiers.

For each planned position the script joins reports by event counter and position. One successful payload can use multiple reports. A complete sequence has zero or more partial statuses (1) followed by complete (0), with matching total length, nonempty callback and identical on-air application bytes at the host. A failure (255) with a null callback is distinct from the absence of both reports. Neither observation alone identifies physical interference, controller resource exhaustion or a software fault. The original trial did not record these additional layers.

## Separate checks on the later series

Two gateway setup retries occurred in diagnostic episodes 8 and 15 before registration finished. Each episode reached the four-radio barrier, and neither was repeated or excluded. For the next-wave contrasts we take the exact empirical distribution over all 8 to the eighth power resamples of the eight matched blocks. The percentile endpoints describe these blocks only. A separate sensitivity calculation in [numerics](../numerics/README.md) uses this series' completion rates in place of the original rates, holding the modeled costs fixed.
