# Shared bursts and notice availability

Run `python -B audit.py --repo REPO` with Python 3.12 and assertions enabled.
REPO is the public repository root. The check uses the standard library,
archives 9 and 10 and the additional checks for ID 1 and protection. It
recomputes [shared.csv](shared.csv) and the receiver counts offline.

## Nominal timing in S17-I

All four plans use both labels in each wave. Joint success requires all
eight old and fourteen new receipts. Under a burst common to all links,
old private copies require a good position in each of (0,1) and (4,5).
The original shared frame needs **both** 2 and 3. The shortened shared
frame needs **either** 2 or 3. Given the same position outcomes, retained
private copies, timely installation and decoding, a fixed next layout and
no ACK gate, every path successful under the original rule still succeeds.
This inclusion does not compare different next layouts.

The first code letter gives old private copies (P) or copies of both
types after moving 18 context bytes (B). The second gives the next
layout, split at 235 (0), private copies at 236 (P) or a shared copy at
236 (S). Each entry gives sampled joint completions out of 1,200 and
the exact model probability in percent.

| Marginal loss | P0 | B0 | PP | BP | BS |
| --- | --- | --- | --- | --- | --- |
| 5% | 972 (82.99) | 992 (83.97) | 1008 (85.44) | 1028 (86.45) | 992 (84.53) |
| 15% | 648 (53.80) | 668 (56.05) | 736 (59.50) | 756 (62.00) | 672 (57.40) |

All 16,384 paths through grid positions 0–13 receive their stationary
Markov weights. Positions 6 and 7 carry the process between waves.
For bad-state probability p, transitions from bad to good and good to
bad have probabilities 1/4 and p/[4(1−p)]. Integer weights are summed
before rounding. The exact probabilities describe this synthetic model.

Each seed supplies one shared path for four plans. Adding the old shared
copy gives five winning seeds and 295 ties at either loss rate. The
two-sided sign calculation conditional on five discordances gives
2/32 under equal sign probabilities. Inclusion already fixes the direction.
Both caps use the same five wins, and four seeds win at both loss rates.

## Historical swap records

In 199 episodes, 39 of 796 receiver observations lacked one old shared
piece. The two observed packet lengths were 249 and 29 bytes. This
test used provisioned roots. Moving one 34-byte helper into both private
frames reduces the old shared frame from 246 to 212 bytes. The offline
decoder checks the four old proofs in each format and the script checks
that the 62-byte notice stays unchanged. Two 228-byte packets would
supply all 39 notices **if per-position reception stayed fixed** and the
receiver accepted either copy. The original logs cannot establish
delivery on an unmonitored target position.

Coincident missing reports accounted for 84/112 swap gaps, 40/63
original ID 1 gaps and 4/10 diagnostic gaps among 3,941, 1,894 and
630 requested data positions respectively. Coincidence requires at
least two receivers missing the same transmission. It does not imply
a common erasure on every link.
