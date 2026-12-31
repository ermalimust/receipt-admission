# One-fragment delivery test at 217 body bytes

Protocol fixed before commissioning. This is a follow-up to the completed sessions at 235 and 236 body bytes. Those observations informed the question and are excluded from these comparisons.

## Input and assignment

Use the archived order R for ID 41. It has eight outstanding receipts, 32 new requests on 32 leaves, a cached 135-byte authentication context, two 400-ms events, seven positions per event, five monitored positions per receiver and eight reserved reply slots. Each data frame has up to 217 body bytes plus 16 framing bytes. A 233-byte fragment payload fits one data position. The second position in each window can repeat the full frame. A short marker fills an unused position. The earlier deadlines are 300 ms for label zero and 400 ms for label one. A requested change must take effect by the 400-ms boundary. All new receipts are due by 800 ms. These offsets run from the start of the first event. Keep the channel configuration, scheduling, placement and host process fixed across the six profiles. The host re-solves both waves from the ready input and publishes checked frames before each radio episode. There is no live ledger or current measurement.

Use four USB-powered receivers and one USB gateway at one site. The fixed, zero-based owner classes are the unchanged label-zero owners excluding 1 and 20, owners 1 and 20, owner 26, and the label-one owners excluding 26. The sizes are 14, 2, 1 and 15. For rotation r assign radio i in C,E,F,G order to class (i+r) modulo four. Within a block each owner stays on one physical radio in every condition. A moving radio emits one response containing the individual logical replies of its moving owners. The protocol does not depend on gateway acknowledgment reception. Outcomes on one radio or in one episode may be correlated.

Use the published, deterministic schedules at 217 bytes. Ordinary/mixed (OM) changes owner 26 and admits ten. All-parity (AP) changes owners 1, 20 and 26 and admits twelve. Only owners 4, 25, 26 and 28 are common to the two new selections. Each plan retains the same old eight. Thus the contrast concerns two policies applied to the same input, with different sets of new recipients. The simpler ordinary plan admits eight without changing subscriptions and is outside this radio comparison.

## Fixed arms and order

|Mode|Proof|Earlier frames|Later frames|
|---|---|---:|---:|
|OM|ordinary/mixed|once|once|
|AP|all-parity|once|once|
|PM|ordinary/mixed|twice|once|
|PA|all-parity|twice|once|
|BM|ordinary/mixed|twice|twice|
|BA|all-parity|twice|twice|

Old private/shared/private sizes including the frame header are 178/233/178 bytes for OM and 180/233/180 for AP. All six next layouts use 220/225/220 bytes. Each repetition occupies its paired position with an identical full fragment. The six profiles keep their base plan within format. Repeating the new frames adds 665 frame bytes, three fragment headers and no new listening positions. Repeated evidence counts at most once. Each event retains its control position.

Commission each of the six rows once in the displayed order at rotation zero. Keep all six outside the formal comparison. The target upon separate approval is 24 complete blocks of six episodes, 144 episodes total. For each rotation use the six cyclic increments modulo six of the row indices 0,1,5,2,4,3. Use the block order below. Each condition appears once per period within each rotation. Keep the hardware positions fixed. Retain all losses, incomplete and zero-success episodes. Stop on technical capture or reset faults and preserve every attempt. No outcome-based replacement. A replacement requires separate authorization, a distinct identifier and an explanation. If the target is not reached, disclose all captures and identify the incomplete blocks.

## Outcomes and analysis

The main comparison is BA versus BM with both waves repeated. The two primary outcomes are (1) credited new receipts, the number verified on time if all eight old receipts verified on time, and zero otherwise, and (2) whole-episode completion, requiring all 8+12 or 8+10 receipts respectively. Also show the two within-format contrasts BA versus PA and BM versus PM to isolate repetition of the new frames under identical old protection. Report old, new, old-complete, credited and whole-episode counts for every arm, including those without copies. Report rotations, data-position gaps, notice receipt, window changes, checks using only a second observation and, descriptively, completion of the eight old plus four common new obligations. Validate results against the same identity, timing and log-integrity checks as in the 236-byte series. Keep the 235-, 236- and 217-byte sessions separate.

Resample complete six-episode blocks with replacement using Python random.Random(64041), choices over block indices, 100,000 draws, empirical sorted indices 2499 and 97499. Give the mean difference in credited receipts and the difference in completion probabilities per block with marginal descriptive 95% intervals. For binary outcomes report two-sided exact paired discordance tests. The two outcomes can favor different policies. Do not infer equivalence, use each receipt as an independent replicate or treat these intervals as covering site-to-site variation. If both arms are constant, identify the resampling degeneracy and give exact binomial bounds for each completion proportion as a reference.

## Planned order

Block | Rotation | Modes
---:|---:|:---
1 | 3 | OM, AP, BA, PM, BM, PA
2 | 2 | PA, BM, PM, BA, AP, OM
3 | 3 | PM, PA, AP, BM, OM, BA
4 | 0 | BM, BA, PA, OM, PM, AP
5 | 3 | AP, PM, OM, PA, BA, BM
6 | 2 | PM, PA, AP, BM, OM, BA
7 | 0 | PM, PA, AP, BM, OM, BA
8 | 3 | BM, BA, PA, OM, PM, AP
9 | 2 | BA, OM, BM, AP, PA, PM
10 | 2 | BM, BA, PA, OM, PM, AP
11 | 0 | PA, BM, PM, BA, AP, OM
12 | 0 | OM, AP, BA, PM, BM, PA
13 | 1 | OM, AP, BA, PM, BM, PA
14 | 0 | AP, PM, OM, PA, BA, BM
15 | 1 | AP, PM, OM, PA, BA, BM
16 | 3 | PA, BM, PM, BA, AP, OM
17 | 1 | BA, OM, BM, AP, PA, PM
18 | 1 | PM, PA, AP, BM, OM, BA
19 | 3 | BA, OM, BM, AP, PA, PM
20 | 1 | PA, BM, PM, BA, AP, OM
21 | 2 | OM, AP, BA, PM, BM, PA
22 | 0 | BA, OM, BM, AP, PA, PM
23 | 1 | BM, BA, PA, OM, PM, AP
24 | 2 | AP, PM, OM, PA, BA, BM
