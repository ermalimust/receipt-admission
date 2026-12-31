# Three follow-up checks at 236 bytes

The 32-request experiment is described in [the protocol](../boundary236/protocol.md). This directory adds secondary analyses to the original block results. All commands in this section use Python 3.12 with assertions enabled from this directory.

~~~sh
python -B check.py
python -B orders.py
~~~

**Matched obligations.** The comparison uses the same eight old and twelve new obligations in each episode. Each obligation has a wave and an owner number. OM selects all twelve common new recipients, and AP also selects owners 1 and 20. Old owner 1 and new owner 26 were not hosted by the same physical radio across formats. The sensitivity count on_same_radio18 restricts the analysis to the remaining eighteen. These restrictions were applied after the 236-byte trial. In the separate 217-byte session the formats share the eight old obligations and four new ones.

**Projected energy.** Each of 32 individual receivers listens through both events, even when deferred. At 3 V, an episode costs 32 × 10 × 1.10 ms × 5.2 mA × 3 V plus m × 0.232 ms × 4.8 mA × 3 V. The result is in microjoules. Each 46-byte reply adds 12 overhead bytes at 2 Mbit/s. The change count m is two for O and OM, four for AP. An unused second position costs the same as a repeat under this fixed listening rule. Processing, idle background and gateway energy are outside this radio model.

Divide episode cost by 18, 20 or 22 for the scheduled denominator. For verified receipts divide the energy of all 24 episodes per condition by both waves' total timely successes. Positive percentages in reduction_percent mean 100 times one minus the ratio of AP to the comparison cost. A value of 4 means a projected reduction of 4%. The 100,000 samples each draw 24 blocks with replacement, keeping the six conditions together. Every draw recomputes the denominator. Leave-one-rotation-out values remove six blocks together. These calculations transfer grouped delivery rates to individual radios, with fixed activity costs. They are not current measurements.

**Admission across orders.** The table orders236.csv contains keep and allow outcomes at two context sizes on the 2,048 archived permutations for pairs of adjacent labels and 32 requests. To regenerate it, use the same C++ capacity program and change one tested limit. The program cross-checks the original other limits. From this directory with a POSIX C++17 compiler, for example,

~~~sh
python -B orders.py --source /tmp/orders236.cpp
c++ -std=c++17 -O2 /tmp/orders236.cpp -o /tmp/orders236
python -B orders.py --exe /tmp/orders236
~~~

**Design dates.** The file protocol_times.json gives public protocol hashes, commit clocks and local UTC times for registration and the first intents, without hardware identifiers. The 236-byte protocol was committed publicly after the trial. Its earlier timing is supported by local records only. The [217-byte design](https://github.com/ermalimust/receipt-admission/blob/96690b45198d317cbecd9b34405f30b81a31f57e/protocols/delivery217.md) was published before the first commissioning run.
