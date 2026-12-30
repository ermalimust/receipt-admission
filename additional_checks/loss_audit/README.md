# Where receiver records are missing

The unit in `events.csv` is one receiver, one episode and one wave. There are 2,632 such records. The four studies retain their original inclusion rules. No receipt failed a check that started. A single missing piece can prevent more than one check, and a copy can supply a missing original.

| Study | Episodes | Unverified receipts on C / E / F / G | Receipts per board |
| --- | ---: | --- | ---: |
| swap, O and AP | 199 | 47 / 42 / 40 / 12 | 398 |
| equal, O and AP with C metered | 40 | 0 / 5 / 13 / 6 | 80 |
| policy, AP keep / change / change with copies (K / S / P) | 60 | 0 / 6 / 7 / 11 | 120 |
| fixed, two groups and three-group ring (G2 / G3) | 60 | 2 / 0 / 0 / 0 | 60 |

Gateway registrations matched the board aliases across all four studies. The USB receivers buffered application events in RAM and drained them after closure. All included USB event sequences passed the logger count and integrity checks. The metered C used GPIO with a CRC-protected verdict after service, with USB and the host-controller trace disabled. C and F shared planned positions throughout the metered runs. On 5 of 180 occasions when shared position 2 had no copy, E, F and G all lacked the piece and C verified that wave. Board identity, placement, power and instrumentation vary together. The observations cannot isolate a USB effect or a physical loss mechanism.

## Reading the records

Episode numbers index the retained sequence within study. The swap series retains its original numbering from 2 to 200. Positions in the three seven-character strings run from 0 to 6.

* `plan` gives intended subscriptions. `mask` uses the initial mask and successful change calls, carrying the initial mask forward if no change was requested. The API record does not measure radio readiness. A dot denotes a position outside that set.
* The letters `p s d` identify private, shared and fixed-study data. `P S` are copies of the preceding originals. Two consecutive lower-case `s` positions are distinct pieces. `t m f` identify a trigger, marker and transmitted five-byte filler.
* `status` uses `R` for a positive report. Data bytes matched the gateway queue. Under `USB_HCI`, `F` pairs host-controller interface status 255 with a NULL callback buffer. `G` means that neither a callback nor a controller report was logged between surrounding reports. No non-NULL empty callback was found. The fixed-study `USB_positive` logs retain only positive reports, so `M` leaves the missing-report type unresolved. A question mark denotes the absence of position telemetry on C under `GPIO`.
* `notice` and `change` describe a validated old-wave notice and a requested mask change with successful API return. Blank fields denote unavailable or inapplicable evidence. `attempted` and `verified` are receipt outcomes.

## Recounting

Run `python check.py` with Python 3.10 or newer. Add `--repo ../..` from this companion directory to cross-check archive 10 and the paired receiver, AP schedule and ring studies. Use `--rebuild` to regenerate the two tables.

`by_board.csv` counts outcomes, including observed copy assistance. `by_position.csv` separates planned active positions, planned positions outside the requested mask, and stale positions in a retained mask. Restrict to planned active data with observed position telemetry for the following counts.

| Study | Missing / positions | Missing with another board missing the same position in the same wave and episode |
| --- | ---: | ---: |
| swap | 112 / 3,941 | 84 |
| equal and policy, E/F/G, copies included | 51 / 1,605 | 34 |
| fixed | 2 / 480 | 0 |

Another 39 planned swap positions and 15 metered-study peer positions (12 originals and 3 copies) fell outside the requested mask. These counts describe receipt inputs. They cannot be interpreted as independent radio losses.
