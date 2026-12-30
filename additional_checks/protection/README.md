# Combining protection across the two waves

This is an offline, paired extension of Sections S17-H and S17-I. The
four fixed AP change plans (IDs 1, 37, 39 and 41) share 300 seeds per
condition. The inputs, owners, helper bytes, subscription changes, five
listening positions per wave and deadlines stay fixed. Each policy and
condition covers 1,200 episodes, 9,600 old and 16,800 new promises and
5,100 changes. These simulations use nominal timing and synthetic losses.

## Reproduction

Run from this directory with Python 3.12, assertions enabled and the
public ZIP files in place. Replace REPO with the local repository root.

~~~sh
python -B replay.py --repo REPO
python -B replay.py --repo REPO --native --jobs 2
~~~

The first command uses only the standard library, the sibling
`logs/notice_replay.py` helper and Archive 9. It validates the archive
digest, checks four reference policies for every condition, seed and plan
against `pairs.csv.gz`, and matches all 15% S17-I totals. It then checks
both CSV files. Pass `--write` to regenerate them.

The optional second command also checks 36,000 packet replays with the
Archive 9 decoder. It uses opentimestamps 0.4.5, python-bitcoinlib 0.12.2
and pycryptodomex 3.24.0. Use `--deps PATH` for a separate package
directory. The five checked (old, new) layouts are (private, split),
(both, split), (private, private), (both, private) and (both, shared).
Each check compares all eight counters with the independent calculation
from received fragment sets and requires zero deadline violations.

## Layouts

The `old` column uses the S17-I policies. Original sends each fragment
once. Private repeats each old private frame. Shift moves 18 old context
bytes from the shared prefix into each private suffix. Shared repeats
the shortened notice-bearing frame after the shift. Both adds the two
private copies to shared.

The `new` column identifies the next layout. Frame lengths below include
the 16-byte envelope. Each fragment carries up to 233 bytes.

| New | Body cap B | Frame lengths | Copies |
| --- | ---: | --- | --- |
| split | 235 | 234, 251, 234 | None |
| short | 236 | 233, 252, 233 | None |
| private | 236 | 233, 252, 233 | Both private frames |
| shared | 236 | 252, 233, 252 | Shared frame |

The new private and shared layouts use all six data positions. The shared
one moves 18 context bytes into each private suffix, uses 214 fewer
downlink bytes than the private one and has a different pattern of
exposure to common bursts. No additional time positions are introduced.

## Files

* `policies.csv` reports totals and two per-episode means. Application
  bytes include uploads, downlink data with notices, and 46 bytes per
  attempted ACK. Carrier bytes follow Archive 9. The `all_promises_success`
  count requires all 22 receipts by their deadlines.
* `paired.csv` reports policy minus reference. Rates are in percentage
  points and application costs are in bytes per episode. Each of the 300
  seed differences averages the four plans. Intervals are the mean plus
  or minus 1.96 standard errors across seeds, without multiplicity
  adjustment. The last three columns show how many seeds gained, tied or
  lost. Shared bursts can give the same outcome on all four plans.
