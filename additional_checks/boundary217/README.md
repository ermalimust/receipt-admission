# Delivery at the one-fragment limit

For the fixed 32-request batch (ID 41), compare ordinary/mixed (OM) and all-parity (AP) on the same four USB-powered receiving radios at one site. Both waves carry a complete 135-byte authentication context. The four radios serve groups of 14, 2, 1 and 15 owners. All owners remain on their assigned radios across the six conditions of a block. The host replans each episode using a cached checkpoint, checks the selected frames and sends them to the gateway for publication. This trial measures delivery, with no current meter.

[The design](protocol.md) is byte-identical to the [public copy committed before commissioning](https://github.com/ermalimust/receipt-admission/blob/96690b45198d317cbecd9b34405f30b81a31f57e/protocols/delivery217.md). The main comparison is BA minus BM. The 24 matched blocks are the resampling units. Each contains all six episodes. No receipt, radio or fragment is resampled separately. The old-only and two-wave comparisons at 217 bytes are distinct from the 235- and 236-byte sessions.

## Reproduce the results

From this directory with Python 3.12 and assertions enabled, run

~~~sh
python -B check.py
~~~

This verifies the recorded assignments and order against the protocol, checks all rows against the plan and local deadline bounds, and recomputes the paired statistics in results.json. Six commissioning episodes were run first. They appear in every CSV with stage equal to smoke and never enter the formal statistics.

| Mode | Format | Old data frames | New data frames |
| --- | --- | --- | --- |
| OM | OM | once | once |
| AP | AP | once | once |
| PM | OM | twice | once |
| PA | AP | twice | once |
| BM | OM | twice | twice |
| BA | AP | twice | twice |

When a copy is enabled it replaces a five-byte marker with the full frame and its 16-byte fragment header. There are no new listening positions. The next three frames total 665 application bytes. Repeating them adds 698 queued bytes after marker replacement. Each owner checks a receipt at most once. The old eight receipts and only four new recipients are common across formats.

### Tables

- **schedule.json** lists selected owners, changes, sizes, frames by wave and role mappings. Use class (radio index + rotation) modulo four in the order C, E, F, G. These are role labels. The masks can group two owner replies in a single physical slot.
- **by_episode.csv** has one row per episode. The trial key is id. Index counts from one within each stage. Old and next are timely verifications, old_all requires all old receipts, credited equals next if old_all and zero otherwise, and complete requires every receipt due. Common_all tests the old eight plus the same four new recipients. Setup errors precede registration. Host time from a ready input to checked frames is ready_to_checked_ns. It includes solver launch and validation. Transfer is recorded separately in transfer_ns. The service clock starts at the first radio event.
- **data_positions.csv** describes the data needed by each scheduled subscription, including repeats, and both control opportunities. Exclude position 6 and rows with active equal to zero when counting data gaps. Wave 0 is the old wave. Position numbers start at zero and the shared window uses 2 and 3. Each individual exposure is a board, wave and position. Delivered means the controller and host records agree on the received payload. Failed_null denotes status 255 with a null callback. Neither denotes no matching report or callback. Outside_mask means the planned subscription did not take effect. A gap is not a diagnosis of the RF cause. A peer_index, if set, aligns missing reports using the other radios' event numbers. It supplies no payload or verdict.
- **receipts.csv** lists every scheduled owner and verdict for each wave. End_upper_ms is the conservative end time from the local event reference. It includes 1 ms plus one clock tick for rounding. The deadline is limit_ms. Unassembled means no verification result, and rejected denotes an unsuccessful check. The result of a successful check and the upper bound must both support a timely delivery.
- **movers.csv** has one row per receiving radio scheduled to change. Valid, requested, installed and private_seen describe notice validation, the installation call, its return and a new private observation. Reply_seen records the gateway report. Logical_moves counts individual owner changes on that radio. An acknowledgment is not a delivery verdict.
- **results.json** keeps the pilot and formal counts separate. Each contrast includes all per-block differences and totals for the four role assignments. For binary outcomes, first_only and second_only are discordant counts. The two-sided exact paired test uses only those counts. The intervals in estimate_lo_hi use the registered 100,000 block draws. Binary differences are fractions before conversion to percentage points. Results for positions heard only on the second transmission describe observed dependence on that transmission. They cannot predict what an independent repeat of an episode would have delivered.

The model comparison in exploratory_energy is a secondary calculation, outside the primary outcomes. It uses the fixed listening assumptions of the [32-receiver projection](../paired236/README.md) with one logical reply under OM and three under AP. The model transfers the observed delivery rates to 32 individual receivers.

### Rebuild the on-air schedules

From the repository root, use the prerequisites in [the additional checks guide](../README.md), Archive 9 and a C++17 compiler. For example on a POSIX host,

~~~sh
c++ -std=c++17 -O2 additional_checks/boundary217/planner.cpp -o /tmp/plan217
python -B additional_checks/boundary217/plan.py --repo . --binary /tmp/plan217
~~~

The program reconstructs the plans from all requests and compares the resulting frame sizes and recipient lists with schedule.json. The planning objective charges one instance of each frame and a logical reply per change. Repetition is applied after selection. The payloads for the gateway transfer have fixed capacity. Only the actual frame bytes are sent on air.

Private device identifiers, raw serial logs, installed firmware and operational keys are excluded. Public checks reconstruct the analysis from the recorded outcomes. They do not reexecute the radio environment.
